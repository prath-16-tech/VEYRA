from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_patient
from app.db.database import get_db
from app.models.patient import PatientProfile
from app.schemas.patient import PatientProfileResponse, PatientProfileUpdate
from app.services import patient_service

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get("/me", response_model=PatientProfileResponse)
def get_my_patient_profile(patient: PatientProfile = Depends(require_patient)):
    return patient


@router.put("/me", response_model=PatientProfileResponse)
def update_my_patient_profile(
    payload: PatientProfileUpdate,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return patient_service.update_patient_profile(db, patient, payload)
