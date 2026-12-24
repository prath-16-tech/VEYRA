"""Patient-owned short-lived emergency access tokens and minimal public views."""
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import require_patient
from app.db.database import get_db
from app.models.emergency_token import EmergencyAccessToken
from app.models.medical_record import MedicalRecord
from app.models.patient import PatientProfile
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Emergency HealthPass"])
EmergencyField = Literal["healthpass_id", "full_name", "date_of_birth", "blood_group", "allergies", "medical_conditions", "emergency_contact", "active_medications"]


class TokenCreateRequest(BaseModel):
    approved_fields: list[EmergencyField] = Field(min_length=1)
    ttl_minutes: int = Field(default=60, ge=1, le=1440)


@router.post("/patients/me/healthpass/tokens", status_code=201)
def create_token(payload: TokenCreateRequest, patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    settings = get_settings()
    if payload.ttl_minutes > settings.EMERGENCY_MAX_TTL_MINUTES:
        raise HTTPException(status_code=422, detail="Emergency token lifetime exceeds configured maximum.")
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    row = EmergencyAccessToken(patient_id=patient.id, token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        approved_fields=list(dict.fromkeys(payload.approved_fields)), expires_at=now + timedelta(minutes=payload.ttl_minutes))
    db.add(row)
    db.commit()
    db.refresh(row)
    record_audit_event(db, action="healthpass.token.create", resource_type="emergency_token", resource_id=str(row.id),
        actor_user_id=patient.user_id, actor_role="patient", details={"approved_fields": row.approved_fields})
    qr_payload = f"{settings.EMERGENCY_QR_BASE_URL.rstrip('/')}/{raw_token}" if settings.EMERGENCY_QR_BASE_URL else raw_token
    return {"id": str(row.id), "access_token": raw_token, "qr_payload": qr_payload,
        "approved_fields": row.approved_fields, "expires_at": row.expires_at.isoformat()}


@router.get("/patients/me/healthpass/tokens")
def list_tokens(patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = db.query(EmergencyAccessToken).filter(EmergencyAccessToken.patient_id == patient.id).order_by(EmergencyAccessToken.created_at.desc()).all()
    return [{"id": str(row.id), "approved_fields": row.approved_fields, "expires_at": row.expires_at.isoformat(),
        "status": "revoked" if row.revoked_at else "expired" if (row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)) <= now else "active"} for row in rows]


@router.post("/patients/me/healthpass/tokens/{token_id}/revoke")
def revoke_token(token_id: uuid.UUID, patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    row = db.query(EmergencyAccessToken).filter(EmergencyAccessToken.id == token_id, EmergencyAccessToken.patient_id == patient.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Emergency token not found.")
    if row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        db.commit()
        record_audit_event(db, action="healthpass.token.revoke", resource_type="emergency_token", resource_id=str(row.id),
            actor_user_id=patient.user_id, actor_role="patient")
    return {"status": "revoked"}


@router.get("/emergency/{raw_token}")
def resolve_token(raw_token: str, db: Session = Depends(get_db)):
    digest = hashlib.sha256(raw_token.encode()).hexdigest()
    row = db.query(EmergencyAccessToken).filter(EmergencyAccessToken.token_hash == digest).first()
    now = datetime.now(timezone.utc)
    if not row:
        record_audit_event(db, action="healthpass.access.denied", resource_type="emergency_token", status="denied")
        raise HTTPException(status_code=404, detail="Emergency token is invalid.")
    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
    if row.revoked_at or expires <= now:
        record_audit_event(db, action="healthpass.access.denied", resource_type="emergency_token", resource_id=str(row.id), status="denied")
        raise HTTPException(status_code=403, detail="Emergency token is expired or revoked.")
    patient = db.query(PatientProfile).filter(PatientProfile.id == row.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Emergency profile not found.")
    user = patient.user
    full = {"healthpass_id": patient.healthpass_id, "full_name": user.full_name,
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "blood_group": patient.blood_group, "allergies": patient.allergies or [],
        "medical_conditions": patient.chronic_conditions or [],
        "emergency_contact": {"name": patient.emergency_contact_name, "phone": patient.emergency_contact_phone}}
    if "active_medications" in row.approved_fields:
        medications = []
        records = db.query(MedicalRecord).filter(MedicalRecord.patient_id == patient.id, MedicalRecord.is_patient_verified.is_(True)).all()
        for record in records:
            for med in (record.clinical_data or {}).get("medications", []):
                if isinstance(med, dict) and str(med.get("status", "verified")).lower() not in {"pending", "rejected"}:
                    medications.append({k: med.get(k) for k in ("medicineName", "medicine_name", "strength", "frequency") if med.get(k) is not None})
        full["active_medications"] = medications
    data = {field: full[field] for field in row.approved_fields if field in full}
    record_audit_event(db, action="healthpass.access.granted", resource_type="emergency_token", resource_id=str(row.id),
        actor_role="emergency", details={"approved_fields": list(data)})
    return {"expires_at": row.expires_at.isoformat(), "approved_fields": list(data), "data": data,
        "disclaimer": "Healthcare prototype. Not a diagnostic or prescribing system."}
