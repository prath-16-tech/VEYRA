import uuid
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.doctor import DoctorProfile
from app.models.medical_record import MedicalRecord
from app.models.patient import PatientProfile
from app.services.audit_service import record_audit_event
from app.services.consent_service import validate_doctor_consent


def list_patient_records(db: Session, patient: PatientProfile) -> list[MedicalRecord]:
    return (
        db.query(MedicalRecord)
        .filter(MedicalRecord.patient_id == patient.id, MedicalRecord.is_patient_verified.is_(True))
        .order_by(MedicalRecord.record_date.desc())
        .all()
    )


def get_patient_record(db: Session, patient: PatientProfile, record_id: uuid.UUID) -> MedicalRecord:
    record = (
        db.query(MedicalRecord)
        .filter(MedicalRecord.id == record_id, MedicalRecord.patient_id == patient.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")
    return record


def get_patient_records_for_doctor(
    db: Session,
    doctor: DoctorProfile,
    patient_id: uuid.UUID,
) -> list[MedicalRecord]:
    validate_doctor_consent(db, doctor, patient_id, required_scope="medical_records:read")
    records = (
        db.query(MedicalRecord)
        .filter(MedicalRecord.patient_id == patient_id, MedicalRecord.is_patient_verified.is_(True))
        .order_by(MedicalRecord.record_date.desc())
        .all()
    )
    record_audit_event(
        db,
        action="doctor.records.access",
        resource_type="patient_profile",
        resource_id=str(patient_id),
        actor_user_id=doctor.user_id,
        actor_role="doctor",
        details={"records_returned": len(records)},
    )
    return records
