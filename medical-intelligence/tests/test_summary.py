"""Tests for deterministic English/Hindi source-linked summaries."""

from app.schemas.records import MedicalRecordInput


def test_bilingual_summary_preserves_units_links_sources_and_excludes_unverified(services):
    records = [
        MedicalRecordInput(
            id="rec_lab",
            document_id="doc_lab",
            document_title="Metabolic Panel",
            record_type="lab_report",
            title="Metabolic Panel",
            record_date="2026-12-06T09:00:00Z",
            is_patient_verified=True,
            clinical_data={
                "labs": [
                    {
                        "test_name": "HbA1c",
                        "result": "5.3",
                        "units": "%",
                        "reference_range": "4.0 - 5.6 %",
                    }
                ]
            },
        ),
        MedicalRecordInput(
            id="rec_rx",
            document_id="doc_rx",
            document_title="Pulmonology Rx",
            record_type="prescription",
            title="Pulmonology Rx",
            record_date="2026-11-28T09:00:00Z",
            is_patient_verified=True,
            clinical_data={
                "medications": [
                    {
                        "medicine_name": "Foracort 200",
                        "strength": "200 mcg / 6 mcg",
                        "frequency": "Twice daily",
                        "duration": "30 days",
                        "status": "active",
                    }
                ]
            },
        ),
        MedicalRecordInput(
            id="rec_pending",
            document_id="doc_pending",
            record_type="prescription",
            title="Unverified Draft",
            record_date="2026-12-15T09:00:00Z",
            is_patient_verified=False,
            verification_status="pending_verification",
            clinical_data={"medications": [{"medicine_name": "SecretUnverifiedDrug"}]},
        ),
    ]

    summary = services.summary_service.generate_summary(
        patient_id="p_sum",
        patient_name="Aarav Kulkarni",
        records=records,
    )
    assert summary.verifiedRecordsCount == 2
    assert summary.unverifiedRecordsExcluded == 1
    assert summary.generationMode == "deterministic_template_no_llm"

    # English & Hindi must both preserve exact reported value/unit
    assert summary.english.labExplanations[0].value == "5.3 %"
    assert summary.hindi.labExplanations[0].value == "5.3 %"
    assert "4.0 - 5.6 %" in summary.english.labExplanations[0].referenceRange
    assert "SecretUnverifiedDrug" not in str(summary.english.model_dump())
    assert "SecretUnverifiedDrug" not in str(summary.hindi.model_dump())

    # Citations link every statement back to verified source records
    cited_doc_ids = {c.sourceDocumentId for c in summary.citations}
    assert cited_doc_ids == {"doc_lab", "doc_rx"}
    assert "not a medical diagnosis" in summary.disclaimer.lower()
