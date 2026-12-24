import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from datetime import date, datetime, timezone
from app.core.dependencies import require_doctor, require_verified_doctor, get_current_user
from app.db.database import get_db
from app.models.doctor import DoctorProfile
from app.models.patient import PatientProfile
from app.schemas.doctor import DoctorProfileResponse, DoctorProfileUpdate
from app.schemas.medical_record import MedicalRecordResponse
from app.services import doctor_service, medical_record_service
from app.models.consent import Consent, ConsentStatus
from app.models.user import User, UserRole
from fastapi import HTTPException, status

router = APIRouter(prefix="/doctors", tags=["Doctors"])


@router.get("/patients")
def list_consented_patients(doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    grants = db.query(Consent).filter(Consent.doctor_id == doctor.id, Consent.status == ConsentStatus.ACTIVE).all()
    result = []
    for grant in grants:
        expires = grant.expires_at if grant.expires_at.tzinfo else grant.expires_at.replace(tzinfo=timezone.utc)
        if expires <= now or (grant.starts_at if grant.starts_at.tzinfo else grant.starts_at.replace(tzinfo=timezone.utc)) > now:
            continue
        patient = db.query(PatientProfile).filter(PatientProfile.id == grant.patient_id).first()
        user = db.query(User).filter(User.id == patient.user_id).first() if patient else None
        if not patient or not user:
            continue
        scope_parts = {part.strip() for part in grant.scope.replace(";", ",").split(",")}
        category_map = {"prescriptions:read": "Prescriptions", "lab_reports:read": "Lab Reports",
            "medical_timeline:read": "Medical Timeline", "safety:read": "Medicine Safety Alerts", "summary:read": "AI Health Summary"}
        age = None
        if patient.date_of_birth:
            age = date.today().year - patient.date_of_birth.year - ((date.today().month, date.today().day) < (patient.date_of_birth.month, patient.date_of_birth.day))
        result.append({"id": str(patient.id), "fullName": user.full_name, "age": age,
            "gender": patient.gender, "bloodGroup": patient.blood_group, "accessStatus": "ACTIVE",
            "consentExpiresAt": expires.isoformat(), "grantedCategories": [category_map[s] for s in scope_parts if s in category_map],
            "lastVisitDate": None, "activeAlertsCount": None, "conditions": patient.chronic_conditions or []})
    return result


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


@router.post("/{doctor_id}/verify")
def verify_doctor(doctor_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required.")
    doctor = db.query(DoctorProfile).filter(DoctorProfile.id == doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    doctor.is_verified = True
    db.commit()
    db.refresh(doctor)
    return doctor
