import uuid
import hashlib
from pathlib import Path
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import DocumentStatus, MedicalDocument
from app.models.patient import PatientProfile
from app.services.audit_service import record_audit_event
from app.utils.file_validation import build_safe_storage_path, validate_upload_file


async def upload_document(
    db: Session,
    patient: PatientProfile,
    file: UploadFile,
    document_type: str = "general",
) -> MedicalDocument:
    chunks: list[bytes] = []
    total = 0
    limit = get_settings().max_upload_size_bytes
    while True:
        chunk = await file.read(min(1024 * 1024, limit + 1 - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if total > limit:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds the configured size limit.")
    content = b"".join(chunks)
    original_name, ext = validate_upload_file(file, content)
    digest = hashlib.sha256(content).hexdigest()
    existing = db.query(MedicalDocument).filter(
        MedicalDocument.patient_id == patient.id, MedicalDocument.content_sha256 == digest
    ).first()
    if existing:
        return existing
    stored_filename = f"{uuid.uuid4()}{ext}"
    target_path = build_safe_storage_path(patient.id, stored_filename)
    target_path.write_bytes(content)

    doc = MedicalDocument(
        patient_id=patient.id,
        original_filename=original_name,
        stored_filename=stored_filename,
        storage_path=str(target_path),
        mime_type=(file.content_type or "application/octet-stream").lower(),
        file_size_bytes=len(content),
        content_sha256=digest,
        status=DocumentStatus.UPLOADED,
        document_type=document_type,
    )
    try:
        db.add(doc)
        db.commit()
    except Exception:
        db.rollback()
        target_path.unlink(missing_ok=True)
        raise
    db.refresh(doc)

    record_audit_event(
        db,
        action="document.upload",
        resource_type="medical_document",
        resource_id=str(doc.id),
        actor_user_id=patient.user_id,
        actor_role="patient",
        details={"mime_type": doc.mime_type, "size_bytes": doc.file_size_bytes},
    )
    return doc


def list_patient_documents(db: Session, patient: PatientProfile) -> list[MedicalDocument]:
    return (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(MedicalDocument.created_at.desc())
        .all()
    )


def get_patient_document(
    db: Session,
    patient: PatientProfile,
    document_id: uuid.UUID,
) -> MedicalDocument:
    doc = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.id == document_id, MedicalDocument.patient_id == patient.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return doc


def get_document_file_path(doc: MedicalDocument) -> Path:
    path = Path(doc.storage_path).resolve()
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found on storage.")
    return path
