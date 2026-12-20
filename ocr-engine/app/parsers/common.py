"""Header fields shared by both parsers: dates, prescriber, clinic, lab name."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Iterable, Optional

from app.confidence import FieldValue
from app.extraction.engine import TextLine

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}  # fmt: skip
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?"

# Day-first numeric dates (Indian convention): 01/12/2026, 1-12-26, 01.12.2026
DATE_DMY = re.compile(r"(?<![\d/.-])(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4}|\d{2})(?![\d/.-])")
DATE_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
DATE_D_MON_Y = re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?[\s-]+{_MON}[\s,-]+(\d{{4}}|\d{{2}})(?!\d)", re.I)
DATE_MON_D_Y = re.compile(rf"\b{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})(?!\d)", re.I)

BIRTH_WORDS = re.compile(r"\b(dob|d\.o\.b|birth|born)\b", re.I)

DEGREES = r"(?:MBBS|M\.?B\.?B\.?S|MD|M\.D|MS|DNB|BAMS|BHMS|BDS|MDS|DM|MCh|FRCS|MRCP|DCH|DGO|DOMS|FCPS|PhD|Reg)"
PRESCRIBER_RE = re.compile(r"(?<![A-Za-z])(Dr|Doctor)\b\.?\s*(?P<name>[A-Z][A-Za-z.'\- ]{1,60})")
PRESCRIBER_LABEL_RE = re.compile(r"\b(?:prescriber|consultant|prescribed by|physician)\s*[:\-]\s*(?P<name>[A-Z][A-Za-z.'\- ]{2,60})", re.I)
CLINIC_RE = re.compile(
    r"\b(clinic|hospital|medical cent(?:re|er)|nursing home|health\s?care|polyclinic|dispensary|"
    r"medicare|multi-?speciality|multi-?specialty|health cent(?:re|er))\b",
    re.I,
)
LAB_RE = re.compile(
    r"\b(laborator(?:y|ies)|diagnostics?|pathology|path\s*labs?|diagnostic cent(?:re|er)|labs)\b",
    re.I,
)
LAB_LABEL_ONLY_RE = re.compile(r"\blab\.?\s*(no|id|number|ref)\b", re.I)


@dataclass
class DateFound:
    iso: str
    raw: str
    field: FieldValue


def _valid(y: int, m: int, d: int) -> Optional[date]:
    if y < 100:
        y += 2000
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def find_dates(text: str) -> list[tuple[int, int, date]]:
    """All valid dates in ``text`` as (start, end, date)."""
    found: list[tuple[int, int, date]] = []
    for m in DATE_ISO.finditer(text):
        dt = _valid(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if dt:
            found.append((m.start(), m.end(), dt))
    for m in DATE_DMY.finditer(text):
        if any(s <= m.start() < e for s, e, _ in found):
            continue
        dt = _valid(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if dt:
            found.append((m.start(), m.end(), dt))
    for m in DATE_D_MON_Y.finditer(text):
        dt = _valid(int(m.group(3)), MONTHS[m.group(2).lower()[:3]], int(m.group(1)))
        if dt:
            found.append((m.start(), m.end(), dt))
    for m in DATE_MON_D_Y.finditer(text):
        dt = _valid(int(m.group(3)), MONTHS[m.group(1).lower()[:3]], int(m.group(2)))
        if dt:
            found.append((m.start(), m.end(), dt))
    return sorted(found, key=lambda t: t[0])


def find_document_date(lines: Iterable[TextLine], preferred_labels: list[str]) -> Optional[DateFound]:
    """Pick the document date, preferring lines whose label matches ``preferred_labels`` in order."""
    candidates: list[tuple[int, int, TextLine, tuple[int, int, date]]] = []
    for order, ln in enumerate(lines):
        if BIRTH_WORDS.search(ln.text):
            continue
        for hit in find_dates(ln.text):
            rank = len(preferred_labels)
            for i, label in enumerate(preferred_labels):
                if re.search(label, ln.text, re.I):
                    rank = i
                    break
            candidates.append((rank, order, ln, hit))
    if not candidates:
        return None
    rank, _, ln, (s, e, dt) = min(candidates, key=lambda c: (c[0], c[1]))
    return DateFound(iso=dt.isoformat(), raw=ln.text[s:e].strip(), field=FieldValue(dt.isoformat(), ln.confidence, [ln.id]))


def find_prescriber(lines: Iterable[TextLine]) -> Optional[FieldValue]:
    for ln in lines:
        if CLINIC_RE.search(ln.text) and "'s" in ln.text:
            continue  # "Dr. Rao's Clinic" is the clinic, not the prescriber
        m = PRESCRIBER_LABEL_RE.search(ln.text) or PRESCRIBER_RE.search(ln.text)
        if not m:
            continue
        name = _clean_person_name(m.group("name"))
        if not name or len(name.replace(".", "").replace(" ", "")) < 2:
            continue
        prefix = "Dr. " if m.re is PRESCRIBER_RE else ""
        if prefix and name.lower().startswith("dr"):
            prefix = ""
        return FieldValue(prefix + name, ln.confidence, [ln.id])
    return None


def _clean_person_name(name: str) -> str:
    name = re.split(rf"[,(|]|\s{DEGREES}\b|\s+(?:Date|Dt|Reg|Regd|Ph|Mob|Tel)\b", name)[0]
    name = re.sub(r"\s+", " ", name).strip(" .-'")
    return name


def find_named_line(lines: Iterable[TextLine], pattern: re.Pattern[str], exclude: Optional[re.Pattern[str]] = None) -> Optional[FieldValue]:
    """First line matching ``pattern`` (e.g. clinic or lab keywords), as the field value."""
    for ln in lines:
        if exclude is not None and exclude.search(ln.text):
            continue
        if pattern.search(ln.text):
            value = re.sub(r"\s+", " ", ln.text).strip(" :-|")
            if len(value) >= 3:
                return FieldValue(value, ln.confidence, [ln.id])
    return None
