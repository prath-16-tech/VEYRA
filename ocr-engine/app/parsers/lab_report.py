"""Lab report parser: test name, result, unit, printed reference range, H/L flag.

Values, units and ranges are kept as printed (only whitespace is tidied). A flag
is reported only when the report prints one; this service never compares a
result against a range itself.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from app.confidence import FieldValue, assess_header, assess_item
from app.extraction.engine import TextLine
from app.parsers.common import LAB_LABEL_ONLY_RE, LAB_RE, find_document_date, find_named_line
from app.parsers.rows import Provenance, Row, group_rows
from app.schemas.output import DateField, LabResult, NamedField

_NUM = r"\d+(?:\.\d+)?"
QUALITATIVE = (
    r"non[\s-]?reactive|reactive|positive|negative|nil|absent|present|trace|"
    r"not\s+detected|detected|normal|abnormal"
)
RESULT_RE = re.compile(
    rf"(?<![\w.\-/])(?P<res>[<>≤≥]\s*{_NUM}|{_NUM}|(?:{QUALITATIVE}))(?![\w.\-–—/]|\s*[-–—]\s*\d|\s*/\s*\d)",
    re.I,
)
RANGE_RE = re.compile(
    rf"(?P<range>{_NUM}\s*[-–—]\s*{_NUM}|[<>≤≥]\s*=?\s*{_NUM}|(?:up\s*to|upto|less\s+than|more\s+than|below|above)\s*{_NUM})",
    re.I,
)
UNIT_RE = re.compile(
    r"(?<![\w/])(?P<unit>%|(?:x\s?)?10\^?\d+/[a-zµμ]+|[a-zµμ][a-zµμ0-9^.]*/[a-zµμ0-9^.]+(?:/[0-9.]+\s?m2)?|"
    r"fl|pg|sec(?:onds)?|ratio|iu|u)(?![\w/])",
    re.I,
)
FLAG_RE = re.compile(r"(?<![\w/])(?P<flag>high|low|h|l|↑|↓|\*)(?![\w/])", re.I)

HEADER_WORDS = re.compile(
    r"\b(test|tests|investigation|parameter|result|results|observed|value|units?|reference|range|interval|biological)\b",
    re.I,
)
NON_TEST_START = re.compile(
    r"^\s*(date|age|sex|gender|patient|name|ref|referred|sample|specimen|collected|reported|received|"
    r"registered|lab\s*(?:no|id)|page|mobile|phone|tel|id|uhid|report|dr\.?|doctor|signature|end\s+of)\b",
    re.I,
)
NON_TEST_ANYWHERE = re.compile(r"\b(age|yrs?|years|sex|gender|male|female|mobile|phone|uhid|page)\b", re.I)
UNIT_IN_NAME_RE = re.compile(r"\s*\((?P<unit>[^)]{1,15})\)\s*$")


@dataclass
class LabParse:
    lab_name: NamedField
    document_date: DateField
    labs: list[LabResult]
    flags: list[str]
    field_confidences: list[float]


def _tidy(s: str) -> str:
    s = re.sub(r"\s*([-–—])\s*", "-", s.strip()) if re.fullmatch(rf"{_NUM}\s*[-–—]\s*{_NUM}", s.strip()) else s
    return re.sub(r"\s+", " ", s).strip()


def parse_lab_row(row: Row) -> Optional[dict]:
    """Parse one table row. Returns field values with their (start, end) spans, or None."""
    text = row.text
    if NON_TEST_START.match(text) or NON_TEST_ANYWHERE.search(text):
        return None
    if len(HEADER_WORDS.findall(text)) >= 2 and not re.search(r"\d", text):
        return None

    for m in RESULT_RE.finditer(text):
        name_part = text[: m.start()]
        if len(name_part.strip(" :.-|")) < 2 or not re.search(r"[A-Za-z]", name_part):
            continue  # a test name needs letters ("T3" is fine, "1." is not)
        name_span = (0, len(name_part.rstrip(" :.-|")))
        name = name_part.strip(" :.-|")
        rest_start = m.end()
        break
    else:
        return None

    out: dict = {"testName": (name, name_span), "result": (_tidy(m["res"]), m.span("res"))}
    rest = text[rest_start:]
    taken: list[tuple[int, int]] = []

    rng = RANGE_RE.search(rest)
    if rng:
        s, e = rng.span("range")
        out["referenceRange"] = (_tidy(rng["range"]), (rest_start + s, rest_start + e))
        taken.append((s, e))

    for u in UNIT_RE.finditer(rest):
        if any(u.start() < e and u.end() > s for s, e in taken):
            continue
        out["units"] = (u["unit"], (rest_start + u.start("unit"), rest_start + u.end("unit")))
        taken.append(u.span("unit"))
        break

    for f in FLAG_RE.finditer(rest):
        if any(f.start() < e and f.end() > s for s, e in taken):
            continue
        token = f["flag"].lower()
        flag = "H" if token in ("h", "high", "↑", "*") else "L"
        if token == "*":
            continue  # an asterisk does not say which direction
        out["flag"] = (flag, (rest_start + f.start(), rest_start + f.end()))
        break

    if "units" not in out:
        um = UNIT_IN_NAME_RE.search(name)
        if um and UNIT_RE.fullmatch(um["unit"].strip()):
            out["units"] = (um["unit"].strip(), name_span)
            out["testName"] = (name[: um.start()].strip(), name_span)

    # A real test row prints a unit or a range (or a word result such as "Negative").
    # Anything else (addresses, IDs, phone numbers) is not a lab result.
    qualitative = bool(re.fullmatch(QUALITATIVE, out["result"][0], re.I))
    if not (qualitative or "units" in out or "referenceRange" in out):
        return None
    return out


def parse_lab_report(lines: list[TextLine], threshold: float = 0.75) -> LabParse:
    rows = group_rows(lines)
    reading_order = [ln for r in rows for ln in r.lines]
    flags: list[str] = []
    confidences: list[float] = []

    lab_fv = find_named_line(reading_order, LAB_RE, exclude=LAB_LABEL_ONLY_RE) or FieldValue(None, None)
    lab_uncertain, lab_flags = assess_header("lab name", lab_fv, threshold)
    flags.extend(lab_flags)
    if lab_fv.present and lab_fv.confidence is not None:
        confidences.append(lab_fv.confidence)
    lab_name = NamedField(name=lab_fv.value, confidence=lab_fv.confidence, uncertain=lab_uncertain, source_box_ids=lab_fv.box_ids)

    found = find_document_date(
        reading_order,
        [r"report(ed)?\b", r"\b(date|dt)\b", r"(collect|sample|receiv|regist)"],
    )
    date_fv = found.field if found else FieldValue(None, None)
    date_uncertain, date_flags = assess_header("report date", date_fv, threshold)
    flags.extend(date_flags)
    if date_fv.present and date_fv.confidence is not None:
        confidences.append(date_fv.confidence)
    document_date = DateField(
        value=found.iso if found else None,
        raw=found.raw if found else None,
        confidence=date_fv.confidence,
        uncertain=date_uncertain,
        source_box_ids=date_fv.box_ids,
    )

    labs: list[LabResult] = []
    for row in rows:
        parsed = parse_lab_row(row)
        if not parsed:
            continue
        label = f"lab-{len(labs) + 1}"
        fields: dict[str, FieldValue] = {}
        values: dict[str, Optional[str]] = {}
        for key in ("testName", "result", "units", "referenceRange", "flag"):
            if key in parsed:
                value, (s, e) = parsed[key]
                prov: Provenance = row.provenance(s, e)
                fields[key] = FieldValue(value, prov.confidence, prov.box_ids)
                values[key] = value
            else:
                fields[key] = FieldValue(None, None)
                values[key] = None
        qualitative = bool(re.fullmatch(QUALITATIVE, values["result"] or "", re.I))
        required = ["testName", "result"] + ([] if qualitative else ["units"])
        assessment = assess_item(label, {k: v for k, v in fields.items() if k != "flag"}, required, threshold)
        boxes = [ln.output_box for ln in row.lines]  # input-image pixels
        labs.append(
            LabResult(
                id=label,
                testName=values["testName"],
                result=values["result"],
                units=values["units"],
                referenceRange=values["referenceRange"],
                flag=values["flag"],  # type: ignore[arg-type]
                confidence=assessment.confidence,
                uncertain=assessment.uncertain,
                field_confidence=assessment.field_confidence,
                source_box_ids=sorted(ln.id for ln in row.lines),
                page=row.page,
                bounding_box=[
                    round(min(p[0] for b in boxes for p in b), 1),
                    round(min(p[1] for b in boxes for p in b), 1),
                    round(max(p[0] for b in boxes for p in b), 1),
                    round(max(p[1] for b in boxes for p in b), 1),
                ],
                source_text=row.text,
            )
        )
        flags.extend(assessment.flags)
        if values["referenceRange"] is None and not qualitative:
            flags.append(f"no reference range printed for {label}")
        confidences.extend(assessment.field_confidence.values())
    if not labs:
        flags.append("no lab results found")
    return LabParse(lab_name, document_date, labs, flags, confidences)
