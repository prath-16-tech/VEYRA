"""Per-field confidence and uncertainty flags.

Rules (from the brief):
- a field's confidence is the lowest confidence of the OCR lines it came from;
- a field below ``threshold`` (default 0.75), or a required field that is
  missing, makes the item ``uncertain`` and adds a human-readable reason to
  ``flags``;
- nothing is ever filled in to make an item look complete.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional


@dataclass
class FieldValue:
    value: Any
    confidence: Optional[float]
    box_ids: list[int] = field(default_factory=list)

    @property
    def present(self) -> bool:
        return self.value not in (None, "", [])


@dataclass
class Assessment:
    field_confidence: dict[str, float]
    confidence: float
    uncertain: bool
    flags: list[str]


def assess_item(
    label: str,
    fields: dict[str, FieldValue],
    required: Iterable[str],
    threshold: float,
    extra_flags: Iterable[str] = (),
) -> Assessment:
    """Score one medication or lab line."""
    flags: list[str] = list(extra_flags)
    field_confidence: dict[str, float] = {}
    for name, fv in fields.items():
        if fv.present and fv.confidence is not None:
            field_confidence[name] = round(fv.confidence, 3)

    for name in required:
        fv = fields.get(name)
        if fv is None or not fv.present:
            flags.append(f"{name} missing for {label}")

    for name, conf in field_confidence.items():
        if conf < threshold:
            flags.append(f"{name} low confidence ({conf:.2f}) for {label}")

    confidence = round(sum(field_confidence.values()) / len(field_confidence), 3) if field_confidence else 0.0
    return Assessment(field_confidence, confidence, uncertain=bool(flags), flags=flags)


def assess_header(label: str, fv: FieldValue, threshold: float) -> tuple[bool, list[str]]:
    """Uncertainty for a single document-level field (prescriber, date, ...)."""
    if not fv.present:
        return True, [f"{label} not found"]
    if fv.confidence is not None and fv.confidence < threshold:
        return True, [f"{label} low confidence ({fv.confidence:.2f})"]
    return False, []


def document_confidence(values: Iterable[Optional[float]]) -> float:
    """Mean confidence of the parsed fields (not of all OCR lines)."""
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 3) if vals else 0.0
