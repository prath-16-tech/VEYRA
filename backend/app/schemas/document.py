import uuid
from datetime import datetime
from pydantic import BaseModel

from app.models.document import DocumentStatus


class DocumentResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    status: DocumentStatus
    document_type: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
