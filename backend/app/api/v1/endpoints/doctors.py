import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_doctor, require_verified_doctor
from app.db.database import get_db
from app.models.doctor import DoctorProfile
from app.schemas.doctor import DoctorProfileResponse, DoctorProfileUpdate
from app.schemas.medical_record import MedicalRecordResponse
from app.services import doctor_service, medical_record_service

router = APIRouter(prefix="/doctors", tags=["Doctors"])


@router.get("/me", response_model=DoctorProfileResponse)
def get_my_doctor_profile(doctor: DoctorProfile = Depends(require_doctor)):
    return doctor


@router.put("/me", response_model=DoctorProfileResponse)
def update_my_doctor_profile(
    payload: DoctorProfileUpdate,
    doctor: DoctorProfile = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    return doctor_service.update_doctor_profile(db, doctor, payload)


@router.get("/patients/{patient_id}/records", response_model=list[MedicalRecordResponse])
def get_consented_patient_records(
    patient_id: uuid.UUID,
    doctor: DoctorProfile = Depends(require_verified_doctor),
    db: Session = Depends(get_db),
):
    return medical_record_service.get_patient_records_for_doctor(db, doctor, patient_id)
