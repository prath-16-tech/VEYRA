import uuid
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field

from app.models.ocr import OCRStatus


class OCRExtractionResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    status: OCRStatus
    raw_text: Optional[str] = None
    structured_fields: Optional[dict[str, Any]] = None
    patient_corrected_fields: Optional[dict[str, Any]] = None
    confidence_score: Optional[float] = None
    ocr_engine_version: Optional[str] = None
    error_message: Optional[str] = None
    verified_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OCRReviewRequest(BaseModel):
    corrected_fields: dict[str, Any] = Field(default_factory=dict)


class OCRVerifyRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    record_type: str = Field(default="lab_report", min_length=2, max_length=64)
    summary: Optional[str] = None
    record_date: Optional[datetime] = None
    final_clinical_data: Optional[dict[str, Any]] = None
