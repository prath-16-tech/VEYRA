import enum
import uuid
from datetime import datetime
from typing import Any, Optional
from sqlalchemy import DateTime, Enum, Float, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class OCRStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    REVIEWED = "reviewed"
    VERIFIED = "verified"
    FAILED = "failed"


class OCRExtraction(Base, TimestampMixin):
    __tablename__ = "ocr_extractions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("medical_documents.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    status: Mapped[OCRStatus] = mapped_column(
        Enum(
            OCRStatus,
            name="ocr_status",
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
        default=OCRStatus.PENDING,
        nullable=False,
        index=True,
    )
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    structured_fields: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    patient_corrected_fields: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ocr_engine_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    document = relationship("MedicalDocument", back_populates="ocr_extraction")
