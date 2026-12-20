"""Pydantic schemas for duplicate, interaction, allergy, and unified safety checks."""

from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.common import (
    InteractionCheckStatus,
    MEDICAL_DISCLAIMER_EN,
    PROTOTYPE_SCOPE_NOTE,
    RecordReference,
    SeverityLevel,
    SourceReference,
)
from app.schemas.records import MedicalRecordInput, PatientAllergyInput


class DuplicateIngredientFlag(BaseModel):
    """Flag when >= 2 verified medicines share an active ingredient."""

    flag_id: str
    ingredient_id: str
    ingredient_name: str
    severity: SeverityLevel = SeverityLevel.MODERATE
    involved_medicines: list[str]
    record_references: list[RecordReference]
    reason: str
    source: SourceReference
    review_status: str = "Pending Review"


class InteractionFinding(BaseModel):
    """Reference-backed pairwise drug interaction match."""

    interaction_id: str
    ingredient_a_id: str
    ingredient_a_name: str
    ingredient_b_id: str
    ingredient_b_name: str
    involved_medicines: list[str]
    severity: SeverityLevel
    status: InteractionCheckStatus = InteractionCheckStatus.MATCHED_REFERENCE
    mechanism: str
    explanation: str
    evidence_level: str
    record_references: list[RecordReference] = Field(default_factory=list)
    source: SourceReference
    review_status: str = "Pending Review"


class UnknownInteractionPair(BaseModel):
    """Explicitly reports pairs absent from the prototype dataset (UNKNOWN != safe)."""

    ingredient_a_id: str
    ingredient_a_name: str
    ingredient_b_id: str
    ingredient_b_name: str
    involved_medicines: list[str]
    status: InteractionCheckStatus = InteractionCheckStatus.UNKNOWN
    note: str = (
        "No reference entry found in VEYRA's curated prototype interaction dataset. "
        "This does NOT confirm the combination is free of interactions."
    )


class AllergyFlag(BaseModel):
    """Cross-check match between a confirmed patient allergy and verified medicine ingredient."""

    flag_id: str
    allergy_substance: str
    allergy_verification_status: str
    match_type: str  # "direct_ingredient" | "drug_class" | "cross_reactive_class"
    matched_ingredient_id: str
    matched_ingredient_name: str
    involved_medicines: list[str]
    severity: SeverityLevel
    reason: str
    record_references: list[RecordReference] = Field(default_factory=list)
    source: SourceReference
    review_status: str = "Pending Review"


class UncertainAllergyNote(BaseModel):
    """Preserves uncertain, unconfirmed, or unmapped allergy records without silently dropping them."""

    allergy_substance: str
    verification_status: str
    status: str  # "unconfirmed_allergy" | "unmapped_allergy_term"
    note: str


class UnmatchedMedicineNote(BaseModel):
    """Verified medicine that could not be confidently mapped to active ingredients."""

    medicine_name: str
    record_reference: RecordReference
    reason: str


class FrontendSafetyAlert(BaseModel):
    """
    Exact camelCase shape expected by Person 01's MedicineSafetyAlert TypeScript type
    in frontend/src/types/patient.ts.
    """

    id: str
    severity: str  # "HIGH" | "MODERATE" | "INFO"
    category: str  # "Duplicate active ingredients" | "Documented drug interactions" | "Allergy cross-check"
    title: str
    involvedMedicines: list[str]
    reason: str
    evidenceSource: str
    reviewStatus: str
    detectedAt: str


class SafetyCheckRequest(BaseModel):
    """Request payload for running safety checks against patient records."""

    patient_id: str
    records: list[MedicalRecordInput] = Field(default_factory=list)
    allergies: list[PatientAllergyInput] = Field(default_factory=list)


class SafetyCheckResponse(BaseModel):
    """Complete deterministic, provenance-backed safety report."""

    patient_id: str
    checked_at: str
    verified_records_evaluated: int
    unverified_records_excluded: int
    verified_medicines_evaluated: int
    duplicate_ingredients: list[DuplicateIngredientFlag] = Field(default_factory=list)
    interactions: list[InteractionFinding] = Field(default_factory=list)
    unknown_interaction_pairs: list[UnknownInteractionPair] = Field(default_factory=list)
    allergy_flags: list[AllergyFlag] = Field(default_factory=list)
    uncertain_allergies: list[UncertainAllergyNote] = Field(default_factory=list)
    unmatched_medicines: list[UnmatchedMedicineNote] = Field(default_factory=list)
    frontend_alerts: list[FrontendSafetyAlert] = Field(default_factory=list)
    coverage_note: str = PROTOTYPE_SCOPE_NOTE
    disclaimer: str = MEDICAL_DISCLAIMER_EN
