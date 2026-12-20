"""End-to-end pipeline with a fake engine: PDFs, images, and every failure path."""
import io
import time

import pymupdf
import pytest

from app.config import get_settings
from app.extraction.engine import FakeOCREngine, OCREngineError, TextLine, rect_box
from app.extraction.pipeline import extract, sniff_type
from tests.conftest import LAB_ROWS, PRESCRIPTION_ROWS, image_bytes, make_lines


def text_pdf(rows: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for text in rows:
        page.insert_text((50, y), text, fontsize=11, fontname="helv")
        y += 20
    data = doc.tobytes()
    doc.close()
    return data


def scanned_pdf(img_bytes: bytes, pages: int = 1) -> bytes:
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=img_bytes)
    data = doc.tobytes()
    doc.close()
    return data


# ---------------------------------------------------------------- happy paths


def test_image_prescription(doc_image, fake_engine):
    result = extract(image_bytes(doc_image), "prescription", "doc-1")
    assert result.extraction_status == "completed"
    assert result.document_id == "doc-1"
    assert result.engine == "fake-fake-1"
    assert result.processing_ms is not None
    sd = result.structured_data
    assert sd["document_type"] == "prescription" and sd["document_type_source"] == "caller"
    assert [m["medicineName"] for m in sd["medications"]] == ["Paracetamol", "Amoxicillin", "Pantoprazole"]
    assert sd["verification_status"] == "pending"
    assert all(m["status"] == "pending" for m in sd["medications"])
    assert 0 < result.confidence_score <= 1
    ids = [b.id for b in result.bounding_boxes]
    assert ids == list(range(1, len(ids) + 1))
    assert "Tab Paracetamol" in result.extracted_text


def test_confidence_score_is_mean_of_parsed_fields(doc_image):
    lines = make_lines([["Tab Paracetamol 500 mg", ("1-0-1", 0.5), "x 5 days"]], conf=0.9)
    extra = make_lines(["Totally unrelated footer text"], conf=0.1)  # not a parsed field
    for ln in extra:
        ln.box = rect_box(40, 900, 400, 930)
    result = extract(image_bytes(doc_image), "prescription", engine=FakeOCREngine(lines=lines + extra))
    meds = result.structured_data["medications"]
    field_confs = list(meds[0]["field_confidence"].values())
    assert result.confidence_score == pytest.approx(sum(field_confs) / len(field_confs), abs=1e-3)


def test_document_type_detected_when_caller_says_general(doc_image, fake_engine):
    sd = extract(image_bytes(doc_image), "general").structured_data
    assert sd["document_type"] == "prescription" and sd["document_type_source"] == "detected"


def test_lab_report_image(doc_image):
    engine = FakeOCREngine(lines=make_lines(LAB_ROWS))
    sd = extract(image_bytes(doc_image), "Lab report", engine=engine).structured_data
    assert sd["document_type"] == "lab_report"
    assert [lab["testName"] for lab in sd["labs"]] == ["HbA1c", "TSH", "Haemoglobin"]
    assert sd["lab_name"]["name"] == "CityCare Diagnostics Laboratory"


def test_text_pdf_uses_text_layer_not_ocr():
    engine = FakeOCREngine(lines=make_lines(["should not be used"]))
    rows = ["CityCare Diagnostics Laboratory", "Report Date: 05/12/2026", "HbA1c 5.6 % 4.0-5.6", "TSH 6.8 uIU/mL 0.4-4.0 H"]
    result = extract(text_pdf(rows), "lab_report", engine=engine)
    assert engine.calls == 0
    assert result.engine == "pdf-text-layer"
    sd = result.structured_data
    assert sd["page_details"][0]["source"] == "text_layer"
    assert all(b.confidence == 1.0 for b in result.bounding_boxes)
    labs = sd["labs"]
    assert [(lab["testName"], lab["result"], lab["units"]) for lab in labs] == [("HbA1c", "5.6", "%"), ("TSH", "6.8", "uIU/mL")]
    assert labs[1]["flag"] == "H"
    # Boxes are in pixels at the render DPI (200), not PDF points: x=50 pt -> ~139 px.
    assert result.bounding_boxes[0].box[0][0] == pytest.approx(50 * 200 / 72, abs=3)


def test_scanned_pdf_goes_through_ocr(doc_image, fake_engine):
    result = extract(scanned_pdf(image_bytes(doc_image, "JPEG")), "prescription")
    assert fake_engine.calls >= 1
    assert result.extraction_status == "completed"
    assert result.structured_data["page_details"][0]["source"] == "ocr"
    assert len(result.structured_data["medications"]) == 3


def test_multipage_scanned_pdf_numbers_pages(doc_image):
    engine = FakeOCREngine(lines=lambda img: make_lines(PRESCRIPTION_ROWS))
    result = extract(scanned_pdf(image_bytes(doc_image, "JPEG"), pages=2), "prescription", engine=engine)
    pages = {b.page for b in result.bounding_boxes}
    assert pages == {1, 2}
    assert result.structured_data["pages"] == 2
    assert len({b.id for b in result.bounding_boxes}) == len(result.bounding_boxes)


def test_pdf_page_limit(doc_image, fake_engine, monkeypatch):
    monkeypatch.setenv("OCR_PDF_MAX_PAGES", "1")
    get_settings.cache_clear()
    result = extract(scanned_pdf(image_bytes(doc_image, "JPEG"), pages=3), "prescription")
    assert result.structured_data["pages"] == 1
    assert "only the first 1 of 3 pages were read" in result.structured_data["flags"]


def test_boxes_are_in_original_image_coordinates(doc_image):
    rotated = doc_image.rotate(90, expand=True, fillcolor="white")  # 1600 x 1200
    seen = {}

    def lines_for(image):
        h, w = image.shape[:2]
        seen["shape"] = (h, w)
        return [TextLine("Rx", 0.99, rect_box(0, 0, 100, 40)), TextLine("Tab Paracetamol 500 mg 1-0-1 x 5 days", 0.99, rect_box(0, 100, 600, 140))]

    result = extract(image_bytes(rotated), "prescription", engine=FakeOCREngine(lines=lines_for))
    assert seen["shape"][0] > seen["shape"][1]  # the engine saw an upright page
    for b in result.bounding_boxes:
        for x, y in b.box:
            assert 0 <= x <= rotated.width and 0 <= y <= rotated.height
    assert result.structured_data["page_details"][0]["rotation_applied"] in (90, 270)


def test_sideways_photo_is_parsed_in_the_upright_frame(doc_image):
    """Regression: rows must be grouped on the upright page, not on the sideways input,
    where every text line is vertical."""
    rotated = doc_image.rotate(90, expand=True, fillcolor="white")
    engine = FakeOCREngine(lines=lambda image: make_lines(PRESCRIPTION_ROWS))
    result = extract(image_bytes(rotated), "prescription", engine=engine)
    meds = result.structured_data["medications"]
    assert [m["medicineName"] for m in meds] == ["Paracetamol", "Amoxicillin", "Pantoprazole"]
    # ...while every reported box is in the sideways input's own pixels.
    for m in meds:
        x0, y0, x1, y1 = m["bounding_box"]
        assert 0 <= x0 <= x1 <= rotated.width and 0 <= y0 <= y1 <= rotated.height
        assert (y1 - y0) > (x1 - x0)  # a text row is tall and thin in the sideways frame


def test_blurred_image_is_flagged(doc_image, fake_engine):
    from PIL import ImageFilter

    result = extract(image_bytes(doc_image.filter(ImageFilter.GaussianBlur(3))), "prescription")
    assert result.extraction_status == "completed"
    assert any("looks blurred" in f for f in result.structured_data["flags"])


def test_other_document_is_not_parsed(doc_image):
    engine = FakeOCREngine(lines=make_lines(["Hello world", "Nothing medical here"]))
    result = extract(image_bytes(doc_image), "other", engine=engine)
    sd = result.structured_data
    assert result.extraction_status == "completed"
    assert sd["document_type"] == "other" and sd["medications"] == [] and sd["labs"] == []
    assert result.confidence_score == 0.0


# ---------------------------------------------------------------- failures


def assert_failed(result, reason_fragment):
    assert result.extraction_status == "failed"
    assert reason_fragment in result.structured_data["error"]
    assert isinstance(result.structured_data["flags"], list)
    assert result.extracted_text is None and result.bounding_boxes is None and result.confidence_score is None


def test_corrupt_image(fake_engine):
    assert_failed(extract(b"\x89PNG\r\n\x1a\n" + b"\x00" * 300, "prescription"), "not a readable image")


def test_corrupt_pdf(fake_engine):
    assert_failed(extract(b"%PDF-1.7\n" + b"garbage" * 100, "prescription"), "PDF")


@pytest.mark.parametrize(
    "data",
    [b"hello, this is a text file", b"GIF89a" + b"\x00" * 100, b"PK\x03\x04" + b"\x00" * 100, b"\x00\x01\x02"],
)
def test_unsupported_types(data, fake_engine):
    assert_failed(extract(data, "prescription"), "unsupported file type")


def test_empty_file(fake_engine):
    assert_failed(extract(b"", "prescription"), "empty")


def test_too_large(fake_engine, monkeypatch):
    monkeypatch.setenv("OCR_MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    assert_failed(extract(b"%PDF-" + b"0" * (1024 * 1024 + 1), "prescription"), "larger than 1 MB")


def test_encrypted_pdf(fake_engine):
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 60), "secret", fontname="helv")
    buf = io.BytesIO()
    doc.save(buf, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
    doc.close()
    assert_failed(extract(buf.getvalue(), "prescription"), "password-protected")


def test_no_text_found(doc_image):
    assert_failed(extract(image_bytes(doc_image), "prescription", engine=FakeOCREngine()), "no text found")


def test_engine_not_installed_is_a_clean_failure(doc_image):
    class Missing(FakeOCREngine):
        def run(self, image):
            raise OCREngineError("PaddleOCR is not installed.")

    assert_failed(extract(image_bytes(doc_image), "prescription", engine=Missing()), "PaddleOCR is not installed")


def test_text_pdf_still_works_without_engine():
    class Missing(FakeOCREngine):
        def run(self, image):
            raise OCREngineError("PaddleOCR is not installed.")

    result = extract(text_pdf(["Rx", "Tab Paracetamol 500 mg 1-0-1 x 5 days"]), "prescription", engine=Missing())
    assert result.extraction_status == "completed"


def test_unexpected_engine_crash_is_a_clean_failure(doc_image):
    class Broken(FakeOCREngine):
        def run(self, image):
            raise ZeroDivisionError("boom")

    result = extract(image_bytes(doc_image), "prescription", engine=Broken())
    assert_failed(result, "internal OCR error")
    assert result.structured_data["flags"] == ["ZeroDivisionError"]


def test_timeout_returns_failed_instead_of_hanging(doc_image, monkeypatch):
    monkeypatch.setenv("OCR_TIMEOUT_SECONDS", "0.5")
    get_settings.cache_clear()

    class Slow(FakeOCREngine):
        def run(self, image):
            time.sleep(2)
            return []

    started = time.perf_counter()
    result = extract(image_bytes(doc_image), "prescription", engine=Slow())
    assert time.perf_counter() - started < 1.5
    assert_failed(result, "timed out")


def test_sniff_type():
    assert sniff_type(b"%PDF-1.4 ...") == "pdf"
    assert sniff_type(b"\x89PNG\r\n\x1a\n...") == "image"
    assert sniff_type(b"\xff\xd8\xff\xe0...") == "image"
    assert sniff_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image"
    assert sniff_type(b"GIF89a") is None
