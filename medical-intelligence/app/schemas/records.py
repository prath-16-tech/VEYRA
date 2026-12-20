"""Input schemas compatible with Person 02 MedicalRecordResponse & frontend payloads."""

from typing import Any, Optional
from pydantic import BaseModel, Field


class VerifiedMedicationInput(BaseModel):
    """Individual medication entry inside a verified medical record."""

    medicine_id: Optional[str] = None
    medicine_name: str
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None
    instructions: Optional[str] = None
    status: Optional[str] = "active"
    verification_status: Optional[str] = None


class VerifiedLabInput(BaseModel):
    """Individual lab result entry; values and units preserved verbatim."""

    test_name: str
    result: str
    units: Optional[str] = None
    reference_range: Optional[str] = None
    verification_status: Optional[str] = None


class PatientAllergyInput(BaseModel):
    """Patient allergy record from verified profile."""

    allergy_id: Optional[str] = None
    substance: str
    severity: Optional[str] = "UNKNOWN"
    reaction: Optional[str] = None
    verification_status: str = "verified"
    source_record_id: Optional[str] = None
    source_document_title: Optional[str] = None


class MedicalRecordInput(BaseModel):
    """
    Flexible medical record schema accepting Person 02's SQLAlchemy MedicalRecordResponse
    shape directly (`is_patient_verified`, `record_date`, `clinical_data`, etc.).
    """

    id: str
    patient_id: Optional[str] = None
    document_id: Optional[str] = None
    document_title: Optional[str] = None
    record_type: str = "other"
    title: str
    summary: Optional[str] = None
    provider: Optional[str] = None
    hospital_or_clinic: Optional[str] = None
    clinical_data: dict[str, Any] = Field(default_factory=dict)
    record_date: Optional[str] = None
    is_patient_verified: bool = False
    verification_status: Optional[str] = None
    verified_at: Optional[str] = None
