"""Generate the synthetic sample documents in ``sample_documents/``.

    python -m app.samples

Every name, clinic, lab and value here is made up. No real patient data.
Writes the six documents, ``labels.json`` (expected fields, used by
``python -m app.evaluate``) and ``ground_truth_lines.json`` (the exact text
drawn, used by the evaluator's "oracle" engine to measure the parsers alone).
"""
from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz  # type: ignore[no-redef]

OUT_DIR = Path(__file__).resolve().parent.parent / "sample_documents"
PAGE = (1240, 1754)  # A4 at 150 DPI

Row = list[tuple[int, str]]  # [(x, text), ...] drawn on one baseline


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size)  # bundled with Pillow: identical on every machine


def draw_page(rows: list[tuple[int, Row, int]]) -> tuple[Image.Image, list[dict[str, Any]]]:
    """rows: (y, [(x, text), ...], font_size). Returns the image and the drawn lines."""
    img = Image.new("RGB", PAGE, "white")
    draw = ImageDraw.Draw(img)
    lines: list[dict[str, Any]] = []
    for y, segments, size in rows:
        font = _font(size)
        for x, text in segments:
            draw.text((x, y), text, font=font, fill=(20, 20, 30))
            x0, y0, x1, y1 = draw.textbbox((x, y), text, font=font)
            lines.append({"text": text, "box": [x0, y0, x1, y1], "page": 1})
    return img, lines


def prescription_rows(clinic: str, address: str, doctor: str, date_label: str, meds: list[Row], advice: str) -> list[tuple[int, Row, int]]:
    rows: list[tuple[int, Row, int]] = [
        (70, [(80, clinic)], 48),
        (135, [(80, address)], 28),
        (200, [(80, doctor), (820, date_label)], 32),
        (250, [(80, "Patient: Sample Patient (synthetic)"), (820, "Age: 40")], 28),
        (360, [(80, "Rx")], 44),
    ]
    y = 440
    for med in meds:
        rows.append((y, med, 32))
        y += 80
    rows.append((y + 40, [(80, advice)], 28))
    rows.append((y + 160, [(820, "Signature")], 28))
    return rows


def to_jpeg(img: Image.Image, quality: int = 80) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def add_noise(img: Image.Image, sigma: float, seed: int) -> Image.Image:
    arr = np.asarray(img).astype(np.float32)
    arr += np.random.default_rng(seed).normal(0, sigma, arr.shape)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def build() -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    labels: dict[str, Any] = {}
    truth: dict[str, Any] = {}

    # 1. Clear prescription (PNG). med-4 has no dose amount: dosage must stay null.
    img, lines = draw_page(
        prescription_rows(
            "Sunrise Family Clinic",
            "12 Lake View Road, Pune (synthetic address)",
            "Dr. Ananya Rao, MBBS, MD",
            "Date: 01/12/2026",
            [
                [(80, "1. Tab Paracetamol 500 mg"), (640, "1-0-1"), (800, "x 5 days"), (960, "(after food)")],
                [(80, "2. Cap Amoxicillin 500 mg"), (640, "1 cap TDS"), (800, "x 7 days")],
                [(80, "3. Syp Ambroxol 15 mg/5 ml"), (640, "5 ml BD"), (800, "x 5 days")],
                [(80, "4. Tab Pantoprazole 40 mg"), (640, "OD AC"), (800, "x 14 days")],
            ],
            "Advice: Drink plenty of fluids. Review after 5 days.",
        )
    )
    img.save(OUT_DIR / "rx_clear.png")
    truth["rx_clear.png"] = lines
    labels["rx_clear.png"] = {
        "document_type": "prescription",
        "prescriber": "Dr. Ananya Rao",
        "clinic": "Sunrise Family Clinic",
        "document_date": "2026-12-01",
        "medications": [
            {"medicineName": "Paracetamol", "strength": "500 mg", "dosage": "1 tablet", "frequency": "1-0-1", "duration": "5 days"},
            {"medicineName": "Amoxicillin", "strength": "500 mg", "dosage": "1 capsule", "frequency": "TDS", "duration": "7 days"},
            {"medicineName": "Ambroxol", "strength": "15 mg/5 mL", "dosage": "5 mL", "frequency": "BD", "duration": "5 days"},
            {"medicineName": "Pantoprazole", "strength": "40 mg", "dosage": None, "frequency": "OD", "duration": "14 days"},
        ],
    }

    # 2. Rotated prescription (JPEG, page turned 90 degrees). med-3 has no strength,
    #    dose or duration printed: all three must stay null.
    img, lines = draw_page(
        prescription_rows(
            "Lotus Care Hospital",
            "45 Station Road, Nashik (synthetic address)",
            "Dr. Vikram Mehta, MBBS",
            "Date: 15-11-2026",
            [
                [(80, "1. Tab Azithromycin 500 mg"), (680, "1-0-0"), (840, "x 3 days")],
                [(80, "2. Tab Cetirizine 10 mg"), (680, "0-0-1"), (840, "x 5 days")],
                [(80, "3. Tab Dolo 650"), (680, "SOS")],
            ],
            "Advice: Steam inhalation twice a day.",
        )
    )
    img.rotate(90, expand=True, fillcolor="white").save(OUT_DIR / "rx_rotated.jpg", quality=90)
    truth["rx_rotated.jpg"] = lines
    labels["rx_rotated.jpg"] = {
        "document_type": "prescription",
        "prescriber": "Dr. Vikram Mehta",
        "clinic": "Lotus Care Hospital",
        "document_date": "2026-11-15",
        "medications": [
            {"medicineName": "Azithromycin", "strength": "500 mg", "dosage": "1 tablet", "frequency": "1-0-0", "duration": "3 days"},
            {"medicineName": "Cetirizine", "strength": "10 mg", "dosage": "1 tablet", "frequency": "0-0-1", "duration": "5 days"},
            {"medicineName": "Dolo 650", "strength": None, "dosage": None, "frequency": "SOS", "duration": None},
        ],
    }

    # 3. Blurred, slightly skewed, compressed prescription (JPEG).
    img, lines = draw_page(
        prescription_rows(
            "Green Valley Clinic",
            "8 Hill Road, Mumbai (synthetic address)",
            "Dr. Sana Iqbal, MD",
            "Date: 08/12/2026",
            [
                [(80, "1. Tab Metformin 500 mg"), (640, "1-0-1"), (800, "PC"), (900, "x 30 days")],
                [(80, "2. Tab Telmisartan 40 mg"), (640, "1-0-0"), (900, "x 30 days")],
                [(80, "3. Tab Atorvastatin 10 mg"), (640, "0-0-1"), (800, "HS"), (900, "x 30 days")],
            ],
            "Advice: Low salt diet. Review after 1 month.",
        )
    )
    blurred = img.filter(ImageFilter.GaussianBlur(1.8)).rotate(-2.0, expand=True, fillcolor="white")
    blurred.save(OUT_DIR / "rx_blurred.jpg", quality=70)
    truth["rx_blurred.jpg"] = lines
    labels["rx_blurred.jpg"] = {
        "document_type": "prescription",
        "prescriber": "Dr. Sana Iqbal",
        "clinic": "Green Valley Clinic",
        "document_date": "2026-12-08",
        "medications": [
            {"medicineName": "Metformin", "strength": "500 mg", "dosage": "1 tablet", "frequency": "1-0-1", "duration": "30 days"},
            {"medicineName": "Telmisartan", "strength": "40 mg", "dosage": "1 tablet", "frequency": "1-0-0", "duration": "30 days"},
            {"medicineName": "Atorvastatin", "strength": "10 mg", "dosage": "1 tablet", "frequency": "0-0-1", "duration": "30 days"},
        ],
    }

    # 4. Lab report (PNG table).
    lab_rows: list[tuple[int, Row, int]] = [
        (70, [(80, "CityCare Diagnostics Laboratory")], 46),
        (135, [(80, "21 MG Road, Bengaluru (synthetic address)")], 28),
        (200, [(80, "Patient: Sample Patient (synthetic)"), (760, "Age: 45 Yrs")], 28),
        (245, [(80, "Report Date: 05/12/2026"), (760, "Collected: 04/12/2026")], 28),
        (340, [(80, "Test Name"), (560, "Result"), (720, "Unit"), (900, "Reference Range")], 30),
    ]
    tests = [
        ("HbA1c", "5.6", "%", "4.0-5.6", ""),
        ("Fasting Blood Glucose", "92", "mg/dL", "70-100", ""),
        ("TSH", "6.8", "uIU/mL", "0.4-4.0", "H"),
        ("Haemoglobin", "12.1", "g/dL", "13.0-17.0", "L"),
        ("Vitamin D (25-OH)", "18.2", "ng/mL", "30-100", "L"),
    ]
    y = 410
    for name, result, unit, rng, flag in tests:
        segs = [(80, name), (560, result), (720, unit), (900, rng)]
        if flag:
            segs.append((1120, flag))
        lab_rows.append((y, segs, 30))
        y += 70
    lab_rows.append((y + 60, [(80, "End of report")], 26))
    img, lines = draw_page(lab_rows)
    img.save(OUT_DIR / "lab_report.png")
    truth["lab_report.png"] = lines
    labels["lab_report.png"] = {
        "document_type": "lab_report",
        "lab_name": "CityCare Diagnostics Laboratory",
        "document_date": "2026-12-05",
        "labs": [
            {"testName": n, "result": r, "units": u, "referenceRange": rg, "flag": f or None} for n, r, u, rg, f in tests
        ],
    }

    # 5. Text PDF (real text layer, no OCR needed).
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    pdf_lines: list[tuple[float, float, str, float]] = [
        (50, 60, "Metro Path Labs", 18),
        (50, 82, "7 Ring Road, Delhi (synthetic address)", 10),
        (50, 115, "Patient: Sample Patient (synthetic)", 10),
        (350, 115, "Age: 52 Yrs", 10),
        (50, 132, "Reported on: 10 Dec 2026", 10),
        (50, 170, "Investigation", 11),
        (250, 170, "Result", 11),
        (330, 170, "Units", 11),
        (420, 170, "Biological Ref. Interval", 11),
    ]
    pdf_tests = [
        ("Total Cholesterol", "212", "mg/dL", "< 200", "H"),
        ("LDL Cholesterol", "138", "mg/dL", "< 100", "H"),
        ("HDL Cholesterol", "45", "mg/dL", "> 40", ""),
        ("Serum Creatinine", "0.9", "mg/dL", "0.7-1.3", ""),
    ]
    y_pt = 195.0
    for name, result, unit, rng, flag in pdf_tests:
        pdf_lines += [(50, y_pt, name, 11), (250, y_pt, result, 11), (330, y_pt, unit, 11), (420, y_pt, rng, 11)]
        if flag:
            pdf_lines.append((540, y_pt, flag, 11))
        y_pt += 22
    for x, yy, text, size in pdf_lines:
        page.insert_text((x, yy), text, fontsize=size, fontname="helv")
    doc.save(OUT_DIR / "lab_report_text.pdf")
    doc.close()
    truth["lab_report_text.pdf"] = [{"text": t, "box": [x, yy - s, x + len(t) * s * 0.5, yy], "page": 1} for x, yy, t, s in pdf_lines]
    labels["lab_report_text.pdf"] = {
        "document_type": "lab_report",
        "lab_name": "Metro Path Labs",
        "document_date": "2026-12-10",
        "labs": [
            {"testName": n, "result": r, "units": u, "referenceRange": rg, "flag": f or None} for n, r, u, rg, f in pdf_tests
        ],
    }

    # 6. Scanned PDF (image only, no text layer): must go through OCR.
    img, lines = draw_page(
        prescription_rows(
            "Shanti Clinic",
            "3 Temple Street, Jaipur (synthetic address)",
            "Dr. Rahul Verma, MBBS",
            "Date: 20/11/2026",
            [
                [(80, "1. Cap Omeprazole 20 mg"), (640, "1-0-0"), (800, "AC"), (900, "x 14 days")],
                [(80, "2. Tab Montelukast 10 mg"), (640, "0-0-1"), (900, "x 10 days")],
                [(80, "3. Syp Cetirizine 5 mg/5 ml"), (640, "5 ml HS"), (900, "x 5 days")],
            ],
            "Advice: Avoid cold drinks.",
        )
    )
    scanned = add_noise(img.convert("L"), sigma=6, seed=7)
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=to_jpeg(scanned))
    doc.save(OUT_DIR / "rx_scanned.pdf")
    doc.close()
    truth["rx_scanned.pdf"] = lines
    labels["rx_scanned.pdf"] = {
        "document_type": "prescription",
        "prescriber": "Dr. Rahul Verma",
        "clinic": "Shanti Clinic",
        "document_date": "2026-11-20",
        "medications": [
            {"medicineName": "Omeprazole", "strength": "20 mg", "dosage": "1 capsule", "frequency": "1-0-0", "duration": "14 days"},
            {"medicineName": "Montelukast", "strength": "10 mg", "dosage": "1 tablet", "frequency": "0-0-1", "duration": "10 days"},
            {"medicineName": "Cetirizine", "strength": "5 mg/5 mL", "dosage": "5 mL", "frequency": "HS", "duration": "5 days"},
        ],
    }

    (OUT_DIR / "labels.json").write_text(json.dumps(labels, indent=2) + "\n", encoding="utf-8")
    (OUT_DIR / "ground_truth_lines.json").write_text(json.dumps(truth, indent=1) + "\n", encoding="utf-8")
    return labels


if __name__ == "__main__":
    built = build()
    for name in built:
        print(f"wrote sample_documents/{name}")
    print("wrote sample_documents/labels.json, sample_documents/ground_truth_lines.json")
