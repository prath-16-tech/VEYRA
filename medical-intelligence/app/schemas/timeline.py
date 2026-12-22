"""Pydantic schemas for the chronological medical timeline."""

from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.records import MedicalRecordInput


class TimelineEventResponse(BaseModel):
    """
    Timeline event aligned with Person 01's TimelineEvent interface,
    enriched with medicine details, missing-date flag, and document provenance.
    """

    id: str
    type: str  # "PRESCRIPTION" | "LAB_REPORT" | "CONSULTATION" | "VERIFIED_RECORD"
    title: str
    subtitle: str
    date: Optional[str] = None
    dateMissing: bool = False
    provider: Optional[str] = None
    verified: bool = True
    sourceRecordId: str
    sourceDocumentId: Optional[str] = None
    sourceDocumentTitle: Optional[str] = None
    medicineDetails: list[dict[str, Optional[str]]] = Field(default_factory=list)
    labDetails: list[dict[str, Optional[str]]] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class TimelineBuildRequest(BaseModel):
    """Request payload for constructing a chronological verified timeline."""

    patient_id: str
    records: list[MedicalRecordInput] = Field(default_factory=list)
    event_type: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    search: Optional[str] = None
    include_missing_dates: bool = True
    descending: bool = True


class TimelineResponse(BaseModel):
    """Chronological timeline response with dedup and exclusion metrics."""

    patient_id: str
    total_events: int
    unverified_records_excluded: int
    duplicates_removed: int
    missing_date_count: int
    events: list[TimelineEventResponse] = Field(default_factory=list)
