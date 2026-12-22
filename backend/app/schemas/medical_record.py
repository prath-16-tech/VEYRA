import uuid
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


class MedicalRecordResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    document_id: Optional[uuid.UUID] = None
    record_type: str
    title: str
    summary: Optional[str] = None
    clinical_data: dict[str, Any]
    record_date: datetime
    is_patient_verified: bool
    verified_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
