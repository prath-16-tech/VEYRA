"""Tests for chronological timeline filtering/dedup/missing dates and prescription comparison."""

import pytest

from app.schemas.prescriptions import PrescriptionCompareRequest
from app.schemas.records import MedicalRecordInput


def test_timeline_excludes_unverified_deduplicates_handles_missing_dates_and_filters(services):
    records = [
        MedicalRecordInput(
            id="r1",
            document_id="d1",
            record_type="prescription",
            title="Rx Older",
            record_date="2026-11-01T10:00:00Z",
            is_patient_verified=True,
            clinical_data={"medications": [{"medicine_name": "Montair 10"}]},
        ),
        MedicalRecordInput(
            id="r1_dup",
            document_id="d1",
            record_type="prescription",
            title="Rx Duplicate Doc",
            record_date="2026-11-01T12:00:00Z",
            is_patient_verified=True,
        ),
        MedicalRecordInput(
            id="r2",
            document_id="d2",
            record_type="lab_report",
            title="Vitamin Panel",
            record_date="2026-12-06T09:00:00Z",
            is_patient_verified=True,
            clinical_data={"labs": [{"test_name": "HbA1c", "result": "5.3", "units": "%"}]},
        ),
        MedicalRecordInput(
            id="r3_nodate",
            document_id="d3",
            record_type="consultation",
            title="Undated Consultation",
            record_date=None,
            is_patient_verified=True,
        ),
        MedicalRecordInput(
            id="r4_pending",
            document_id="d4",
            record_type="prescription",
            title="Pending OCR Rx",
            record_date="2026-12-15T10:00:00Z",
            is_patient_verified=False,
            verification_status="pending_verification",
        ),
    ]

    tl = services.timeline_service.build_timeline(patient_id="p1", records=records, descending=True)
    assert tl.unverified_records_excluded == 1
    assert tl.duplicates_removed == 1
    assert tl.missing_date_count == 1
    assert [e.sourceRecordId for e in tl.events] == ["r2", "r1", "r3_nodate"]
    assert tl.events[-1].dateMissing is True

    labs_only = services.timeline_service.build_timeline(
        patient_id="p1",
        records=records,
        event_type="LAB_REPORT",
        include_missing_dates=False,
    )
    assert labs_only.total_events == 1
    assert labs_only.events[0].type == "LAB_REPORT"


def test_prescription_comparison(services):
    prev_rx = MedicalRecordInput(
        id="rx_prev",
        record_type="prescription",
        title="Old Rx",
        record_date="2026-11-01T10:00:00Z",
        is_patient_verified=True,
        clinical_data={
            "medications": [
                {"medicine_name": "Dolo 650", "strength": "650 mg", "frequency": "TID"},
                {"medicine_name": "Montair 10", "strength": "10 mg", "frequency": "OD"},
            ]
        },
    )
    curr_rx = MedicalRecordInput(
        id="rx_curr",
        record_type="prescription",
        title="New Rx",
        record_date="2026-12-01T10:00:00Z",
        is_patient_verified=True,
        clinical_data={
            "medications": [
                {"medicine_name": "Crocin", "strength": "500 mg", "frequency": "BID"},
                {"medicine_name": "Uprise-D3 60K", "strength": "60,000 IU", "frequency": "Weekly"},
            ]
        },
    )
    diff = services.prescription_service.compare(
        PrescriptionCompareRequest(previous_prescription=prev_rx, current_prescription=curr_rx)
    )
    assert diff.summary["added"] == 1
    assert diff.summary["removed"] == 1
    assert diff.summary["modified"] == 1

    unverified = curr_rx.model_copy(update={"is_patient_verified": False})
    with pytest.raises(ValueError):
        services.prescription_service.compare(
            PrescriptionCompareRequest(previous_prescription=prev_rx, current_prescription=unverified)
        )
