import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_patient
from app.db.database import get_db
from app.models.patient import PatientProfile
from app.schemas.consent import ConsentCreateRequest, ConsentResponse
from app.services import consent_service
from app.models.user import User
from app.models.consent import ConsentStatus
from app.models.doctor import DoctorProfile

router = APIRouter(prefix="/consents", tags=["Consents"])


@router.get("/doctors")
def list_verified_doctors(patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    rows = db.query(DoctorProfile).filter(DoctorProfile.is_verified.is_(True)).all()
    return [{"id": str(d.id), "name": d.user.full_name, "speciality": d.specialization,
             "hospital": d.hospital_affiliation or ""} for d in rows]


@router.post("", response_model=ConsentResponse, status_code=status.HTTP_201_CREATED)
def grant_consent(
    payload: ConsentCreateRequest,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return consent_service.grant_consent(db, patient, payload)


@router.get("", response_model=list[ConsentResponse])
def list_consents(
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return consent_service.list_patient_consents(db, patient)


@router.get("/{consent_id}", response_model=ConsentResponse)
def get_consent(
    consent_id: uuid.UUID,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return consent_service.get_patient_consent(db, patient, consent_id)


@router.post("/{consent_id}/revoke", response_model=ConsentResponse)
def revoke_consent(
    consent_id: uuid.UUID,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return consent_service.revoke_consent(db, patient, consent_id)
