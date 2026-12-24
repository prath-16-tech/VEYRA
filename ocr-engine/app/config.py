"""Settings for the OCR engine, read from environment variables (prefix ``OCR_``).

Every setting has a safe default, so the service starts with no ``.env`` file.
Nothing here is secret.
"""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_ROOT = Path(__file__).resolve().parent.parent  # .../ocr-engine


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OCR_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    port: int = 8001
    # "paddle" = PaddleOCR (primary). "fake" = returns no text; only for running
    # the API without PaddleOCR installed (text PDFs still work through their text layer).
    engine: Literal["paddle", "fake"] = "paddle"
    environment: Literal["development", "test", "production"] = "development"
    lang: str = "en"
    # Load the OCR model at startup instead of on the first request.
    preload: bool = False

    # PaddleOCR models and runtime. Defaults are tuned for CPU speed (~9 s per
    # page on an 8-core laptop), so one page fits inside the backend's 30 s
    # timeout. For best accuracy use PP-OCRv6_medium_det / PP-OCRv6_medium_rec
    # (~40-90 s per page on CPU) and raise the timeouts to match.
    paddle_det_model: str = "PP-OCRv5_mobile_det"
    paddle_rec_model: str = "PP-OCRv5_mobile_rec"
    # "onnxruntime" works everywhere. "paddle" (Paddle Inference) is faster where
    # oneDNN works, but Paddle 3.3.1 on Windows fails with oneDNN enabled.
    paddle_runtime: Literal["onnxruntime", "paddle"] = "onnxruntime"
    paddle_mkldnn: bool = False
    # Text detection runs on a copy downscaled so its long side is at most this.
    paddle_det_limit: int = 960

    # The backend stores uploads under UPLOAD_DIR (default "uploads", relative to
    # backend/). /ocr/extract-path only reads files inside this directory.
    base_dir: Path = APP_ROOT.parent / "backend" / "uploads"

    max_upload_mb: int = 10
    uncertain_below: float = 0.75
    # Hard limit for one extraction. The backend's OCR client gives up after 30 s,
    # so answer (with a "failed" result if need be) before that.
    timeout_seconds: float = 25.0
    workers: int = 1

    pdf_dpi: int = 200
    pdf_max_pages: int = 10
    # A PDF page with at least this many characters in its text layer is read
    # from the text layer instead of being OCR'd.
    pdf_min_text_chars: int = 20

    resize_min_long_side: int = 1600
    resize_max_long_side: int = 2000
    # Re-run OCR on the other plausible orientation when the first pass reads
    # poorly (stops early when the time budget would run out).
    orientation_retry: bool = True
    orientation_good_confidence: float = 0.80

    # "local" = app/catalogue/medicines.json. "medical_intelligence" = Person 04's
    # POST /api/v1/medicines/match-ocr, falling back to local if it is unreachable.
    medicine_matcher: Literal["local", "medical_intelligence"] = "local"
    medical_intelligence_url: str = "http://localhost:8002"
    medical_intelligence_timeout: float = 3.0

    @model_validator(mode="after")
    def forbid_fake_engine_in_production(self):
        if self.environment == "production" and self.engine != "paddle":
            raise ValueError("Production OCR must use the PaddleOCR engine.")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
