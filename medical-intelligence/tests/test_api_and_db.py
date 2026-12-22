"""Integration tests for FastAPI endpoints and SQLAlchemy persistence."""

from app.db.models import DrugInteractionRecord, IngredientRecord, MedicineRecord, SafetyAlertRecord
from app.db.repository import MedicalIntelligenceRepository
from app.db.session import create_session_factory, init_schema


def test_health_and_sources_endpoints(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["catalogue_medicines"] >= 30

    src_res = client.get("/api/v1/sources")
    assert src_res.status_code == 200
    assert len(src_res.json()["sources"]) >= 5


def test_medicine_and_ocr_match_endpoints(client):
    s_res = client.get("/api/v1/medicines/search", params={"q": "Combiflam"})
    assert s_res.status_code == 200
    assert s_res.json()["results"][0]["medicine_id"] == "MED-0004"

    m_res = client.post(
        "/api/v1/medicines/match-ocr",
        json={
            "medicine_name": "Tab Dolo-650",
            "strength": "650 mg",
            "dosage_form": "tablet",
            "ocr_confidence": 0.91,
            "document_id": "doc_test",
        },
    )
    assert m_res.status_code == 200
    data = m_res.json()
    assert data["auto_confirmed"] is False
    assert data["verification_status"] == "pending"
    assert data["candidates"][0]["medicine_id"] == "MED-0001"


def test_analyze_and_demo_patient_endpoints(client):
    demo_res = client.get("/api/v1/demo/patient")
    assert demo_res.status_code == 200
    body = demo_res.json()
    assert body["status"] == "completed"
    assert body["records_received"] == 4
    assert body["verified_records_evaluated"] == 3
    assert body["unverified_records_excluded"] == 1
    assert body["timeline"]["total_events"] == 3
    assert body["summary"]["verifiedRecordsCount"] == 3
    assert body["summary"]["hindi"]["overview"]

    # Direct Person 02 MedicalIntelligenceClient contract test
    analyze_res = client.post(
        "/analyze",
        json={
            "patient_id": "pat-int-001",
            "records": [
                {
                    "id": "r1",
                    "document_id": "d1",
                    "record_type": "prescription",
                    "title": "Cardiology Rx",
                    "record_date": "2026-12-01T10:00:00Z",
                    "is_patient_verified": True,
                    "clinical_data": {
                        "medications": [
                            {"medicine_name": "Clopilet 75", "strength": "75 mg"},
                            {"medicine_name": "Omez 20", "strength": "20 mg"},
                        ]
                    },
                }
            ],
            "allergies": [],
        },
    )
    assert analyze_res.status_code == 200
    a_body = analyze_res.json()
    assert len(a_body["safety"]["interactions"]) == 1
    assert a_body["safety"]["interactions"][0]["interaction_id"] == "INT-005"


def test_sqlalchemy_seed_and_safety_alert_persistence(tmp_path, services):
    db_file = tmp_path / "test_mi.db"
    engine, SessionLocal = create_session_factory(f"sqlite:///{db_file.as_posix()}")
    init_schema(engine)

    with SessionLocal() as session:
        repo = MedicalIntelligenceRepository(session)
        counts = repo.seed_reference_data()
        assert counts["medicines"] == len(services.catalogue.items)
        assert session.query(MedicineRecord).count() == counts["medicines"]
        assert session.query(IngredientRecord).count() == counts["ingredients"]
        assert session.query(DrugInteractionRecord).count() == counts["interactions"]

        # Persist a real safety report
        from app.schemas.records import MedicalRecordInput, PatientAllergyInput

        report = services.safety_engine.check_records(
            patient_id="pat-db-01",
            records=[
                MedicalRecordInput(
                    id="rec_db_1",
                    document_id="doc_db_1",
                    record_type="prescription",
                    title="Rx DB",
                    record_date="2026-12-01T00:00:00Z",
                    is_patient_verified=True,
                    clinical_data={
                        "medications": [
                            {"medicine_name": "Dolo 650"},
                            {"medicine_name": "Combiflam"},
                        ]
                    },
                )
            ],
            allergies=[PatientAllergyInput(substance="NSAID", verification_status="verified")],
        )
        saved = repo.save_safety_alerts(report)
        assert saved >= 2
        alerts = repo.list_safety_alerts("pat-db-01")
        assert session.query(SafetyAlertRecord).count() == saved
        assert any("Paracetamol" in a.title for a in alerts)
