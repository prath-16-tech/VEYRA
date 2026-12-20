"""Optional end-to-end test with real PaddleOCR. Skipped by default.

    pytest --runslow

Needs `pip install -r requirements.txt`. The first run downloads the PP-OCR
models (into ~/.paddlex) and can take a few minutes.
"""
import pytest

from tests.conftest import SAMPLES


@pytest.mark.slow
def test_real_paddleocr_reads_clear_prescription(monkeypatch):
    pytest.importorskip("paddleocr")
    from app.config import get_settings
    from app.extraction.engine import PaddleOCREngine
    from app.extraction.pipeline import extract_sync

    monkeypatch.setenv("OCR_TIMEOUT_SECONDS", "300")
    get_settings.cache_clear()
    s = get_settings()
    engine = PaddleOCREngine(s.lang, s.paddle_det_model, s.paddle_rec_model, s.paddle_runtime, s.paddle_mkldnn, s.paddle_det_limit)

    result = extract_sync((SAMPLES / "rx_clear.png").read_bytes(), "prescription", engine=engine)
    assert result.extraction_status == "completed"
    names = [m["medicineName"] for m in result.structured_data["medications"]]
    assert "Paracetamol" in names and "Amoxicillin" in names
    assert result.structured_data["prescriber"]["name"] == "Dr. Ananya Rao"
