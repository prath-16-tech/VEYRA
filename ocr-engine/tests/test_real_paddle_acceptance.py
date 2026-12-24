"""Genuine PaddleOCR smoke acceptance using freshly rendered synthetic documents.

Run explicitly with the Paddle environment (models are not fixtures):
    pytest -q tests/test_real_paddle_acceptance.py
The documents are generated in memory for every run and never contain real patient data.
"""
from io import BytesIO

import fitz
from PIL import Image, ImageDraw, ImageFont
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.extraction.engine import get_engine
from app.extraction.pipeline import extract_sync
from app.main import app


pytestmark = pytest.mark.slow


def _render(lines: list[str]) -> bytes:
    image = Image.new("RGB", (1600, 2100), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 52)
    for index, line in enumerate(lines):
        draw.text((120, 160 + index * 115), line, fill="black", font=font)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _scanned_pdf(image_bytes: bytes) -> bytes:
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=image_bytes)
    data = document.tobytes()
    document.close()
    return data


def test_real_paddle_reads_synthetic_prescription_lab_and_scanned_pdf(monkeypatch):
    monkeypatch.setenv("OCR_ENGINE", "paddle")
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.engine == "paddle", "Acceptance requires OCR_ENGINE=paddle."
    settings.timeout_seconds = 180
    settings.orientation_retry = False
    engine = get_engine()
    assert engine.name == "paddleocr", "Fake OCR is forbidden in this acceptance test."
    engine.load()

    prescription = _render([
        "CITY HEALTH CLINIC", "PRESCRIPTION", "Date: 24 Dec 2026",
        "Tab Paracetamol 500 mg", "Dose: 1 tablet", "Frequency: Twice daily", "Duration: 5 days",
    ])
    lab_report = _render([
        "CITY DIAGNOSTIC LAB", "LABORATORY REPORT", "Date: 24 Dec 2026",
        "Hemoglobin 14.2 g/dL Reference 13.0-17.0 g/dL", "HbA1c 5.6 % Reference 4.0-5.6 %",
    ])

    rx = extract_sync(prescription, "prescription", engine=engine, settings=settings)
    lab = extract_sync(lab_report, "lab_report", engine=engine, settings=settings)
    scanned = extract_sync(_scanned_pdf(prescription), "prescription", engine=engine, settings=settings)

    assert rx.extraction_status == lab.extraction_status == scanned.extraction_status == "completed"
    assert "Paracetamol" in (rx.extracted_text or "") and "500" in (rx.extracted_text or "")
    assert "Hemoglobin" in (lab.extracted_text or "") and "14.2" in (lab.extracted_text or "")
    assert scanned.structured_data["page_details"][0]["source"] == "ocr", "Scanned PDF must run image OCR."
    assert rx.engine == lab.engine == scanned.engine and "paddleocr" in (rx.engine or "")
    assert all(item["status"] == "pending" for item in rx.structured_data["medications"])
    assert all(item["status"] == "pending" for item in lab.structured_data["labs"])

    with TestClient(app) as client:
        info = client.get("/ocr/engine")
        response = client.post("/extract", files={"file": ("synthetic-lab.png", lab_report, "image/png")},
            data={"document_type": "lab_report", "document_id": "synthetic-acceptance-lab"})
    assert info.status_code == 200
    assert info.json()["engine"] == "paddle" and info.json()["available"] is True
    assert response.status_code == 200
    contract = response.json()
    assert contract["engine_version"].startswith("paddleocr-")
    assert "Hemoglobin" in contract["raw_text"]
    assert contract["structured_fields"]["labs"][0]["status"] == "pending"
