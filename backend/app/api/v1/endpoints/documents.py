import uuid
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import require_patient
from app.db.database import get_db
from app.models.patient import PatientProfile
from app.schemas.document import DocumentResponse
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form(default="general"),
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return await document_service.upload_document(db, patient, file, document_type)


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return document_service.list_patient_documents(db, patient)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: uuid.UUID,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    return document_service.get_patient_document(db, patient, document_id)


@router.get("/{document_id}/download")
def download_document(
    document_id: uuid.UUID,
    patient: PatientProfile = Depends(require_patient),
    db: Session = Depends(get_db),
):
    doc = document_service.get_patient_document(db, patient, document_id)
    file_path = document_service.get_document_file_path(doc)
    return FileResponse(
        path=str(file_path),
        media_type=doc.mime_type,
        filename=doc.original_filename,
    )
