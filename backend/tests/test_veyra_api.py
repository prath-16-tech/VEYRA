from datetime import datetime, timedelta, timezone
from io import BytesIO
import uuid

from app.models.doctor import DoctorProfile
from app.models.consent import ConsentStatus
from app.models.document import DocumentStatus
from app.models.ocr import OCRStatus
from app.models.user import User
from app.models.medical_record import MedicalRecord
from app.models.patient import PatientProfile
from app.integrations.medical_intelligence_client import MedicalIntelligenceClient


def test_database_enum_labels_match_postgresql_migration():
    assert User.__table__.c.role.type.enums == [role.value for role in User.__table__.c.role.type.enum_class]
    assert DocumentStatus.UPLOADED.value in MedicalRecord.metadata.tables["medical_documents"].c.status.type.enums
    assert OCRStatus.PENDING.value in MedicalRecord.metadata.tables["ocr_extractions"].c.status.type.enums
    assert ConsentStatus.ACTIVE.value in MedicalRecord.metadata.tables["consents"].c.status.type.enums


def _register_and_login_patient(client, email: str, password: str = "StrongPass123!", name: str = "Test Patient"):
    reg = client.post(
        "/api/v1/auth/register/patient",
        json={"email": email, "password": password, "full_name": name, "phone": "9999999999"},
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    tokens = login.json()
    return reg.json(), tokens["access_token"], tokens["refresh_token"]


def _register_and_login_doctor(
    client,
    db_session,
    email: str,
    reg_no: str,
    password: str = "DoctorPass123!",
    verify: bool = True,
):
    reg = client.post(
        "/api/v1/auth/register/doctor",
        json={
            "email": email,
            "password": password,
            "full_name": "Dr. Test",
            "specialization": "Cardiology",
            "registration_number": reg_no,
            "hospital_affiliation": "City Hospital",
        },
    )
    assert reg.status_code == 201, reg.text
    if verify:
        user = db_session.query(User).filter(User.email == email).first()
        doc = db_session.query(DoctorProfile).filter(DoctorProfile.user_id == user.id).first()
        doc.is_verified = True
        db_session.commit()

    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return reg.json(), login.json()["access_token"]


def test_health_and_docs(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    docs = client.get("/docs")
    assert docs.status_code == 200


def test_manual_record_and_consented_doctor_clinical_workflow(client, db_session):
    patient, patient_token, _ = _register_and_login_patient(client, "workflow_patient@veyra.test.com")
    doctor, doctor_token = _register_and_login_doctor(client, db_session, "workflow_doctor@veyra.test.com", "TEST-WF-001")
    patient_headers = {"Authorization": f"Bearer {patient_token}"}
    doctor_headers = {"Authorization": f"Bearer {doctor_token}"}
    patient_profile = client.get("/api/v1/patients/me", headers=patient_headers).json()
    doctor_profile = client.get("/api/v1/doctors/me", headers=doctor_headers).json()
    manual = client.post("/api/v1/records", headers=patient_headers, json={
        "record_type": "patient_note", "title": "Synthetic allergy history", "summary": "Patient reports seasonal allergies.",
        "clinical_data": {"allergies": ["pollen"]},
    })
    assert manual.status_code == 201, manual.text
    assert manual.json()["is_patient_verified"] is True
    assert manual.json()["clinical_data"]["provenance"] == "patient_entered"

    grant = client.post("/api/v1/consents", headers=patient_headers, json={
        "doctor_id": doctor_profile["id"], "scope": "prescriptions:read,medical_timeline:read",
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
    })
    assert grant.status_code == 201, grant.text
    consultation = client.post("/api/v1/doctor/consultations", headers=doctor_headers, json={
        "patientId": patient_profile["id"], "chiefComplaint": "Routine follow-up", "notes": "Synthetic test consultation",
    })
    assert consultation.status_code == 201, consultation.text
    prescription = client.post("/api/v1/doctor/prescriptions", headers=doctor_headers, json={
        "patientId": patient_profile["id"], "medicine": "Synthetic Medicine", "strength": "10 mg",
        "dosage": "1 tablet", "frequency": "Once daily", "duration": "5 days", "instructions": "Test only",
    })
    assert prescription.status_code == 201, prescription.text
    patient_rx = client.get("/api/v1/prescriptions", headers=patient_headers)
    patient_cons = client.get("/api/v1/consultations", headers=patient_headers)
    assert any(item["id"] == prescription.json()["id"] for item in patient_rx.json())
    assert any(item["id"] == consultation.json()["id"] for item in patient_cons.json())

    revoke = client.post(f"/api/v1/consents/{grant.json()['id']}/revoke", headers=patient_headers)
    assert revoke.status_code == 200
    denied = client.get(f"/api/v1/doctors/patients/{patient_profile['id']}/prescriptions", headers=doctor_headers)
    assert denied.status_code == 403


def test_auth_login_refresh_logout_and_invalid(client):
    _, access, refresh = _register_and_login_patient(client, "auth_p1@example.com")

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["email"] == "auth_p1@example.com"

    bad_login = client.post("/api/v1/auth/login", json={"email": "auth_p1@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert refreshed.status_code == 200
    assert "access_token" in refreshed.json()
    replayed_refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert replayed_refresh.status_code == 401

    logout = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {access}"})
    assert logout.status_code == 204

    after_logout = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert after_logout.status_code == 401


def test_patient_and_doctor_profiles_and_role_restrictions(client, db_session):
    _, p_token, _ = _register_and_login_patient(client, "prof_p1@example.com")
    _, d_token = _register_and_login_doctor(client, db_session, "prof_d1@example.com", "REG-1001")

    p_me = client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {p_token}"})
    assert p_me.status_code == 200
    assert p_me.json()["healthpass_id"].startswith("HP-")

    p_upd = client.put(
        "/api/v1/patients/me",
        headers={"Authorization": f"Bearer {p_token}"},
        json={"blood_group": "O+", "gender": "Female"},
    )
    assert p_upd.status_code == 200
    assert p_upd.json()["blood_group"] == "O+"

    # Doctor cannot access patient profile endpoint
    forbidden = client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {d_token}"})
    assert forbidden.status_code == 403

    d_me = client.get("/api/v1/doctors/me", headers={"Authorization": f"Bearer {d_token}"})
    assert d_me.status_code == 200
    assert d_me.json()["registration_number"] == "REG-1001"


def test_document_ocr_verification_and_consent_workflow(client, db_session):
    _, p1_token, _ = _register_and_login_patient(client, "flow_p1@example.com")
    _, p2_token, _ = _register_and_login_patient(client, "flow_p2@example.com")
    _, d_token = _register_and_login_doctor(client, db_session, "flow_d1@example.com", "REG-2001", verify=True)

    p1_profile = client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {p1_token}"}).json()
    d_profile = client.get("/api/v1/doctors/me", headers={"Authorization": f"Bearer {d_token}"}).json()

    # Invalid file type rejected
    bad_upload = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {p1_token}"},
        files={"file": ("malware.exe", BytesIO(b"MZ"), "application/x-msdownload")},
    )
    assert bad_upload.status_code == 400

    # Valid PDF upload
    upload = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {p1_token}"},
        files={"file": ("lab_report.pdf", BytesIO(b"%PDF-1.4 sample"), "application/pdf")},
        data={"document_type": "lab_report"},
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["id"]
    retry_upload = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {p1_token}"},
        files={"file": ("lab_report.pdf", BytesIO(b"%PDF-1.4 sample"), "application/pdf")},
        data={"document_type": "lab_report"},
    )
    assert retry_upload.status_code == 201 and retry_upload.json()["id"] == doc_id

    # Patient 2 cannot access Patient 1's document
    iso_check = client.get(f"/api/v1/documents/{doc_id}", headers={"Authorization": f"Bearer {p2_token}"})
    assert iso_check.status_code == 404

    # OCR process -> review -> verify
    ocr_proc = client.post(f"/api/v1/ocr/{doc_id}/process", headers={"Authorization": f"Bearer {p1_token}"})
    assert ocr_proc.status_code == 200
    assert ocr_proc.json()["status"] == "completed"

    ocr_rev = client.put(
        f"/api/v1/ocr/{doc_id}/review",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"corrected_fields": {"hemoglobin": "14.2 g/dL"}},
    )
    assert ocr_rev.status_code == 200
    assert ocr_rev.json()["status"] == "reviewed"

    verify = client.post(
        f"/api/v1/ocr/{doc_id}/verify",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"title": "CBC Lab Report", "record_type": "lab_report", "summary": "Normal CBC"},
    )
    assert verify.status_code == 201
    assert verify.json()["is_patient_verified"] is True

    # Doctor access WITHOUT consent -> 403
    no_consent = client.get(
        f"/api/v1/doctors/patients/{p1_profile['id']}/records",
        headers={"Authorization": f"Bearer {d_token}"},
    )
    assert no_consent.status_code == 403

    # Patient grants consent
    expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    consent = client.post(
        "/api/v1/consents",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"doctor_id": d_profile["id"], "scope": "medical_records:read", "expires_at": expires},
    )
    assert consent.status_code == 201
    consent_id = consent.json()["id"]

    # Doctor access WITH valid consent -> 200
    with_consent = client.get(
        f"/api/v1/doctors/patients/{p1_profile['id']}/records",
        headers={"Authorization": f"Bearer {d_token}"},
    )
    assert with_consent.status_code == 200
    assert len(with_consent.json()) == 1

    # Patient revokes consent -> Doctor access denied again
    revoke = client.post(
        f"/api/v1/consents/{consent_id}/revoke",
        headers={"Authorization": f"Bearer {p1_token}"},
    )
    assert revoke.status_code == 200
    assert revoke.json()["status"] == "revoked"

    after_revoke = client.get(
        f"/api/v1/doctors/patients/{p1_profile['id']}/records",
        headers={"Authorization": f"Bearer {d_token}"},
    )
    assert after_revoke.status_code == 403

    # Audit logs recorded
    audits = client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {p1_token}"})
    assert audits.status_code == 200
    assert len(audits.json()) >= 4


def test_ocr_requires_explicit_review_and_excludes_rejected_items(client):
    _, token, _ = _register_and_login_patient(client, "review_boundary@example.com")
    upload = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("rx.pdf", BytesIO(b"%PDF-1.4 synthetic"), "application/pdf")},
        data={"document_type": "prescription"},
    )
    doc_id = upload.json()["id"]
    assert client.post(f"/api/v1/ocr/{doc_id}/process", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    blocked = client.post(f"/api/v1/ocr/{doc_id}/verify", headers={"Authorization": f"Bearer {token}"},
        json={"title": "RX", "record_type": "prescription", "final_clinical_data": {"medications": []}})
    assert blocked.status_code == 400

    pending = {"medications": [{"id": "m1", "medicineName": "Synthetic drug", "status": "pending"}], "labs": []}
    assert client.put(f"/api/v1/ocr/{doc_id}/review", headers={"Authorization": f"Bearer {token}"}, json={"corrected_fields": pending}).status_code == 200
    still_pending = client.post(f"/api/v1/ocr/{doc_id}/verify", headers={"Authorization": f"Bearer {token}"},
        json={"title": "RX", "record_type": "prescription", "final_clinical_data": pending})
    assert still_pending.status_code == 400

    confirmed = {"medications": [
        {"id": "m1", "medicineName": "Confirmed synthetic medicine", "status": "confirmed"},
        {"id": "m2", "medicineName": "Rejected synthetic medicine", "status": "rejected"},
    ], "labs": []}
    assert client.put(f"/api/v1/ocr/{doc_id}/review", headers={"Authorization": f"Bearer {token}"}, json={"corrected_fields": confirmed}).status_code == 200
    saved = client.post(f"/api/v1/ocr/{doc_id}/verify", headers={"Authorization": f"Bearer {token}"},
        json={"title": "RX", "record_type": "prescription", "final_clinical_data": confirmed})
    assert saved.status_code == 201
    names = [m["medicineName"] for m in saved.json()["clinical_data"]["medications"]]
    assert names == ["Confirmed synthetic medicine"]


def test_healthpass_token_is_allowlisted_and_revocable(client):
    _, token, _ = _register_and_login_patient(client, "healthpass_contract@example.com")
    auth = {"Authorization": f"Bearer {token}"}
    created = client.post("/api/v1/patients/me/healthpass/tokens", headers=auth,
        json={"approved_fields": ["full_name", "blood_group"], "ttl_minutes": 20})
    assert created.status_code == 201
    body = created.json()
    assert "patient" not in body["qr_payload"].lower()
    resolved = client.get(f"/api/v1/emergency/{body['access_token']}")
    assert resolved.status_code == 200
    assert set(resolved.json()["data"]) <= {"full_name", "blood_group"}
    assert "password" not in str(resolved.json()).lower()
    revoked = client.post(f"/api/v1/patients/me/healthpass/tokens/{body['id']}/revoke", headers=auth)
    assert revoked.status_code == 200
    assert client.get(f"/api/v1/emergency/{body['access_token']}").status_code == 403


def test_patient_intelligence_does_not_report_mock_analysis_as_success(client):
    _, token, _ = _register_and_login_patient(client, "intelligence_unavailable@example.com")
    response = client.get("/api/v1/summary", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 503


def test_intelligence_receives_only_persisted_verified_records_and_patient_allergies(client, db_session, monkeypatch):
    registered, token, _ = _register_and_login_patient(client, "analysis_contract@example.com")
    user = db_session.query(User).filter(User.id == uuid.UUID(registered["id"])).first()
    patient = db_session.query(PatientProfile).filter(PatientProfile.user_id == user.id).first()
    patient.allergies = ["Penicillin"]
    db_session.add_all([
        MedicalRecord(patient_id=patient.id, record_type="prescription", title="Pending record", clinical_data={
            "medications": [{"medicineName": "Unverified", "status": "pending"}]}, record_date=datetime.now(timezone.utc),
            is_patient_verified=False, verified_at=datetime.now(timezone.utc)),
        MedicalRecord(patient_id=patient.id, record_type="prescription", title="Confirmed record", clinical_data={
            "medications": [{"medicineName": "Confirmed synthetic medicine", "status": "confirmed"}]}, record_date=datetime.now(timezone.utc),
            is_patient_verified=True, verified_at=datetime.now(timezone.utc)),
    ])
    db_session.commit()
    captured = {}

    def fake_analyze(self, patient_id, records, allergies):
        captured.update(patient_id=patient_id, records=records, allergies=allergies)
        return {"status": "completed", "summary": {"generatedAt": "now", "english": {}, "hindi": {}, "citations": [], "disclaimer": "Prototype."}}

    monkeypatch.setattr(MedicalIntelligenceClient, "analyze", fake_analyze)
    response = client.get("/api/v1/summary", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert len(captured["records"]) == 1
    assert captured["records"][0]["title"] == "Confirmed record"
    assert captured["allergies"] == [{"substance": "Penicillin", "verification_status": "verified"}]
