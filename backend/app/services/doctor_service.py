from sqlalchemy.orm import Session

from app.models.doctor import DoctorProfile
from app.schemas.doctor import DoctorProfileUpdate
from app.services.audit_service import record_audit_event


def update_doctor_profile(
    db: Session,
    doctor: DoctorProfile,
    payload: DoctorProfileUpdate,
) -> DoctorProfile:
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(doctor, field, value)
    db.commit()
    db.refresh(doctor)

    record_audit_event(
        db,
        action="doctor.profile.update",
        resource_type="doctor_profile",
        resource_id=str(doctor.id),
        actor_user_id=doctor.user_id,
        actor_role="doctor",
    )
    return doctor
