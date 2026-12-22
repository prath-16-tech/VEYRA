"""Shared helpers enforcing that only verified records and entries enter safety/timeline/summary."""

from __future__ import annotations

from typing import Optional

from app.schemas.common import RecordReference
from app.schemas.records import MedicalRecordInput, VerifiedLabInput, VerifiedMedicationInput

EXCLUDED_STATUSES = frozenset(
    {
        "pending",
        "pending_verification",
        "pending_review",
        "uploaded",
        "processing",
        "ocr_processing",
        "ocr_completed",
        "ocr_failed",
        "rejected",
    }
)

VERIFIED_STATUSES = frozenset({"verified", "confirmed", "edited"})


def is_record_verified(record: MedicalRecordInput) -> bool:
    """Return True strictly when a medical record is human-verified."""
    if not record.is_patient_verified:
        return False
    if record.verification_status:
        status_norm = record.verification_status.strip().lower()
        if status_norm in EXCLUDED_STATUSES:
            return False
        if status_norm not in VERIFIED_STATUSES:
            return False
    return True


def _is_entry_verified(status: Optional[str]) -> bool:
    if not status:
        return True
    return status.strip().lower() not in EXCLUDED_STATUSES


def build_record_reference(record: MedicalRecordInput) -> RecordReference:
    """Construct consistent provenance link back to a verified medical record."""
    return RecordReference(
        record_id=record.id,
        document_id=record.document_id,
        document_title=record.document_title or record.title,
        record_type=record.record_type,
        record_date=record.record_date,
        verification_status="verified",
    )


def extract_verified_medications(record: MedicalRecordInput) -> list[VerifiedMedicationInput]:
    """
    Extract verified medication entries from flexible `clinical_data` structures.
    Supports both:
      - `clinical_data["medications"]` (list of dicts)
      - `clinical_data["extracted_medications"]` / `clinical_data["extractedMedications"]`
      - Single-medication flat dict containing `medicine_name` or `medicine`
    """
    if not is_record_verified(record):
        return []
    cd = record.clinical_data or {}
    raw_list = (
        cd.get("medications")
        or cd.get("extracted_medications")
        or cd.get("extractedMedications")
    )
    meds: list[VerifiedMedicationInput] = []
    if isinstance(raw_list, list):
        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            name = entry.get("medicine_name") or entry.get("medicineName") or entry.get("medicine")
            if not name:
                continue
            entry_status = entry.get("verification_status") or entry.get("status")
            if entry_status and entry_status.strip().lower() in EXCLUDED_STATUSES:
                continue
            meds.append(
                VerifiedMedicationInput(
                    medicine_id=entry.get("medicine_id") or entry.get("medicineId"),
                    medicine_name=str(name),
                    strength=entry.get("strength"),
                    dosage_form=entry.get("dosage_form") or entry.get("dosageForm"),
                    dosage=entry.get("dosage"),
                    frequency=entry.get("frequency"),
                    duration=entry.get("duration"),
                    instructions=entry.get("instructions"),
                    status=entry.get("status") or "active",
                    verification_status=entry.get("verification_status") or "verified",
                )
            )
    elif isinstance(cd.get("medicine_name") or cd.get("medicine"), str):
        name = cd.get("medicine_name") or cd.get("medicine")
        meds.append(
            VerifiedMedicationInput(
                medicine_id=cd.get("medicine_id"),
                medicine_name=str(name),
                strength=cd.get("strength"),
                dosage_form=cd.get("dosage_form"),
                dosage=cd.get("dosage"),
                frequency=cd.get("frequency"),
                duration=cd.get("duration"),
                instructions=cd.get("instructions"),
                status=cd.get("status") or "active",
                verification_status="verified",
            )
        )
    return meds


def extract_verified_labs(record: MedicalRecordInput) -> list[VerifiedLabInput]:
    """Extract verified lab entries while preserving original values, units, and ranges."""
    if not is_record_verified(record):
        return []
    cd = record.clinical_data or {}
    raw_list = (
        cd.get("labs")
        or cd.get("lab_results")
        or cd.get("extracted_labs")
        or cd.get("extractedLabs")
    )
    labs: list[VerifiedLabInput] = []
    if isinstance(raw_list, list):
        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            test_name = entry.get("test_name") or entry.get("testName")
            result = entry.get("result") or entry.get("value")
            if not test_name or result is None:
                continue
            entry_status = entry.get("verification_status") or entry.get("status")
            if not _is_entry_verified(entry_status):
                continue
            labs.append(
                VerifiedLabInput(
                    test_name=str(test_name),
                    result=str(result),
                    units=entry.get("units") or entry.get("unit"),
                    reference_range=entry.get("reference_range") or entry.get("referenceRange"),
                    verification_status=entry.get("verification_status") or "verified",
                )
            )
    return labs
