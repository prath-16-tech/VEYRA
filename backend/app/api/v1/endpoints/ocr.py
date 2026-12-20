import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_patient
from app.db.database import get_db
from app.models.patient import PatientProfile
from app.schemas.medical_record import MedicalRecordResponse
from app.schemas.ocr import OCRExtractionResponse, OCRReviewRequest, OCRVerifyRequest
from app.services import ocr_service

router = APIRouter(prefix="/ocr", tags=["OCR"])


@router.post("/{document_id}/process", response_model=OCRExtractionResponse)
def process_ocr(
    document_id: uuid.UUID,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return ocr_service.process_document_ocr(db, patient, document_id)


@router.get("/{document_id}", response_model=OCRExtractionResponse)
def get_ocr_result(
    document_id: uuid.UUID,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return ocr_service.get_ocr_extraction(db, patient, document_id)


@router.put("/{document_id}/review", response_model=OCRExtractionResponse)
def review_ocr_result(
    document_id: uuid.UUID,
    payload: OCRReviewRequest,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return ocr_service.review_ocr_extraction(db, patient, document_id, payload)


@router.post("/{document_id}/verify", response_model=MedicalRecordResponse, status_code=status.HTTP_201_CREATED)
def verify_ocr_result(
    document_id: uuid.UUID,
    payload: OCRVerifyRequest,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return ocr_service.verify_ocr_and_create_record(db, patient, document_id, payload)
