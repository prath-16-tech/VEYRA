"""Shared fixtures. Tests never import PaddleOCR or touch the network."""
from __future__ import annotations

import io
import os
from collections.abc import Iterator
from pathlib import Path

# Must be set before app modules read settings.
os.environ["OCR_ENGINE"] = "fake"
os.environ["OCR_MEDICINE_MATCHER"] = "local"

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.config import get_settings
from app.extraction.engine import FakeOCREngine, TextLine, rect_box, set_engine

SAMPLES = Path(__file__).resolve().parent.parent / "sample_documents"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--runslow", action="store_true", default=False, help="run tests that need real PaddleOCR")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "slow: needs real PaddleOCR models (skipped unless --runslow)")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--runslow"):
        return
    skip = pytest.mark.skip(reason="slow: run with --runslow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)


def make_lines(rows: list, conf: float = 0.95, page: int = 1) -> list[TextLine]:
    """Build OCR lines laid out like a page. A row is a string or a list of segments;
    a segment is a string or (text, confidence)."""
    out: list[TextLine] = []
    y = 50.0
    for row in rows:
        x = 40.0
        for seg in row if isinstance(row, list) else [row]:
            text, c = seg if isinstance(seg, tuple) else (seg, conf)
            out.append(TextLine(text=text, confidence=c, box=rect_box(x, y, x + len(text) * 14, y + 30), page=page))
            x += len(text) * 14 + 60
        y += 50
    for i, ln in enumerate(out, start=1):
        ln.id = i
    return out


PRESCRIPTION_ROWS = [
    "Sunrise Family Clinic",
    ["Dr. Ananya Rao, MBBS, MD", "Date: 01/12/2026"],
    "Rx",
    ["1. Tab Paracetamol 500 mg", "1-0-1", "x 5 days", "(after food)"],
    ["2. Cap Amoxicillin 500 mg", "1 cap TDS", "x 7 days"],
    ["3. Tab Pantoprazole 40 mg", "OD AC", "x 14 days"],
    "Advice: Drink plenty of fluids.",
]

LAB_ROWS = [
    "CityCare Diagnostics Laboratory",
    ["Report Date: 05/12/2026", "Collected: 04/12/2026"],
    ["Test Name", "Result", "Unit", "Reference Range"],
    ["HbA1c", "5.6", "%", "4.0-5.6"],
    ["TSH", "6.8", "uIU/mL", "0.4 - 4.0", "H"],
    ["Haemoglobin", "12.1", "g/dL", "13.0-17.0", "L"],
]


@pytest.fixture
def prescription_lines() -> list[TextLine]:
    return make_lines(PRESCRIPTION_ROWS)


@pytest.fixture
def lab_lines() -> list[TextLine]:
    return make_lines(LAB_ROWS)


@pytest.fixture
def fake_engine(prescription_lines: list[TextLine]) -> Iterator[FakeOCREngine]:
    """Process-wide fake engine returning a fixed prescription for every image."""
    engine = FakeOCREngine(lines=prescription_lines)
    set_engine(engine)
    yield engine
    set_engine(None)


@pytest.fixture(autouse=True)
def _fresh_settings() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    set_engine(None)


def render_text_image(lines: list[str], size: tuple[int, int] = (1200, 1600), font_size: int = 40) -> Image.Image:
    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=font_size)
    y = 80
    for text in lines:
        draw.text((80, y), text, font=font, fill="black")
        y += int(font_size * 1.8)
    return img


def image_bytes(img: Image.Image, fmt: str = "PNG", **kwargs) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


DOC_TEXT = [
    "Sunrise Family Clinic",
    "Dr. Ananya Rao   Date: 01/12/2026",
    "Rx",
    "1. Tab Paracetamol 500 mg  1-0-1  x 5 days",
    "2. Cap Amoxicillin 500 mg  1 cap TDS  x 7 days",
    "3. Tab Pantoprazole 40 mg  OD AC  x 14 days",
    "Advice: Drink plenty of fluids.",
    "Review after 5 days.",
]


@pytest.fixture
def doc_image() -> Image.Image:
    return render_text_image(DOC_TEXT)
