"""Tests for duplicate detection, interaction checker, allergy cross-check, and safety gating."""

from app.schemas.common import InteractionCheckStatus, SeverityLevel
from app.schemas.records import MedicalRecordInput, PatientAllergyInput


def _make_rx(rec_id: str, meds: list[dict], *, verified: bool = True, status: str = "verified", doc_id: str = None):
    return MedicalRecordInput(
        id=rec_id,
        document_id=doc_id or f"doc_{rec_id}",
        document_title=f"Prescription {rec_id}",
        record_type="prescription",
        title=f"Prescription {rec_id}",
        record_date="2026-12-10T10:00:00Z",
        is_patient_verified=verified,
        verification_status=status,
        clinical_data={"medications": meds},
    )


def test_duplicate_active_ingredient_across_brand_and_fdc(services):
    r1 = _make_rx("r1", [{"medicine_name": "Dolo 650", "strength": "650 mg"}])
    r2 = _make_rx("r2", [{"medicine_name": "Combiflam", "strength": "400 mg / 325 mg"}])
    report = services.safety_engine.check_records(
        patient_id="p_dup",
        records=[r1, r2],
        allergies=[],
    )
    assert len(report.duplicate_ingredients) == 1
    dup = report.duplicate_ingredients[0]
    assert dup.ingredient_id == "ING-PARACETAMOL"
    assert dup.severity == SeverityLevel.HIGH
    assert len(dup.record_references) == 2
    assert dup.source.source_id


def test_unverified_records_excluded_from_all_safety_checks(services):
    r_verified = _make_rx("r_ok", [{"medicine_name": "Dolo 650", "strength": "650 mg"}])
    r_pending = _make_rx(
        "r_pend",
        [
            {"medicine_name": "Combiflam", "strength": "400 mg / 325 mg"},
            {"medicine_name": "Augmentin 625 Duo"},
        ],
        verified=False,
        status="pending_verification",
    )
    allergies = [PatientAllergyInput(substance="Penicillin", verification_status="verified")]
    report = services.safety_engine.check_records(
        patient_id="p_gate",
        records=[r_verified, r_pending],
        allergies=allergies,
    )
    assert report.verified_records_evaluated == 1
    assert report.unverified_records_excluded == 1
    assert report.duplicate_ingredients == []
    assert report.allergy_flags == []


def test_known_interaction_matched_and_unknown_explicitly_labelled(services):
    r1 = _make_rx(
        "r_int1",
        [
            {"medicine_name": "Warf 5", "strength": "5 mg"},
            {"medicine_name": "Ecosprin 75", "strength": "75 mg"},
            {"medicine_name": "Montair 10", "strength": "10 mg"},
        ],
    )
    report = services.safety_engine.check_records(patient_id="p_int", records=[r1], allergies=[])
    assert any(
        {i.ingredient_a_id, i.ingredient_b_id} == {"ING-WARFARIN", "ING-ASPIRIN"}
        and i.severity == SeverityLevel.HIGH
        and i.source.reference_citation
        for i in report.interactions
    )
    # Warfarin + Montelukast is NOT in the curated dataset -> MUST appear as UNKNOWN
    assert any(
        {p.ingredient_a_id, p.ingredient_b_id} == {"ING-WARFARIN", "ING-MONTELUKAST"}
        and p.status == InteractionCheckStatus.UNKNOWN
        for p in report.unknown_interaction_pairs
    )


def test_allergy_cross_check_direct_cross_reactive_and_uncertain(services):
    rx = _make_rx(
        "r_alg",
        [
            {"medicine_name": "Augmentin 625 Duo"},
            {"medicine_name": "Taxim-O 200"},
        ],
    )
    allergies = [
        PatientAllergyInput(substance="Penicillin", verification_status="verified"),
        PatientAllergyInput(substance="Mystery tea", verification_status="uncertain"),
        PatientAllergyInput(substance="Latex", verification_status="verified"),
    ]
    report = services.safety_engine.check_records(patient_id="p_alg", records=[rx], allergies=allergies)
    direct = [f for f in report.allergy_flags if f.match_type in ("direct_ingredient", "drug_class")]
    cross = [f for f in report.allergy_flags if f.match_type == "cross_reactive_class"]
    assert any(f.matched_ingredient_id == "ING-AMOXICILLIN" for f in direct)
    assert any(f.matched_ingredient_id == "ING-CEFIXIME" for f in cross)
    assert len(report.uncertain_allergies) == 2
    statuses = {u.status for u in report.uncertain_allergies}
    assert statuses == {"unconfirmed_allergy", "unmapped_allergy_term"}
    assert report.frontend_alerts
    assert all(a.evidenceSource for a in report.frontend_alerts)
