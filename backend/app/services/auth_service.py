import secrets
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException, status
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.doctor import DoctorProfile
from app.models.patient import PatientProfile
from app.models.user import RevokedToken, User, UserRole
from app.schemas.auth import (
    DoctorRegisterRequest,
    LoginRequest,
    PatientRegisterRequest,
    TokenResponse,
)
from app.services.audit_service import record_audit_event


def _generate_healthpass_id(db: Session) -> str:
    for _ in range(10):
        candidate = f"HP-{secrets.token_hex(4).upper()}"
        if not db.query(PatientProfile).filter(PatientProfile.healthpass_id == candidate).first():
            return candidate
    raise HTTPException(status_code=500, detail="Failed to generate unique HealthPass ID.")


def register_patient(db: Session, payload: PatientRegisterRequest) -> User:
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")

    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole.PATIENT,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = PatientProfile(
        user_id=user.id,
        healthpass_id=_generate_healthpass_id(db),
        phone=payload.phone,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)

    record_audit_event(
        db,
        action="user.register.patient",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        actor_role=user.role.value,
        details={"healthpass_id": profile.healthpass_id},
    )
    return user


def register_doctor(db: Session, payload: DoctorRegisterRequest) -> User:
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    if db.query(DoctorProfile).filter(DoctorProfile.registration_number == payload.registration_number).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Registration number is already in use.")

    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole.DOCTOR,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = DoctorProfile(
        user_id=user.id,
        specialization=payload.specialization,
        registration_number=payload.registration_number,
        hospital_affiliation=payload.hospital_affiliation,
        phone=payload.phone,
        is_verified=False,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)

    record_audit_event(
        db,
        action="user.register.doctor",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        actor_role=user.role.value,
        details={"registration_number": profile.registration_number},
    )
    return user


def authenticate_user(db: Session, payload: LoginRequest) -> TokenResponse:
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        record_audit_event(
            db,
            action="auth.login.failed",
            resource_type="user",
            status="failure",
            details={"email": payload.email.lower()},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive.")

    access_token = create_access_token(subject=str(user.id), role=user.role.value)
    refresh_token = create_refresh_token(subject=str(user.id), role=user.role.value)

    record_audit_event(
        db,
        action="auth.login.success",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        actor_role=user.role.value,
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def refresh_access_token(db: Session, refresh_token: str) -> TokenResponse:
    try:
        payload = decode_token(refresh_token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.")

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type.")

    jti = payload.get("jti")
    if jti and db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked.")

    sub = payload.get("sub")
    role = payload.get("role")
    if not sub or not role:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token payload.")

    try:
        user_id = uuid.UUID(sub)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token subject.") from exc
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user or user.role.value != role:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token user is unavailable.")
    if jti and payload.get("exp"):
        db.add(RevokedToken(jti=jti, expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc)))
        db.commit()

    new_access = create_access_token(subject=str(user.id), role=user.role.value)
    new_refresh = create_refresh_token(subject=str(user.id), role=user.role.value)
    return TokenResponse(access_token=new_access, refresh_token=new_refresh)


def logout_token(db: Session, token: str, user: User) -> None:
    try:
        payload = decode_token(token)
    except JWTError:
        return
    jti = payload.get("jti")
    exp = payload.get("exp")
    if jti and exp:
        if not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
            expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
            db.add(RevokedToken(jti=jti, expires_at=expires_at))
            db.commit()
    record_audit_event(
        db,
        action="auth.logout",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        actor_role=user.role.value,
    )
