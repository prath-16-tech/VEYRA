"""Pydantic schemas for medicine catalogue, ingredients, normalisation, and OCR matching."""

from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.common import MatchStatus, SourceReference, VerificationStatus


class IngredientEntry(BaseModel):
    """Canonical active ingredient definition."""

    ingredient_id: str
    canonical_name: str
    international_synonyms: list[str] = Field(default_factory=list)
    atc_code: Optional[str] = None
    pharmacological_class: Optional[str] = None
    drug_classes: list[str] = Field(default_factory=list)
    source_id: str
    source: Optional[SourceReference] = None


class MedicineIngredient(BaseModel):
    """Active ingredient component within a medicine entry."""

    ingredient_id: str
    name: str
    strength_value: Optional[float] = None
    strength_unit: Optional[str] = None


class MedicineCatalogueItem(BaseModel):
    """Structured reference medicine entry."""

    medicine_id: str
    generic_name: str
    brand_names: list[str] = Field(default_factory=list)
    active_ingredients: list[MedicineIngredient] = Field(default_factory=list)
    strength: str
    dosage_form: str
    route: Optional[str] = None
    manufacturer: Optional[str] = None
    is_combination: bool = False
    source_id: str
    source_version: Optional[str] = None
    verification_status: str = "verified_reference"
    source: Optional[SourceReference] = None
    normalised_search_terms: list[str] = Field(default_factory=list)


class CatalogueSearchResponse(BaseModel):
    """Response for medicine catalogue search."""

    query: str
    total_results: int
    results: list[MedicineCatalogueItem]
    prototype_scope: str


class OCRMatchRequest(BaseModel):
    """Reusable input contract shared with Person 03 (OCR Engine)."""

    medicine_name: str = Field(min_length=1, max_length=255)
    strength: Optional[str] = Field(default=None, max_length=100)
    dosage_form: Optional[str] = Field(default=None, max_length=64)
    ocr_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    document_id: Optional[str] = None
    page: Optional[int] = Field(default=None, ge=1)
    bounding_box: Optional[list[float]] = None
    max_candidates: Optional[int] = Field(default=None, ge=1, le=20)


class MatchExplanation(BaseModel):
    """Transparent breakdown explaining why a candidate scored as it did."""

    matched_term: str
    matched_field: str
    name_score: float = Field(ge=0.0, le=100.0)
    strength_bonus_or_penalty: float = 0.0
    dosage_form_bonus_or_penalty: float = 0.0
    strength_matched: Optional[bool] = None
    dosage_form_matched: Optional[bool] = None
    algorithm: str = "rapidfuzz_hybrid"
    notes: list[str] = Field(default_factory=list)


class MedicineMatchCandidate(BaseModel):
    """Single ranked candidate medicine returned for human verification."""

    medicine_id: str
    generic_name: str
    brand_names: list[str] = Field(default_factory=list)
    active_ingredients: list[MedicineIngredient] = Field(default_factory=list)
    strength: str
    dosage_form: str
    is_combination: bool
    similarity_score: float = Field(ge=0.0, le=100.0)
    explanation: MatchExplanation
    source: Optional[SourceReference] = None
    verification_status: VerificationStatus = VerificationStatus.PENDING


class OCRMatchResponse(BaseModel):
    """
    OCR matching result.
    Safety invariant: auto_confirmed is ALWAYS False and verification_status is ALWAYS pending.
    """

    query_medicine_name: str
    normalised_query: str
    strength_input: Optional[str] = None
    dosage_form_input: Optional[str] = None
    ocr_confidence: Optional[float] = None
    document_id: Optional[str] = None
    page: Optional[int] = None
    bounding_box: Optional[list[float]] = None
    match_status: MatchStatus
    is_ambiguous: bool = False
    requires_human_verification: bool = True
    auto_confirmed: bool = False
    verification_status: VerificationStatus = VerificationStatus.PENDING
    candidates: list[MedicineMatchCandidate] = Field(default_factory=list)
    message: str


class NormaliseMedicineRequest(BaseModel):
    """Input to normalise a confirmed medicine to canonical active ingredients."""

    medicine_id: Optional[str] = None
    medicine_name: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    is_verified: bool = True


class NormalisedMedicineResult(BaseModel):
    """Canonical ingredient mapping for a confirmed medicine."""

    input_medicine_name: Optional[str] = None
    matched_medicine_id: Optional[str] = None
    canonical_generic_name: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    is_combination: bool = False
    resolved: bool
    resolution_status: str
    active_ingredients: list[IngredientEntry] = Field(default_factory=list)
    ingredient_strengths: list[MedicineIngredient] = Field(default_factory=list)
    source: Optional[SourceReference] = None
    notes: list[str] = Field(default_factory=list)
