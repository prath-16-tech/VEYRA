import uuid
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.integrations.ocr_client import OCRClient
from app.models.document import DocumentStatus, MedicalDocument
from app.models.medical_record import MedicalRecord
from app.models.ocr import OCRExtraction, OCRStatus
from app.models.patient import PatientProfile
from app.schemas.ocr import OCRReviewRequest, OCRVerifyRequest
from app.services.audit_service import record_audit_event
from app.services.document_service import get_patient_document


def process_document_ocr(
    db: Session,
    patient: PatientProfile,
    document_id: uuid.UUID,
) -> OCRExtraction:
    doc = get_patient_document(db, patient, document_id)
    if doc.status == DocumentStatus.VERIFIED:
        raise HTTPException(status_code=400, detail="Verified documents cannot be reprocessed.")
    extraction = db.query(OCRExtraction).filter(OCRExtraction.document_id == doc.id).first()
    if not extraction:
        extraction = OCRExtraction(document_id=doc.id, status=OCRStatus.PROCESSING)
        db.add(extraction)
    else:
        extraction.status = OCRStatus.PROCESSING

    doc.status = DocumentStatus.OCR_PROCESSING
    db.commit()
    db.refresh(extraction)

    client = OCRClient()
    try:
        result = client.extract_document(doc.storage_path, doc.mime_type, doc.document_type)
        extraction.raw_text = result.raw_text
        extraction.structured_fields = result.structured_fields
        extraction.confidence_score = result.confidence_score
        extraction.ocr_engine_version = result.engine_version
        extraction.status = OCRStatus.COMPLETED
        extraction.error_message = None
        doc.status = DocumentStatus.OCR_COMPLETED
    except Exception as exc:
        extraction.status = OCRStatus.FAILED
        extraction.error_message = str(exc)
        doc.status = DocumentStatus.OCR_FAILED

    db.commit()
    db.refresh(extraction)

    record_audit_event(
        db,
        action="ocr.process",
        resource_type="ocr_extraction",
        resource_id=str(extraction.id),
        actor_user_id=patient.user_id,
        actor_role="patient",
        status="success" if extraction.status == OCRStatus.COMPLETED else "failure",
        details={"document_id": str(doc.id), "engine": extraction.ocr_engine_version},
    )
    return extraction


def get_ocr_extraction(
    db: Session,
    patient: PatientProfile,
    document_id: uuid.UUID,
) -> OCRExtraction:
    doc = get_patient_document(db, patient, document_id)
    extraction = db.query(OCRExtraction).filter(OCRExtraction.document_id == doc.id).first()
    if not extraction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OCR extraction not found.")
    return extraction


def review_ocr_extraction(
    db: Session,
    patient: PatientProfile,
    document_id: uuid.UUID,
    payload: OCRReviewRequest,
) -> OCRExtraction:
    extraction = get_ocr_extraction(db, patient, document_id)
    if extraction.status not in (OCRStatus.COMPLETED, OCRStatus.REVIEWED):
        raise HTTPException(status_code=400, detail="A completed OCR extraction is required before review.")
    if extraction.status == OCRStatus.VERIFIED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verified extraction cannot be edited.")

    extraction.patient_corrected_fields = payload.corrected_fields
    extraction.status = OCRStatus.REVIEWED
    db.commit()
    db.refresh(extraction)

    record_audit_event(
        db,
        action="ocr.review",
        resource_type="ocr_extraction",
        resource_id=str(extraction.id),
        actor_user_id=patient.user_id,
        actor_role="patient",
        details={"document_id": str(document_id)},
    )
    return extraction


def verify_ocr_and_create_record(
    db: Session,
    patient: PatientProfile,
    document_id: uuid.UUID,
    payload: OCRVerifyRequest,
) -> MedicalRecord:
    doc = get_patient_document(db, patient, document_id)
    extraction = get_ocr_extraction(db, patient, document_id)
    existing = db.query(MedicalRecord).filter(MedicalRecord.document_id == doc.id).first()
    if existing:
        return existing
    if extraction.status != OCRStatus.REVIEWED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient review is required before verification.",
        )

    now = datetime.now(timezone.utc)
    clinical_data = (
        payload.final_clinical_data
        or extraction.patient_corrected_fields
        or extraction.structured_fields
        or {}
    )
    if not isinstance(clinical_data, dict):
        raise HTTPException(status_code=400, detail="Reviewed clinical data must be an object.")
    # A patient may explicitly reject uncertain entries. Rejected and still-pending
    # entries are never copied into the verified record used by clinical analysis.
    for key in ("medications", "labs"):
        items = clinical_data.get(key, [])
        if not isinstance(items, list):
            raise HTTPException(status_code=400, detail=f"{key} must be a list.")
        pending = [item for item in items if isinstance(item, dict) and str(item.get("status", "pending")).lower() == "pending"]
        if pending:
            raise HTTPException(status_code=400, detail="Review or reject every extracted item before confirming.")
        clinical_data[key] = [item for item in items if not isinstance(item, dict) or str(item.get("status", "")).lower() != "rejected"]

    extraction.status = OCRStatus.VERIFIED
    extraction.verified_at = now
    doc.status = DocumentStatus.VERIFIED

    record = MedicalRecord(
        patient_id=patient.id,
        document_id=doc.id,
        record_type=payload.record_type,
        title=payload.title,
        summary=payload.summary,
        clinical_data=clinical_data,
        record_date=payload.record_date or now,
        is_patient_verified=True,
        verified_at=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    record_audit_event(
        db,
        action="ocr.verify_and_create_record",
        resource_type="medical_record",
        resource_id=str(record.id),
        actor_user_id=patient.user_id,
        actor_role="patient",
        details={"document_id": str(doc.id)},
    )
    return record
