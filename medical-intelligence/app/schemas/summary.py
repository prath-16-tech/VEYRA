"""Pydantic schemas for English/Hindi source-linked summary (Person 01 AIHealthSummary compatible)."""

from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.common import MEDICAL_DISCLAIMER_EN, MEDICAL_DISCLAIMER_HI
from app.schemas.records import MedicalRecordInput


class LabExplanationItem(BaseModel):
    """Preserves verbatim value, unit, and printed reference range with neutral explanation."""

    test: str
    value: str
    referenceRange: Optional[str] = None
    explanation: str
    sourceDocumentId: Optional[str] = None
    sourceRecordId: Optional[str] = None


class LanguageSummaryContent(BaseModel):
    """Structured summary block for one language."""

    overview: str
    keyFindings: list[str] = Field(default_factory=list)
    labExplanations: list[LabExplanationItem] = Field(default_factory=list)
    medicationHistory: list[str] = Field(default_factory=list)
    chronologicalEvents: list[str] = Field(default_factory=list)


class HealthSummaryCitation(BaseModel):
    """Links every factual summary statement to its verified source record."""

    statement: str
    sourceRecordId: str
    sourceDocumentId: str
    sourceDocumentTitle: str
    date: Optional[str] = None


class HealthSummaryRequest(BaseModel):
    """Request to build a deterministic bilingual summary from verified records."""

    patient_id: str
    patient_name: Optional[str] = "Patient"
    records: list[MedicalRecordInput] = Field(default_factory=list)


class HealthSummaryResponse(BaseModel):
    """Matches Person 01's AIHealthSummary TypeScript contract directly."""

    generatedAt: str
    patientName: str
    verifiedRecordsCount: int
    unverifiedRecordsExcluded: int
    english: LanguageSummaryContent
    hindi: LanguageSummaryContent
    citations: list[HealthSummaryCitation] = Field(default_factory=list)
    disclaimer: str = MEDICAL_DISCLAIMER_EN
    disclaimerHindi: str = MEDICAL_DISCLAIMER_HI
    generationMode: str = "deterministic_template_no_llm"
