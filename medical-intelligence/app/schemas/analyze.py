"""Pydantic schemas for prescription history & comparison and Person 02 POST /analyze."""

from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.common import MEDICAL_DISCLAIMER_EN
from app.schemas.records import MedicalRecordInput, PatientAllergyInput
from app.schemas.safety import SafetyCheckResponse
from app.schemas.summary import HealthSummaryResponse
from app.schemas.timeline import TimelineResponse


class PrescriptionMedicineChange(BaseModel):
    """Represents an added, removed, or changed medicine between two verified prescriptions."""

    change_type: str  # "added" | "removed" | "modified" | "unchanged"
    medicine_name: str
    ingredient_ids: list[str] = Field(default_factory=list)
    previous_strength: Optional[str] = None
    current_strength: Optional[str] = None
    previous_frequency: Optional[str] = None
    current_frequency: Optional[str] = None
    previous_duration: Optional[str] = None
    current_duration: Optional[str] = None
    previous_record_id: Optional[str] = None
    current_record_id: Optional[str] = None


class PrescriptionCompareRequest(BaseModel):
    """Compare two verified prescription records."""

    previous_prescription: MedicalRecordInput
    current_prescription: MedicalRecordInput


class PrescriptionCompareResponse(BaseModel):
    """Structured diff between two verified prescriptions."""

    previous_record_id: str
    current_record_id: str
    previous_date: Optional[str] = None
    current_date: Optional[str] = None
    changes: list[PrescriptionMedicineChange] = Field(default_factory=list)
    summary: dict[str, int]


class AnalyzeRequest(BaseModel):
    """Exact contract called by Person 02's MedicalIntelligenceClient (POST /analyze)."""

    patient_id: str
    patient_name: Optional[str] = "Patient"
    records: list[MedicalRecordInput] = Field(default_factory=list)
    allergies: list[PatientAllergyInput] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    """Unified Person 04 analysis payload returned to Person 02's backend."""

    status: str = "completed"
    patient_id: str
    records_received: int
    verified_records_evaluated: int
    unverified_records_excluded: int
    safety: SafetyCheckResponse
    timeline: TimelineResponse
    summary: HealthSummaryResponse
    disclaimer: str = MEDICAL_DISCLAIMER_EN
