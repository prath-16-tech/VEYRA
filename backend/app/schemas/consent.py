import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.models.consent import ConsentStatus


class ConsentCreateRequest(BaseModel):
    doctor_id: uuid.UUID
    scope: str = Field(default="medical_records:read", min_length=3, max_length=128)
    purpose: Optional[str] = Field(default=None, max_length=500)
    starts_at: Optional[datetime] = None
    expires_at: datetime


class ConsentResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    scope: str
    purpose: Optional[str] = None
    status: ConsentStatus
    starts_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
