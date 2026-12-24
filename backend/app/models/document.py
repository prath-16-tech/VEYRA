import enum
import uuid
from sqlalchemy import BigInteger, Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class DocumentStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    OCR_PROCESSING = "ocr_processing"
    OCR_COMPLETED = "ocr_completed"
    OCR_FAILED = "ocr_failed"
    VERIFIED = "verified"


class MedicalDocument(Base, TimestampMixin):
    __tablename__ = "medical_documents"
    __table_args__ = (UniqueConstraint("patient_id", "content_sha256", name="uq_document_patient_content"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(
            DocumentStatus,
            name="document_status",
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
        default=DocumentStatus.UPLOADED,
        nullable=False,
        index=True,
    )
    document_type: Mapped[str] = mapped_column(String(64), default="general", nullable=False)

    patient = relationship("PatientProfile", back_populates="documents")
    ocr_extraction = relationship("OCRExtraction", back_populates="document", uselist=False, cascade="all, delete-orphan")
    medical_records = relationship("MedicalRecord", back_populates="document")
