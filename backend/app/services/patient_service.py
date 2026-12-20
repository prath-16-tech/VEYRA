from sqlalchemy.orm import Session

from app.models.patient import PatientProfile
from app.schemas.patient import PatientProfileUpdate
from app.services.audit_service import record_audit_event


def update_patient_profile(
    db: Session,
    patient: PatientProfile,
    payload: PatientProfileUpdate,
) -> PatientProfile:
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(patient, field, value)
    db.commit()
    db.refresh(patient)

    record_audit_event(
        db,
        action="patient.profile.update",
        resource_type="patient_profile",
        resource_id=str(patient.id),
        actor_user_id=patient.user_id,
        actor_role="patient",
    )
    return patient
