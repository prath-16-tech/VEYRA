"""Authenticated patient-facing views backed by persisted, verified records."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import uuid
from app.core.dependencies import require_patient, require_verified_doctor
from app.db.database import get_db
from app.integrations.medical_intelligence_client import MedicalIntelligenceClient
from app.models.medical_record import MedicalRecord
from app.models.patient import PatientProfile
from app.models.doctor import DoctorProfile
from app.models.consultation import DoctorPrescription
from app.services.consent_service import validate_doctor_consent

router = APIRouter(tags=["Patient Intelligence"])


def _analysis(patient: PatientProfile, db: Session) -> dict:
    records = (
        db.query(MedicalRecord)
        .filter(MedicalRecord.patient_id == patient.id, MedicalRecord.is_patient_verified.is_(True))
        .order_by(MedicalRecord.record_date.desc())
        .all()
    )
    payload = []
    for record in records:
        payload.append({
            "id": str(record.id), "patient_id": str(record.patient_id),
            "document_id": str(record.document_id) if record.document_id else None,
            "record_type": record.record_type, "title": record.title,
            "document_title": record.document.original_filename if record.document else record.title,
            "summary": record.summary, "clinical_data": record.clinical_data or {},
            "record_date": record.record_date.isoformat(), "is_patient_verified": True,
            "verification_status": "verified", "verified_at": record.verified_at.isoformat(),
        })
    allergies = [
        {"substance": allergy, "verification_status": "verified"}
        for allergy in (patient.allergies or []) if allergy.strip()
    ]
    try:
        result = MedicalIntelligenceClient().analyze(str(patient.id), payload, allergies)
        if result.get("status") == "mock_adapter":
            raise RuntimeError("Medical Intelligence mock adapter is active; no clinical analysis was performed.")
        return result
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Medical Intelligence unavailable: {exc}") from exc


def _safety_alerts(result: dict) -> list[dict]:
    safety = result.get("safety", {})
    alerts = list(safety.get("frontend_alerts", []))
    for pair in safety.get("unknown_interaction_pairs", []):
        alerts.append({
            "id": f"unknown:{pair.get('ingredient_a_id')}:{pair.get('ingredient_b_id')}",
            "severity": "INFO", "category": "Documented drug interactions",
            "title": f"Interaction evidence unavailable: {pair.get('ingredient_a_name')} + {pair.get('ingredient_b_name')}",
            "involvedMedicines": pair.get("involved_medicines", []),
            "reason": pair.get("note", "The interaction is unknown; absence of a reference is not evidence of safety."),
            "evidenceSource": "Interaction dataset coverage", "reviewStatus": "Pending Review",
            "detectedAt": safety.get("checked_at", ""),
        })
    return alerts


@router.get("/timeline")
def get_timeline(patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    result = _analysis(patient, db)
    events = result.get("timeline", {}).get("events", [])
    return [{**event, "date": event.get("date") or "", "verified": True} for event in events]


@router.get("/summary")
def get_summary(patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    return _analysis(patient, db).get("summary", {})


@router.get("/safety/alerts")
def get_safety_alerts(patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    return _safety_alerts(_analysis(patient, db))


@router.get("/prescriptions")
def get_prescriptions(patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    records = (
        db.query(MedicalRecord)
        .filter(MedicalRecord.patient_id == patient.id, MedicalRecord.is_patient_verified.is_(True), MedicalRecord.record_type == "prescription")
        .order_by(MedicalRecord.record_date.desc()).all()
    )
    rows = []
    for record in records:
        for med in (record.clinical_data or {}).get("medications", []):
            if not isinstance(med, dict) or str(med.get("status", "")).lower() in {"pending", "rejected"}:
                continue
            rows.append({
                "id": f"{record.id}:{med.get('id', len(rows))}",
                "medicineName": med.get("medicineName") or med.get("medicine_name", ""),
                "strength": med.get("strength", ""), "prescribingDoctor": "",
                "date": record.record_date.date().isoformat(), "dosage": med.get("dosage", ""),
                "frequency": med.get("frequency", ""), "duration": med.get("duration", ""),
                "instructions": med.get("instructions"), "status": "Active",
                "sourceDocumentId": str(record.document_id) if record.document_id else None,
                "sourceDocumentTitle": record.document.original_filename if record.document else record.title,
            })
    doctor_rows = db.query(DoctorPrescription).filter(DoctorPrescription.patient_id == patient.id).order_by(DoctorPrescription.created_at.desc()).all()
    for row in doctor_rows:
        item = {
            "id": str(row.id), "medicineName": row.medicine, "strength": row.strength,
            "prescribingDoctor": row.doctor.user.full_name, "date": row.created_at.date().isoformat(),
            "dosage": row.dosage, "frequency": row.frequency, "duration": row.duration,
            "instructions": row.instructions, "status": row.status, "provenance": "doctor_authored",
        }
        rows.append(item)
    return rows


@router.get("/doctors/patients/{patient_id}/safety")
def get_consented_patient_safety(patient_id: uuid.UUID, doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    validate_doctor_consent(db, doctor, patient_id, required_scope="safety:read")
    patient = db.query(PatientProfile).filter(PatientProfile.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return _safety_alerts(_analysis(patient, db))


@router.get("/doctors/patients/{patient_id}/summary")
def get_consented_patient_summary(patient_id: uuid.UUID, doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    validate_doctor_consent(db, doctor, patient_id, required_scope="summary:read")
    patient = db.query(PatientProfile).filter(PatientProfile.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return _analysis(patient, db).get("summary", {})
