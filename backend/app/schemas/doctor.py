import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class DoctorProfileResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    specialization: str
    registration_number: str
    hospital_affiliation: Optional[str] = None
    phone: Optional[str] = None
    is_verified: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DoctorProfileUpdate(BaseModel):
    specialization: Optional[str] = Field(default=None, min_length=2, max_length=128)
    hospital_affiliation: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)
