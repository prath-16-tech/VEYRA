"""
Emergency HealthPass domain service (Person 04).

Responsibilities:
- Generate cryptographically random, expiring, revocable emergency tokens.
- Store only SHA-256 token hashes via `EmergencyTokenRepository`.
- Build QR payload text containing ONLY the opaque token or `qr_base_url/<token>`
  (NEVER patient data; does NOT render a QR image).
- Project ONLY patient-approved fields and fail closed by excluding omitted, unknown,
  pending, uncertain, or rejected allergies/medications.
- Emit structured, PHI-free access-log events via `EmergencyAccessLogger`.

Out of scope (owned by Person 02's shared backend):
- Authentication, JWT/RBAC, patient ownership enforcement, PostgreSQL tables, public HTTP routes.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional
from urllib.parse import urlparse

from app.config import get_settings
from app.emergency.interfaces import (
    EmergencyAccessLogger,
    EmergencyTokenRepository,
)
from app.logging_config import get_logger
from app.schemas.emergency import (
    EmergencyAccessLogEvent,
    EmergencyAccessOutcome,
    EmergencyField,
    EmergencyProfileInput,
    EmergencyProfileViewResponse,
    EmergencyTokenCreateRequest,
    EmergencyTokenCreateResponse,
    EmergencyTokenRecord,
    EmergencyTokenStatus,
    EmergencyTokenSummary,
)

logger = get_logger("emergency.service")

VERIFIED_ENTRY_STATUSES = frozenset({"verified", "confirmed"})


class EmergencyTokenError(Exception):
    """Base exception for Emergency HealthPass token failures."""


class EmergencyTokenNotFoundError(EmergencyTokenError):
    """Raised when an emergency token cannot be found."""


class EmergencyTokenExpiredError(EmergencyTokenError):
    """Raised when an emergency token has expired."""


class EmergencyTokenRevokedError(EmergencyTokenError):
    """Raised when an emergency token has been revoked by the patient."""


def hash_emergency_token(raw_token: str) -> str:
    """Hash a raw bearer token with SHA-256 before persistence or lookup."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalise_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class EmergencyHealthPassService:
    """Core logic for Emergency HealthPass tokens, QR payloads, filtering, and access logging."""

    def __init__(
        self,
        repository: EmergencyTokenRepository,
        access_logger: EmergencyAccessLogger,
        *,
        qr_base_url: Optional[str] = None,
        default_ttl_minutes: Optional[int] = None,
        max_ttl_minutes: Optional[int] = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        settings = get_settings()
        self.repository = repository
        self.access_logger = access_logger
        self.qr_base_url = (
            qr_base_url if qr_base_url is not None else settings.EMERGENCY_QR_BASE_URL
        ).strip()
        self.default_ttl_minutes = (
            default_ttl_minutes
            if default_ttl_minutes is not None
            else settings.EMERGENCY_DEFAULT_TTL_MINUTES
        )
        self.max_ttl_minutes = (
            max_ttl_minutes
            if max_ttl_minutes is not None
            else settings.EMERGENCY_MAX_TTL_MINUTES
        )
        self._clock = clock

    def create_token(self, request: EmergencyTokenCreateRequest) -> EmergencyTokenCreateResponse:
        """
        Issue a new cryptographically random token scoped to `request.approved_fields`.
        Never stores the plaintext token and never places patient information in `qr_payload`.
        """
        ttl = request.ttl_minutes or self.default_ttl_minutes
        if ttl < 1 or ttl > self.max_ttl_minutes:
            raise ValueError(
                f"ttl_minutes must be between 1 and {self.max_ttl_minutes}."
            )

        # Deduplicate approved fields while preserving caller order
        approved = list(dict.fromkeys(request.approved_fields))
        if not approved:
            raise ValueError("At least one approved emergency field must be specified.")

        now = _normalise_utc(self._clock())
        expires_at = now + timedelta(minutes=ttl)

        raw_token = secrets.token_urlsafe(32)
        token_hash = hash_emergency_token(raw_token)
        token_id = f"emg_{uuid.uuid4().hex}"

        qr_payload, qr_format = self._build_qr_payload(raw_token)
        self._assert_qr_payload_safe(qr_payload, raw_token, request.patient_id)

        record = EmergencyTokenRecord(
            token_id=token_id,
            patient_id=request.patient_id,
            token_hash=token_hash,
            approved_fields=approved,
            created_at=now,
            expires_at=expires_at,
            purpose=request.purpose,
        )
        self.repository.save(record)

        logger.info(
            "Issued emergency token: token_id=%s patient_id=%s ttl_min=%d fields=%d",
            token_id,
            request.patient_id,
            ttl,
            len(approved),
        )

        return EmergencyTokenCreateResponse(
            token_id=token_id,
            patient_id=request.patient_id,
            access_token=raw_token,
            qr_payload=qr_payload,
            qr_payload_format=qr_format,
            approved_fields=approved,
            status=EmergencyTokenStatus.ACTIVE,
            created_at=now,
            expires_at=expires_at,
        )

    def revoke_token(self, *, token_id: str, patient_id: str) -> EmergencyTokenSummary:
        """Revoke an emergency token owned by `patient_id`."""
        now = _normalise_utc(self._clock())
        updated = self.repository.revoke(
            token_id=token_id,
            patient_id=patient_id,
            revoked_at=now,
        )
        if updated is None:
            raise EmergencyTokenNotFoundError(
                f"Emergency token '{token_id}' was not found for this patient."
            )

        logger.info("Revoked emergency token: token_id=%s patient_id=%s", token_id, patient_id)
        return self._to_summary(updated, now)

    def list_patient_tokens(self, patient_id: str) -> list[EmergencyTokenSummary]:
        """List non-secret token metadata for a patient."""
        now = _normalise_utc(self._clock())
        records = self.repository.list_for_patient(patient_id)
        records.sort(key=lambda r: r.created_at, reverse=True)
        return [self._to_summary(r, now) for r in records]

    def validate_token(
        self,
        raw_token: str,
        *,
        accessor_context: Optional[str] = None,
    ) -> EmergencyTokenRecord:
        """
        Validate a raw token against repository state, expiry, and revocation.
        Logs failed attempts via `EmergencyAccessLogger` without logging the raw token.
        """
        now = _normalise_utc(self._clock())
        token_hash = hash_emergency_token(raw_token.strip())
        record = self.repository.get_by_token_hash(token_hash)

        if record is None:
            self._emit_access_log(
                token_id=None,
                patient_id=None,
                outcome=EmergencyAccessOutcome.NOT_FOUND,
                accessed_at=now,
                accessor_context=accessor_context,
            )
            raise EmergencyTokenNotFoundError("Emergency token is invalid or not found.")

        status = record.status_at(now)
        if status == EmergencyTokenStatus.REVOKED:
            self._emit_access_log(
                token_id=record.token_id,
                patient_id=record.patient_id,
                outcome=EmergencyAccessOutcome.REVOKED,
                accessed_at=now,
                accessor_context=accessor_context,
            )
            raise EmergencyTokenRevokedError("Emergency token has been revoked.")

        if status == EmergencyTokenStatus.EXPIRED:
            self._emit_access_log(
                token_id=record.token_id,
                patient_id=record.patient_id,
                outcome=EmergencyAccessOutcome.EXPIRED,
                accessed_at=now,
                accessor_context=accessor_context,
            )
            raise EmergencyTokenExpiredError("Emergency token has expired.")

        return record

    def resolve_emergency_profile(
        self,
        *,
        raw_token: str,
        profile_loader: Callable[[str], EmergencyProfileInput],
        accessor_context: Optional[str] = None,
    ) -> EmergencyProfileViewResponse:
        """
        Validate `raw_token`, load the patient's profile via Person 02's callback,
        filter strictly to `record.approved_fields`, and emit an access log event.
        """
        record = self.validate_token(raw_token, accessor_context=accessor_context)
        profile = profile_loader(record.patient_id)
        now = _normalise_utc(self._clock())

        filtered_data, excl_allergies, excl_meds = self.filter_approved_fields(
            profile=profile,
            approved_fields=record.approved_fields,
        )

        self._emit_access_log(
            token_id=record.token_id,
            patient_id=record.patient_id,
            outcome=EmergencyAccessOutcome.GRANTED,
            accessed_at=now,
            approved_fields_returned=record.approved_fields,
            accessor_context=accessor_context,
        )

        return EmergencyProfileViewResponse(
            token_id=record.token_id,
            status=EmergencyTokenStatus.ACTIVE,
            expires_at=record.expires_at,
            approved_fields=record.approved_fields,
            data=filtered_data,
            excluded_unverified_allergies_count=excl_allergies,
            excluded_unverified_medications_count=excl_meds,
        )

    def filter_approved_fields(
        self,
        *,
        profile: EmergencyProfileInput,
        approved_fields: list[EmergencyField],
    ) -> tuple[dict[str, Any], int, int]:
        """
        Project ONLY fields explicitly listed in `approved_fields`.
        For allergies and active medications, unverified/pending items are excluded.
        """
        allowed = set(approved_fields)
        output: dict[str, Any] = {}
        excluded_allergies = 0
        excluded_medications = 0

        if EmergencyField.HEALTHPASS_ID in allowed and profile.healthpass_id is not None:
            output[EmergencyField.HEALTHPASS_ID.value] = profile.healthpass_id

        if EmergencyField.FULL_NAME in allowed and profile.full_name is not None:
            output[EmergencyField.FULL_NAME.value] = profile.full_name

        if EmergencyField.DATE_OF_BIRTH in allowed and profile.date_of_birth is not None:
            output[EmergencyField.DATE_OF_BIRTH.value] = profile.date_of_birth

        if EmergencyField.BLOOD_GROUP in allowed and profile.blood_group is not None:
            output[EmergencyField.BLOOD_GROUP.value] = profile.blood_group

        if EmergencyField.ALLERGIES in allowed:
            verified_allergies = []
            for item in profile.allergies:
                if (item.verification_status or "").strip().lower() in VERIFIED_ENTRY_STATUSES:
                    verified_allergies.append(item.model_dump())
                else:
                    excluded_allergies += 1
            output[EmergencyField.ALLERGIES.value] = verified_allergies

        if EmergencyField.MEDICAL_CONDITIONS in allowed:
            output[EmergencyField.MEDICAL_CONDITIONS.value] = list(profile.medical_conditions)

        if EmergencyField.EMERGENCY_CONTACT in allowed and profile.emergency_contact is not None:
            output[EmergencyField.EMERGENCY_CONTACT.value] = profile.emergency_contact.model_dump()

        if EmergencyField.ACTIVE_MEDICATIONS in allowed:
            verified_meds = []
            for med in profile.active_medications:
                if (med.verification_status or "").strip().lower() in VERIFIED_ENTRY_STATUSES:
                    verified_meds.append(med.model_dump())
                else:
                    excluded_medications += 1
            output[EmergencyField.ACTIVE_MEDICATIONS.value] = verified_meds

        return output, excluded_allergies, excluded_medications

    def _build_qr_payload(self, raw_token: str) -> tuple[str, str]:
        if not self.qr_base_url:
            return raw_token, "opaque_token"
        parsed = urlparse(self.qr_base_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("EMERGENCY_QR_BASE_URL must be a valid http(s) URL.")
        return f"{self.qr_base_url.rstrip('/')}/{raw_token}", "token_url"

    def _assert_qr_payload_safe(self, qr_payload: str, raw_token: str, patient_id: str) -> None:
        if patient_id and patient_id in qr_payload:
            raise ValueError("QR payload must never embed patient identifiers.")
        if raw_token not in qr_payload:
            raise ValueError("QR payload must contain the generated opaque token.")

    def _emit_access_log(
        self,
        *,
        token_id: Optional[str],
        patient_id: Optional[str],
        outcome: EmergencyAccessOutcome,
        accessed_at: datetime,
        approved_fields_returned: Optional[list[EmergencyField]] = None,
        accessor_context: Optional[str] = None,
    ) -> None:
        event = EmergencyAccessLogEvent(
            event_id=f"ealg_{uuid.uuid4().hex}",
            token_id=token_id,
            patient_id=patient_id,
            outcome=outcome,
            accessed_at=accessed_at,
            approved_fields_returned=approved_fields_returned or [],
            accessor_context=accessor_context,
        )
        self.access_logger.log_access(event)

    def _to_summary(self, record: EmergencyTokenRecord, now: datetime) -> EmergencyTokenSummary:
        return EmergencyTokenSummary(
            token_id=record.token_id,
            patient_id=record.patient_id,
            approved_fields=record.approved_fields,
            status=record.status_at(now),
            created_at=record.created_at,
            expires_at=record.expires_at,
            revoked_at=record.revoked_at,
            purpose=record.purpose,
        )
