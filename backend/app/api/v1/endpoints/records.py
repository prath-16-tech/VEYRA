import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_patient
from app.db.database import get_db
from app.models.patient import PatientProfile
from app.schemas.medical_record import MedicalRecordResponse
from app.services import medical_record_service

router = APIRouter(prefix="/records", tags=["Medical Records"])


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
