import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_patient
from app.db.database import get_db
from app.models.patient import PatientProfile
from app.schemas.medical_record import MedicalRecordResponse, ManualRecordCreate
from app.models.medical_record import MedicalRecord
from app.services.audit_service import record_audit_event
from app.services import medical_record_service

router = APIRouter(prefix="/records", tags=["Medical Records"])


@router.post("", response_model=MedicalRecordResponse, status_code=status.HTTP_201_CREATED)
def create_manual_record(payload: ManualRecordCreate, patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    # Patient-entered records are explicitly attributed and patient-confirmed at submission.
    clinical_data = {**payload.clinical_data, "provenance": "patient_entered", "patient_confirmed": True, "clinical_validation": "not_claimed"}
    record = MedicalRecord(patient_id=patient.id, record_type=payload.record_type, title=payload.title,
        summary=payload.summary, clinical_data=clinical_data, record_date=payload.record_date or datetime.now(timezone.utc),
        is_patient_verified=True, verified_at=datetime.now(timezone.utc))
    db.add(record)
    db.commit()
    db.refresh(record)
    record_audit_event(db, action="record.patient_entered", resource_type="medical_record", resource_id=str(record.id), actor_user_id=patient.user_id, actor_role="patient")
    return record


@router.get("", response_model=list[MedicalRecordResponse])
def list_records(
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return medical_record_service.list_patient_records(db, patient)


@router.get("/timeline", response_model=list[MedicalRecordResponse])
def get_records_timeline(
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return medical_record_service.list_patient_records(db, patient)


@router.get("/{record_id}", response_model=MedicalRecordResponse)
def get_record(
    record_id: uuid.UUID,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return medical_record_service.get_patient_record(db, patient, record_id)
