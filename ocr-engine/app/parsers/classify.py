"""Decide whether a document is a prescription, a lab report, or neither.

The caller's ``document_type`` wins when it names one of the two. Callers send
many spellings: the backend defaults to ``"general"``, the frontend sends
``"Prescription"``, ``"Lab report"``, ``"Medical report"``, ``"Discharge
summary"`` or ``"Other"``. Anything that is not clearly one of the two falls
back to keyword detection on the text.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

DocType = Literal["prescription", "lab_report", "other"]

_PRESCRIPTION_NAMES = {"prescription", "prescriptions", "rx", "medication", "medications"}
_LAB_NAMES = {
    "lab_report", "lab", "labs", "lab_result", "lab_results", "labreport", "laboratory",
    "laboratory_report", "lab_test", "pathology", "pathology_report", "blood_test", "test_report",
}  # fmt: skip

PRESCRIPTION_SIGNALS = [
    r"(?<!\w)(rx|r/x|℞)(?!\w)", r"(?<!\w)(tab|cap|syp|syr|inj)\b\.?", r"\b[0-9½]\s*-\s*[0-9½]\s*-\s*[0-9½]\b",
    r"(?<!\w)(od|bd|tds|qid|hs|sos)(?!\w)", r"\bx\s*\d+\s*days?\b", r"\b(after|before)\s+food\b",
    r"\bprescription\b", r"\b(mbbs|md)\b",
]  # fmt: skip
LAB_SIGNALS = [
    r"\breference\s+(range|interval)\b|\bref\.?\s*range\b|\bbiological\s+ref", r"\blaborator(y|ies)\b|\bpathology\b",
    r"\bdiagnostics?\b", r"\b(specimen|sample)\b", r"\b(collected|reported)\b", r"\binvestigation\b|\bobserved\s+value\b",
    r"\b(mg/dl|g/dl|mmol/l|iu/ml|ng/ml|pg/ml|u/l|cells/cumm)\b", r"\b(hba1c|haemoglobin|hemoglobin|tsh|creatinine|glucose)\b",
    r"\btest\s+name\b|\bresults?\b",
]  # fmt: skip


def normalise_document_type(value: Optional[str]) -> Optional[DocType]:
    """Map a caller-supplied type to prescription/lab_report, or None to auto-detect."""
    if not value:
        return None
    key = re.sub(r"[\s\-]+", "_", value.strip().lower())
    if key in _PRESCRIPTION_NAMES:
        return "prescription"
    if key in _LAB_NAMES:
        return "lab_report"
    return None


def detect_document_type(text: str) -> DocType:
    rx = sum(bool(re.search(p, text, re.I)) for p in PRESCRIPTION_SIGNALS)
    lab = sum(bool(re.search(p, text, re.I)) for p in LAB_SIGNALS)
    if rx >= 2 and rx > lab:
        return "prescription"
    if lab >= 2 and lab > rx:
        return "lab_report"
    return "other"


def classify(requested: Optional[str], text: str) -> tuple[DocType, Literal["caller", "detected"]]:
    normalised = normalise_document_type(requested)
    if normalised:
        return normalised, "caller"
    return detect_document_type(text), "detected"
