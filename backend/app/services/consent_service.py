import uuid
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.consent import Consent, ConsentStatus
from app.models.doctor import DoctorProfile
from app.models.patient import PatientProfile
from app.schemas.consent import ConsentCreateRequest
from app.services.audit_service import record_audit_event


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sync_expired_status(db: Session, consent: Consent) -> Consent:
    now = datetime.now(timezone.utc)
    if consent.status == ConsentStatus.ACTIVE and _ensure_utc(consent.expires_at) <= now:
        consent.status = ConsentStatus.EXPIRED
        db.commit()
        db.refresh(consent)
    return consent


def grant_consent(
    db: Session,
    patient: PatientProfile,
    payload: ConsentCreateRequest,
) -> Consent:
    doctor = db.query(DoctorProfile).filter(DoctorProfile.id == payload.doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")
    if not doctor.is_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Consent can only be granted to a verified doctor.")

    starts_at = _ensure_utc(payload.starts_at) if payload.starts_at else datetime.now(timezone.utc)
    expires_at = _ensure_utc(payload.expires_at)
    if expires_at <= starts_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consent expiry must be after the start time.",
        )

    consent = Consent(
        patient_id=patient.id,
        doctor_id=doctor.id,
        scope=payload.scope,
        purpose=payload.purpose,
        status=ConsentStatus.ACTIVE,
        starts_at=starts_at,
        expires_at=expires_at,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)

    record_audit_event(
        db,
        action="consent.grant",
        resource_type="consent",
        resource_id=str(consent.id),
        actor_user_id=patient.user_id,
        actor_role="patient",
        details={"doctor_id": str(doctor.id), "scope": consent.scope},
    )
    return consent


def list_patient_consents(db: Session, patient: PatientProfile) -> list[Consent]:
    consents = (
        db.query(Consent)
        .filter(Consent.patient_id == patient.id)
        .order_by(Consent.created_at.desc())
        .all()
    )
    return [_sync_expired_status(db, c) for c in consents]


def get_patient_consent(db: Session, patient: PatientProfile, consent_id: uuid.UUID) -> Consent:
    consent = (
        db.query(Consent)
        .filter(Consent.id == consent_id, Consent.patient_id == patient.id)
        .first()
    )
    if not consent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent not found.")
    return _sync_expired_status(db, consent)


def revoke_consent(db: Session, patient: PatientProfile, consent_id: uuid.UUID) -> Consent:
    consent = get_patient_consent(db, patient, consent_id)
    if consent.status == ConsentStatus.REVOKED:
        return consent

    consent.status = ConsentStatus.REVOKED
    consent.revoked_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(consent)

    record_audit_event(
        db,
        action="consent.revoke",
        resource_type="consent",
        resource_id=str(consent.id),
        actor_user_id=patient.user_id,
        actor_role="patient",
        details={"doctor_id": str(consent.doctor_id)},
    )
    return consent


def validate_doctor_consent(
    db: Session,
    doctor: DoctorProfile,
    patient_id: uuid.UUID,
    required_scope: str = "medical_records:read",
) -> Consent:
    """Backend-enforced consent validation for every doctor-facing record access."""
    now = datetime.now(timezone.utc)
    consents = (
        db.query(Consent)
        .filter(
            Consent.patient_id == patient_id,
            Consent.doctor_id == doctor.id,
            Consent.status == ConsentStatus.ACTIVE,
        )
        .all()
    )
    for consent in consents:
        _sync_expired_status(db, consent)
        if (
            consent.status == ConsentStatus.ACTIVE
            and _ensure_utc(consent.starts_at) <= now < _ensure_utc(consent.expires_at)
            and (
                required_scope in {part.strip() for part in consent.scope.replace(";", ",").split(",")}
                or (required_scope == "medical_records:read" and any(part.strip().endswith(":read") for part in consent.scope.replace(";", ",").split(",")))
                or consent.scope in ("all", "*")
            )
        ):
            return consent

    record_audit_event(
        db,
        action="doctor.access.denied",
        resource_type="patient_profile",
        resource_id=str(patient_id),
        actor_user_id=doctor.user_id,
        actor_role="doctor",
        status="denied",
        details={"reason": "No active, non-expired consent with required scope"},
    )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: no active, non-expired patient consent found.",
    )
