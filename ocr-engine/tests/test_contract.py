"""Output contract checks against the code the OCR engine has to fit.

The models and functions below are copied, unchanged except where noted, from:
- ``OCRIngestRequest``: the backend kit's ``backend/app/schemas/ocr.py`` (the
  contract ``ocr-engine/CLAUDE.md`` specifies).
- ``backend_extract_document``: ``origin/backend`` (150b548)
  ``backend/app/integrations/ocr_client.py``, ``OCRClient.extract_document``,
  with ``self.settings`` replaced by arguments and the HTTP client injected.
- ``OCRMatchRequest``, ``extract_verified_medications`` / ``extract_verified_labs``
  (trimmed to the key lookups): ``origin/feature/medical-intelligence`` (af0ba52).
- Frontend key lists: ``frontend/src/types/patient.ts`` on ``feature/frontend``.
If those files change, update the copies here.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Optional

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.extraction.engine import FakeOCREngine
from app.extraction.pipeline import extract
from app.main import app
from tests.conftest import LAB_ROWS, image_bytes, make_lines

# ---------------------------------------------------------------- backend kit: OCRIngestRequest


class OCRIngestRequest(BaseModel):
    """Contract for Person 03 OCR engine output."""

    extracted_text: Optional[str] = None
    structured_data: Optional[dict[str, Any]] = None
    confidence_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    bounding_boxes: Optional[list[Any] | dict[str, Any]] = None
    extraction_status: Literal["completed", "failed"] = "completed"


CONTRACT_KEYS = {"extracted_text", "structured_data", "confidence_score", "bounding_boxes", "extraction_status"}
ALLOWED_EXTRAS = {"document_id", "engine", "processing_ms"}


def test_completed_result_matches_ingest_contract(doc_image, fake_engine):
    payload = extract(image_bytes(doc_image), "prescription").model_dump(mode="json")
    assert CONTRACT_KEYS <= set(payload) <= CONTRACT_KEYS | ALLOWED_EXTRAS
    ingest = OCRIngestRequest.model_validate(payload)
    assert ingest.extraction_status == "completed"
    for box in payload["bounding_boxes"]:
        assert set(box) == {"id", "page", "text", "confidence", "box"}
        assert len(box["box"]) == 4 and all(len(p) == 2 for p in box["box"])


def test_failed_result_matches_ingest_contract(fake_engine):
    payload = extract(b"not a document", "prescription").model_dump(mode="json")
    ingest = OCRIngestRequest.model_validate(payload)
    assert ingest.extraction_status == "failed"
    assert set(payload["structured_data"]) == {"error", "flags"}
    assert payload["extracted_text"] is None and payload["confidence_score"] is None and payload["bounding_boxes"] is None


def test_structured_data_shape_from_brief(doc_image, fake_engine):
    sd = extract(image_bytes(doc_image), "prescription").structured_data
    for key in ("document_type", "pages", "prescriber", "document_date", "medications", "labs", "flags"):
        assert key in sd
    assert set(sd["prescriber"]) >= {"name", "confidence", "uncertain"}
    assert set(sd["document_date"]) >= {"value", "confidence", "uncertain"}
    med = sd["medications"][0]
    for key in (
        "id", "medicineName", "strength", "dosage", "frequency", "route", "duration", "quantity",
        "confidence", "uncertain", "field_confidence", "candidates", "source_box_ids", "status",
    ):  # fmt: skip
        assert key in med, key
    assert set(med["candidates"][0]) >= {"name", "ingredients", "score"}


# ---------------------------------------------------------------- origin/backend: OCRClient


@dataclass
class BackendOCRResult:
    raw_text: str
    structured_fields: dict[str, Any]
    confidence_score: Optional[float]
    engine_version: str


def backend_extract_document(client: httpx.Client, ocr_service_url: str, file_path: str, content: bytes, mime_type: str, document_type: str) -> BackendOCRResult:
    files = {"file": (file_path, content, mime_type)}
    data = {"document_type": document_type}
    response = client.post(f"{ocr_service_url.rstrip('/')}/extract", files=files, data=data)
    response.raise_for_status()
    payload = response.json()
    return BackendOCRResult(
        raw_text=payload.get("raw_text", ""),
        structured_fields=payload.get("structured_fields", {}),
        confidence_score=payload.get("confidence_score"),
        engine_version=payload.get("engine_version", "person03-ocr"),
    )


def test_backend_client_reads_our_extract_response(doc_image, fake_engine):
    client = TestClient(app)
    # The backend sends the stored file's full path as the filename and its default type "general".
    result = backend_extract_document(
        client, "http://testserver", "D:/backend/uploads/p1/abc.png", image_bytes(doc_image), "image/png", "general"
    )
    assert "Tab Paracetamol" in result.raw_text
    assert result.structured_fields["medications"][0]["medicineName"] == "Paracetamol"
    assert 0 < result.confidence_score <= 1
    assert result.engine_version == "fake-fake-1"
    assert len(result.engine_version) <= 64  # ocr_extractions.ocr_engine_version is String(64)


def test_backend_client_sees_failure_as_http_error(fake_engine):
    client = TestClient(app)  # an httpx-compatible client; its error class lives in its own module
    with pytest.raises(Exception) as err:
        backend_extract_document(client, "http://testserver", "x.pdf", b"%PDF-broken", "application/pdf", "general")
    assert type(err.value).__name__ == "HTTPStatusError"  # what the backend's `except Exception` catches
    assert err.value.response.status_code == 422
    body = err.value.response.json()
    assert body["extraction_status"] == "failed" and body["structured_fields"]["error"]


# ---------------------------------------------------------------- medical-intelligence


class OCRMatchRequest(BaseModel):
    """Reusable input contract shared with Person 03 (OCR Engine)."""

    medicine_name: str = Field(min_length=1, max_length=255)
    strength: Optional[str] = Field(default=None, max_length=100)
    dosage_form: Optional[str] = Field(default=None, max_length=64)
    ocr_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    document_id: Optional[str] = None
    page: Optional[int] = Field(default=None, ge=1)
    bounding_box: Optional[list[float]] = None
    max_candidates: Optional[int] = Field(default=None, ge=1, le=20)


EXCLUDED_STATUSES = frozenset(
    {"pending", "pending_verification", "pending_review", "uploaded", "processing", "ocr_processing",
     "ocr_completed", "ocr_failed", "rejected"}
)  # fmt: skip


def mi_extract_verified_medications(cd: dict) -> list[dict]:
    raw_list = cd.get("medications") or cd.get("extracted_medications") or cd.get("extractedMedications")
    meds = []
    for entry in raw_list or []:
        name = entry.get("medicine_name") or entry.get("medicineName") or entry.get("medicine")
        if not name:
            continue
        entry_status = entry.get("verification_status") or entry.get("status")
        if entry_status and entry_status.strip().lower() in EXCLUDED_STATUSES:
            continue
        meds.append(
            {
                "medicine_name": str(name),
                "strength": entry.get("strength"),
                "dosage_form": entry.get("dosage_form") or entry.get("dosageForm"),
                "dosage": entry.get("dosage"),
                "frequency": entry.get("frequency"),
                "duration": entry.get("duration"),
                "instructions": entry.get("instructions"),
            }
        )
    return meds


def mi_extract_verified_labs(cd: dict) -> list[dict]:
    raw_list = cd.get("labs") or cd.get("lab_results") or cd.get("extracted_labs") or cd.get("extractedLabs")
    labs = []
    for entry in raw_list or []:
        test_name = entry.get("test_name") or entry.get("testName")
        result = entry.get("result") or entry.get("value")
        if not test_name or result is None:
            continue
        entry_status = entry.get("verification_status") or entry.get("status")
        if entry_status and entry_status.strip().lower() in EXCLUDED_STATUSES:
            continue
        labs.append(
            {
                "test_name": str(test_name),
                "result": str(result),
                "units": entry.get("units") or entry.get("unit"),
                "reference_range": entry.get("reference_range") or entry.get("referenceRange"),
            }
        )
    return labs


def test_medications_feed_medical_intelligence_match_ocr(doc_image, fake_engine):
    sd = extract(image_bytes(doc_image), "prescription", "doc-9").structured_data
    for med in sd["medications"]:
        req = OCRMatchRequest(
            medicine_name=med["medicineName"],
            strength=med["strength"],
            dosage_form=med["dosageForm"],
            ocr_confidence=med["field_confidence"]["medicineName"],
            document_id="doc-9",
            page=med["page"],
            bounding_box=med["bounding_box"],
        )
        assert req.page == 1 and len(req.bounding_box) == 4


def test_unverified_output_is_ignored_by_medical_intelligence(doc_image, fake_engine):
    """Fail-safe: straight OCR output (status "pending") never enters safety checks."""
    sd = extract(image_bytes(doc_image), "prescription").structured_data
    assert mi_extract_verified_medications(sd) == []


def test_patient_confirmed_output_is_read_by_medical_intelligence(doc_image, fake_engine):
    sd = extract(image_bytes(doc_image), "prescription").structured_data
    for med in sd["medications"]:
        med["status"] = "confirmed"  # what the frontend sets after the patient checks it
    meds = mi_extract_verified_medications(sd)
    assert meds[0] == {
        "medicine_name": "Paracetamol",
        "strength": "500 mg",
        "dosage_form": "tablet",
        "dosage": "1 tablet",
        "frequency": "1-0-1",
        "duration": "5 days",
        "instructions": "after food",
    }


def test_confirmed_labs_are_read_by_medical_intelligence(doc_image):
    sd = extract(image_bytes(doc_image), "lab_report", engine=FakeOCREngine(lines=make_lines(LAB_ROWS))).structured_data
    assert mi_extract_verified_labs(sd) == []
    for lab in sd["labs"]:
        lab["status"] = "confirmed"
    labs = mi_extract_verified_labs(sd)
    assert labs[0] == {"test_name": "HbA1c", "result": "5.6", "units": "%", "reference_range": "4.0-5.6"}


# ---------------------------------------------------------------- frontend types

FRONTEND_MED_KEYS = {"id", "medicineName", "strength", "dosage", "frequency", "duration", "confidence", "uncertain", "status"}
FRONTEND_LAB_KEYS = {"id", "testName", "result", "units", "referenceRange", "confidence", "uncertain", "status"}
FRONTEND_STATUSES = {"pending", "confirmed", "edited", "rejected"}


def test_items_have_frontend_keys(doc_image):
    rx = extract(image_bytes(doc_image), "prescription", engine=FakeOCREngine(lines=make_lines(["Rx", "Tab Paracetamol 500 mg 1-0-1 x 5 days"])))
    lab = extract(image_bytes(doc_image), "lab_report", engine=FakeOCREngine(lines=make_lines(LAB_ROWS)))
    med = rx.structured_data["medications"][0]
    assert FRONTEND_MED_KEYS <= set(med) and med["status"] in FRONTEND_STATUSES
    assert isinstance(med["confidence"], float) and isinstance(med["uncertain"], bool)
    item = lab.structured_data["labs"][0]
    assert FRONTEND_LAB_KEYS <= set(item) and item["status"] in FRONTEND_STATUSES
