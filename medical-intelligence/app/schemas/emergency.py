"""Pydantic v2 schemas for Person 04 Emergency HealthPass service logic."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.schemas.common import MEDICAL_DISCLAIMER_EN


class EmergencyField(str, Enum):
    """Explicit allow-list of fields a patient may approve for emergency sharing."""

    HEALTHPASS_ID = "healthpass_id"
    FULL_NAME = "full_name"
    DATE_OF_BIRTH = "date_of_birth"
    BLOOD_GROUP = "blood_group"
    ALLERGIES = "allergies"
    MEDICAL_CONDITIONS = "medical_conditions"
    EMERGENCY_CONTACT = "emergency_contact"
    ACTIVE_MEDICATIONS = "active_medications"


DEFAULT_APPROVED_EMERGENCY_FIELDS: tuple[EmergencyField, ...] = (
    EmergencyField.BLOOD_GROUP,
    EmergencyField.ALLERGIES,
    EmergencyField.EMERGENCY_CONTACT,
)


class EmergencyTokenStatus(str, Enum):
    """Lifecycle state of an emergency access token."""

    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


class EmergencyAccessOutcome(str, Enum):
    """Audit outcome recorded whenever an emergency token is resolved."""

    GRANTED = "granted"
    EXPIRED = "expired"
    REVOKED = "revoked"
    NOT_FOUND = "not_found"


class EmergencyContact(BaseModel):
    """Emergency contact details supplied from Person 02's verified patient profile."""

    name: str
    relation: Optional[str] = None
    phone: str


class EmergencyAllergyItem(BaseModel):
    """
    Allergy item passed into Emergency HealthPass filtering.
    Fails closed: omitted verification_status defaults to 'pending' and is excluded
    until explicitly marked 'verified' or 'confirmed'.
    """

    substance: str
    severity: Optional[str] = None
    verification_status: Optional[str] = "pending"


class EmergencyMedicationItem(BaseModel):
    """
    Medication summary item passed into Emergency HealthPass filtering.
    Fails closed: omitted verification_status defaults to 'pending' and is excluded
    until explicitly marked 'verified' or 'confirmed'.
    """

    medicine_name: str
    strength: Optional[str] = None
    frequency: Optional[str] = None
    verification_status: Optional[str] = "pending"


class EmergencyProfileInput(BaseModel):
    """
    Full patient emergency source data supplied by Person 02's backend.
    The service strictly projects only fields listed in `approved_fields`.
    """

    healthpass_id: Optional[str] = None
    full_name: Optional[str] = None
    date_of_birth: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: list[EmergencyAllergyItem] = Field(default_factory=list)
    medical_conditions: list[str] = Field(default_factory=list)
    emergency_contact: Optional[EmergencyContact] = None
    active_medications: list[EmergencyMedicationItem] = Field(default_factory=list)


class EmergencyTokenCreateRequest(BaseModel):
    """Request to issue an expiring, revocable Emergency HealthPass token."""

    patient_id: str = Field(min_length=1, max_length=128)
    approved_fields: list[EmergencyField] = Field(
        default_factory=lambda: list(DEFAULT_APPROVED_EMERGENCY_FIELDS),
        min_length=1,
    )
    ttl_minutes: Optional[int] = Field(default=None, ge=1)
    purpose: Optional[str] = Field(default="emergency_access", max_length=255)


class EmergencyTokenRecord(BaseModel):
    """
    Stored metadata for an issued emergency token.
    Stores ONLY the SHA-256 `token_hash` — never the raw bearer token.
    """

    token_id: str
    patient_id: str
    token_hash: str
    approved_fields: list[EmergencyField]
    created_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    purpose: Optional[str] = None

    def status_at(self, now: datetime) -> EmergencyTokenStatus:
        """Compute token status deterministically at `now`."""
        if self.revoked_at is not None:
            return EmergencyTokenStatus.REVOKED
        if now >= self.expires_at:
            return EmergencyTokenStatus.EXPIRED
        return EmergencyTokenStatus.ACTIVE


class EmergencyTokenCreateResponse(BaseModel):
    """
    Returned ONCE at token-creation time.
    `qr_payload` is text only (NOT a rendered QR image) and strictly contains
    ONLY the opaque random token or `base_url/<token>`, never any patient name,
    DOB, blood group, allergies, contact, or patient ID.
    """

    token_id: str
    patient_id: str
    access_token: str
    qr_payload: str
    qr_payload_format: str  # "opaque_token" | "token_url"
    approved_fields: list[EmergencyField]
    status: EmergencyTokenStatus = EmergencyTokenStatus.ACTIVE
    created_at: datetime
    expires_at: datetime
    notice: str = (
        "Store only the token hash server-side. This service returns QR payload text only "
        "(no QR image is rendered here). The payload contains no patient information "
        "and must be resolved via Person 02's backend over HTTPS."
    )


class EmergencyTokenSummary(BaseModel):
    """Non-secret token metadata suitable for patient management lists."""

    token_id: str
    patient_id: str
    approved_fields: list[EmergencyField]
    status: EmergencyTokenStatus
    created_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    purpose: Optional[str] = None


class EmergencyAccessLogEvent(BaseModel):
    """Structured audit event emitted to Person 02's access-logging backend (no PHI payloads)."""

    event_id: str
    token_id: Optional[str] = None
    patient_id: Optional[str] = None
    outcome: EmergencyAccessOutcome
    accessed_at: datetime
    approved_fields_returned: list[EmergencyField] = Field(default_factory=list)
    accessor_context: Optional[str] = None


class EmergencyProfileViewResponse(BaseModel):
    """Filtered Emergency HealthPass payload containing ONLY patient-approved fields."""

    token_id: str
    status: EmergencyTokenStatus = EmergencyTokenStatus.ACTIVE
    expires_at: datetime
    approved_fields: list[EmergencyField]
    data: dict[str, Any]
    excluded_unverified_allergies_count: int = 0
    excluded_unverified_medications_count: int = 0
    disclaimer: str = MEDICAL_DISCLAIMER_EN
