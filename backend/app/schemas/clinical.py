import uuid
from datetime import date, datetime
from pydantic import BaseModel, Field


class ConsultationCreate(BaseModel):
    patientId: uuid.UUID
    chiefComplaint: str = Field(min_length=2, max_length=255)
    notes: str = Field(min_length=2)
    followUpDate: date | None = None


class DoctorPrescriptionCreate(BaseModel):
    patientId: uuid.UUID
    medicine: str = Field(min_length=2, max_length=255)
    strength: str = Field(min_length=1, max_length=128)
    dosage: str = Field(min_length=1, max_length=128)
    frequency: str = Field(min_length=1, max_length=128)
    duration: str = Field(min_length=1, max_length=128)
    instructions: str = Field(min_length=2)
