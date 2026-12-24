"""Output contract for the VEYRA OCR engine.

Top-level fields of ``OCRResult`` mirror the backend's ``OCRIngestRequest``
(``extracted_text``, ``structured_data``, ``confidence_score``,
``bounding_boxes``, ``extraction_status``) so the result can be stored as-is.

``BackendExtractResponse`` adds the keys read by the backend's current
``OCRClient`` (``raw_text``, ``structured_fields``, ``engine_version``); it is
served at ``POST /extract`` (see INTEGRATION.md).

Medication and lab keys are camelCase on purpose: they match the frontend types
``OCRExtractedMedication`` / ``OCRExtractedLab`` and are also read by
medical-intelligence (``medicineName``, ``dosageForm``, ``testName``,
``referenceRange``). Everything this service returns has ``status: "pending"``.
"""
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# --------------------------------------------------------------------------
# Top-level result
# --------------------------------------------------------------------------


class BoundingBox(BaseModel):
    id: int
    page: int = 1
    text: str
    confidence: float = Field(ge=0.0, le=1.0)
    box: list[list[float]]  # [[x1,y1],[x2,y2],[x3,y3],[x4,y4]], pixels of the page image


class OCRResult(BaseModel):
    # --- backend OCRIngestRequest fields (must stay compatible) ---
    extracted_text: Optional[str] = None
    structured_data: Optional[dict[str, Any]] = None
    confidence_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    bounding_boxes: Optional[list[BoundingBox]] = None
    extraction_status: Literal["completed", "failed"] = "completed"
    # --- extras (backend ignores these) ---
    document_id: Optional[str] = None
    engine: Optional[str] = None
    processing_ms: Optional[int] = None


class BackendExtractResponse(OCRResult):
    """``OCRResult`` plus the keys ``backend/app/integrations/ocr_client.py`` reads."""

    raw_text: Optional[str] = None
    structured_fields: Optional[dict[str, Any]] = None
    engine_version: Optional[str] = None

    @classmethod
    def from_result(cls, result: OCRResult) -> "BackendExtractResponse":
        return cls(
            **result.model_dump(),
            raw_text=result.extracted_text,
            structured_fields=result.structured_data,
            engine_version=(result.engine or "veyra-ocr")[:64],  # backend column is String(64)
        )


# --------------------------------------------------------------------------
# Requests
# --------------------------------------------------------------------------


class ExtractPathRequest(BaseModel):
    document_id: Optional[str] = None
    storage_path: str = Field(min_length=1)
    document_type: Optional[str] = "other"


# --------------------------------------------------------------------------
# structured_data building blocks (dumped to plain dicts in OCRResult)
# --------------------------------------------------------------------------


class NamedField(BaseModel):
    name: Optional[str] = None
    confidence: Optional[float] = None
    uncertain: bool = True
    source_box_ids: list[int] = Field(default_factory=list)


class DateField(BaseModel):
    value: Optional[str] = None  # ISO 8601 date, e.g. "2026-12-01"
    raw: Optional[str] = None  # as printed, e.g. "01/12/2026"
    confidence: Optional[float] = None
    uncertain: bool = True
    source_box_ids: list[int] = Field(default_factory=list)


class PatientDetails(BaseModel):
    """Identity details printed on a source document, not the signed-in account."""

    name: Optional[NamedField] = None
    patient_id: Optional[NamedField] = None
    age: Optional[NamedField] = None
    gender: Optional[NamedField] = None


class Candidate(BaseModel):
    name: str
    ingredients: list[str] = Field(default_factory=list)
    score: float
    matched_on: Optional[str] = None
    medicine_id: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    source: str = "seed_catalogue"


class Medication(BaseModel):
    id: str
    medicineName: Optional[str] = None
    strength: Optional[str] = None
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    route: Optional[str] = None
    duration: Optional[str] = None
    quantity: Optional[str] = None
    dosageForm: Optional[str] = None
    instructions: Optional[str] = None
    frequency_per_day: Optional[float] = None
    confidence: float = 0.0
    uncertain: bool = True
    field_confidence: dict[str, float] = Field(default_factory=dict)
    candidates: list[Candidate] = Field(default_factory=list)
    source_box_ids: list[int] = Field(default_factory=list)
    page: Optional[int] = None
    bounding_box: Optional[list[float]] = None  # [x_min, y_min, x_max, y_max]
    source_text: Optional[str] = None
    status: Literal["pending"] = "pending"


class LabResult(BaseModel):
    id: str
    testName: Optional[str] = None
    result: Optional[str] = None
    units: Optional[str] = None
    referenceRange: Optional[str] = None
    flag: Optional[Literal["H", "L"]] = None  # only when printed on the report
    confidence: float = 0.0
    uncertain: bool = True
    field_confidence: dict[str, float] = Field(default_factory=dict)
    source_box_ids: list[int] = Field(default_factory=list)
    page: Optional[int] = None
    bounding_box: Optional[list[float]] = None
    source_text: Optional[str] = None
    status: Literal["pending"] = "pending"


class PageDetail(BaseModel):
    page: int
    source: Literal["text_layer", "ocr"]
    width: int
    height: int
    rotation_applied: int = 0
    preprocessing: list[str] = Field(default_factory=list)


class StructuredData(BaseModel):
    document_type: Literal["prescription", "lab_report", "other"]
    document_type_source: Literal["caller", "detected"]
    pages: int
    prescriber: Optional[NamedField] = None
    clinic: Optional[NamedField] = None
    lab_name: Optional[NamedField] = None
    patient_details: Optional[PatientDetails] = None
    document_date: Optional[DateField] = None
    medications: list[Medication] = Field(default_factory=list)
    labs: list[LabResult] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    page_details: list[PageDetail] = Field(default_factory=list)
    verification_status: Literal["pending"] = "pending"
