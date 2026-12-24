"""Prescription parser for Indian prescription conventions.

Understands: dosage forms (Tab, Cap, Syp, Inj, ...), dose patterns (1-0-1,
1-1-1, 0-0-1, 1/2-0-1/2), frequency shorthand (OD, BD, TDS, QID, HS, SOS, STAT,
Q6H), durations (x 5 days, for 2 weeks, 5/7), timing (AC/PC, after food) and
explicit routes (oral, IV, IM, SC, topical, ...).

Nothing is guessed. A field that is not printed stays ``None`` and the
medication is marked ``uncertain`` with a reason. The only derivations are
direct readings of what is printed:
- ``dosage`` from a dose pattern when the form is tablet/capsule and every
  non-zero slot is the same (``Tab ... 1-0-1`` -> "1 tablet");
- ``route`` from the printed dosage form (``Tab`` -> oral, ``Cream`` -> topical).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional, Union

from app.catalogue import match_medicine
from app.confidence import FieldValue, assess_header, assess_item
from app.extraction.engine import TextLine
from app.parsers.common import CLINIC_RE, find_document_date, find_named_line, find_prescriber
from app.parsers.rows import Provenance, Row, group_rows, join_rows
from app.schemas.output import DateField, Medication, NamedField

# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

_FORM_ALT = (
    r"tab(?:let)?s?|cap(?:sule)?s?|syp|syr(?:up)?|susp(?:ension)?|inj(?:ection)?|oint(?:ment)?|"
    r"cream|gel|lotion|eye\s*drops?|ear\s*drops?|drops?|inh(?:aler)?|rotacaps?|respules?|"
    r"neb(?:uli[sz]er)?|sachets?|pwd|powder|nasal\s*spray|spray|lozenges?"
)
_RX = r"(?:rx|r/x|℞)"
START_RE = re.compile(
    rf"^\s*(?:{_RX}\s*[:.]?\s*)?(?:\(?\d{{1,2}}\s*[.,)]\s*|[-•*]\s*)?(?:{_RX}\s*[:.]?\s*)?(?P<form>{_FORM_ALT})(?![\w\-/])\.?\s*:?\s*",
    re.I,
)
# "1." / "1)" and the OCR misread "1," all count as a list number.
NUMBERED_RE = re.compile(rf"^\s*(?:{_RX}\s*[:.]?\s*)?\(?\d{{1,2}}\s*[.,)]\s+(?=[A-Za-z])", re.I)
RX_RE = re.compile(rf"^\s*{_RX}(?![\w\-/])\s*[:.]?\s*", re.I)
END_RE = re.compile(
    r"^\s*(advice|adv\b|instructions?|follow[\s-]?up|review|next\s+visit|investigations?|diet|"
    r"signature|sign\b|notes?|remarks?)\b",
    re.I,
)

FORM_CANONICAL: list[tuple[str, str]] = [
    ("eyedrop", "eye drops"), ("eardrop", "ear drops"), ("nasalspray", "nasal spray"),
    ("tab", "tablet"), ("cap", "capsule"), ("syp", "syrup"), ("syr", "syrup"),
    ("susp", "suspension"), ("inj", "injection"), ("oint", "ointment"), ("cream", "cream"),
    ("gel", "gel"), ("lotion", "lotion"), ("drop", "drops"), ("inh", "inhaler"),
    ("rotacap", "rotacap"), ("respule", "respules"), ("neb", "nebuliser"), ("sachet", "sachet"),
    ("pwd", "powder"), ("powder", "powder"), ("spray", "spray"), ("lozenge", "lozenge"),
]  # fmt: skip
FORM_ROUTE = {
    "tablet": "oral", "capsule": "oral", "syrup": "oral", "suspension": "oral", "sachet": "oral",
    "lozenge": "oral", "ointment": "topical", "cream": "topical", "gel": "topical", "lotion": "topical",
    "inhaler": "inhalation", "rotacap": "inhalation", "respules": "inhalation", "nebuliser": "inhalation",
    "eye drops": "ophthalmic", "ear drops": "otic", "nasal spray": "nasal",
}  # fmt: skip
SOLID_FORMS = {"tablet", "capsule"}

_N = r"\d+(?:[.,]\d+)?"
_MU = r"(?:mg|mcg|µg|μg|ug|gms?|gm|g|iu|i\.u\.|%|meq|mmol)"
STRENGTH_RE = re.compile(
    rf"(?<![\w.])(?P<a>{_N})\s*(?P<ua>{_MU})?(?:\s*(?P<sep>/|\+)\s*(?P<b>{_N})\s*(?P<ub>{_MU}|ml))?(?:\s*(?P<uc>{_MU}))?(?!\w)",
    re.I,
)

_DIGIT = r"(?:1/2|½|[0-9OoIl])"
_DASH = r"\s*[-–—]\s*"
PATTERN_RE = re.compile(
    rf"(?<![\w/.\-–—])(?P<p>{_DIGIT}(?:\.5)?{_DASH}{_DIGIT}(?:\.5)?{_DASH}{_DIGIT}(?:\.5)?(?:{_DASH}{_DIGIT}(?:\.5)?)?)(?![\w/.\-–—])"
)

FREQ_ABBREVIATIONS: list[tuple[re.Pattern[str], Optional[float], str]] = [
    (re.compile(r"(?<![\w\-/])(od|o\.d\.?|qd|once\s+(?:a\s+)?daily|once\s+a\s+day)(?![\w\-/])", re.I), 1, "daily"),
    (re.compile(r"(?<![\w\-/])(bd|b\.d\.?|bid|twice\s+(?:a\s+)?daily|twice\s+a\s+day)(?![\w\-/])", re.I), 2, "daily"),
    (re.compile(r"(?<![\w\-/])(tds|t\.d\.s\.?|tid|thrice\s+daily|three\s+times\s+(?:a\s+day|daily))(?![\w\-/])", re.I), 3, "daily"),
    (re.compile(r"(?<![\w\-/])(qid|q\.i\.d\.?|qds|four\s+times\s+(?:a\s+day|daily))(?![\w\-/])", re.I), 4, "daily"),
    (re.compile(r"(?<![\w\-/])(hs|h\.s\.?|at\s+bed\s*time|bedtime)(?![\w\-/])", re.I), 1, "bedtime"),
    (re.compile(r"(?<![\w\-/])(sos|s\.o\.s\.?|prn|as\s+needed|when\s+required|if\s+required)(?![\w\-/])", re.I), None, "as_needed"),
    (re.compile(r"(?<![\w\-/])(stat)(?![\w\-/])", re.I), None, "stat"),
    (re.compile(r"(?<![\w\-/])(once\s+(?:a\s+)?weekly|once\s+a\s+week|weekly)(?![\w\-/])", re.I), 1 / 7, "weekly"),
    (re.compile(r"(?<![\w\-/])(alternate\s+days?|every\s+other\s+day)(?![\w\-/])", re.I), 0.5, "alternate"),
]  # fmt: skip
HOURLY_RE = re.compile(r"(?<![\w\-/])(?:q\s?(?P<a>\d{1,2})\s?h|(?P<b>\d{1,2})\s*(?:hourly|hrly))(?![\w\-/])", re.I)

_DUR_UNITS = r"days?|weeks?|wks?|months?|mths?"
DURATION_RES = [
    # "x 5 days", "x5days" (OCR often drops spaces), "for 2 weeks", "10 days"
    re.compile(rf"(?:(?<![\w\-/])(?:x|for)\s*|[×*]\s*|(?<![\w.]))(?P<n>\d{{1,3}})\s*(?P<u>{_DUR_UNITS})(?![\w\-/])", re.I),
    re.compile(r"(?:(?<![\w\-/])(?:x|for)|[×*])\s*(?P<n>\d{1,3})\s*(?P<u>d|w|m)(?![\w\-/])", re.I),
]
DURATION_SLASH_RE = re.compile(r"(?<![\d/.])(?P<n>\d{1,2})\s*/\s*(?P<d>7|52|12)(?![\d/.])")
DURATION_ONGOING_RE = re.compile(
    r"(?<![\w\-/])(to\s+continue|continue|long[\s-]term|till\s+(?:next\s+)?(?:review|visit))(?![\w\-/])", re.I
)

DOSE_RE = re.compile(
    r"(?<![\w/.])(?P<n>\d+(?:\.\d+)?|1/2|½|one|two|three|half)\s*"
    r"(?P<u>tab(?:let)?s?|cap(?:sule)?s?|tsp|teaspoons?|tbsp|tablespoons?|ml|puffs?|drops?|units?|sachets?|spoons?)(?![\w\-/])",
    re.I,
)
DOSE_UNIT = {
    "tab": "tablet", "cap": "capsule", "tsp": "teaspoon", "teaspoon": "teaspoon", "tbsp": "tablespoon",
    "tablespoon": "tablespoon", "ml": "mL", "puff": "puff", "drop": "drop", "unit": "unit",
    "sachet": "sachet", "spoon": "spoon",
}  # fmt: skip
NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "half": "1/2", "½": "1/2"}

InstructionValue = Union[str, Callable[[re.Match[str]], str]]
INSTRUCTIONS: list[tuple[re.Pattern[str], InstructionValue]] = [
    (re.compile(r"(?<![\w\-/])(?:AC|A\.C\.?|a\.c\.)(?![\w\-/])"), "before food"),
    (re.compile(r"(?<![\w\-/])(?:PC|P\.C\.?|p\.c\.)(?![\w\-/])"), "after food"),
    (re.compile(r"(?<![\w\-/])(?:after|before)\s+(?:food|meals?|breakfast|lunch|dinner)(?![\w\-/])", re.I), lambda m: m.group(0).lower()),
    (re.compile(r"(?<![\w\-/])empty\s+stomach(?![\w\-/])", re.I), "on an empty stomach"),
    (re.compile(r"(?<![\w\-/])with\s+(?:food|meals?|milk|water)(?![\w\-/])", re.I), lambda m: m.group(0).lower()),
]  # fmt: skip

ROUTES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?<![\w\-/])(?:orally|oral|by\s+mouth|PO|p\.o\.?)(?![\w\-/])", re.I), "oral"),
    (re.compile(r"(?<![\w\-/])(?:IV|I\.V\.?|i\.v\.|intravenous(?:ly)?)(?![\w\-/])"), "intravenous"),
    (re.compile(r"(?<![\w\-/])(?:IM|I\.M\.?|i\.m\.|intramuscular(?:ly)?)(?![\w\-/])"), "intramuscular"),
    (re.compile(r"(?<![\w\-/])(?:SC|S\.C\.?|s\.c\.|subcut(?:aneous(?:ly)?)?)(?![\w\-/])"), "subcutaneous"),
    (re.compile(r"(?<![\w\-/])(?:SL|sublingual(?:ly)?)(?![\w\-/])"), "sublingual"),
    (re.compile(r"(?<![\w\-/])(?:topical(?:ly)?|local\s+application|apply)(?![\w\-/])", re.I), "topical"),
    (re.compile(r"(?<![\w\-/])(?:inhale|inhalation)(?![\w\-/])", re.I), "inhalation"),
]
# OCR often drops the space between short uppercase codes: "5mlBD", "ODAC",
# "TDSPC". Only these exact uppercase codes are split, never ordinary words.
GLUE_FREQ: dict[str, tuple[Optional[float], str]] = {
    "TDS": (3, "daily"), "QID": (4, "daily"), "SOS": (None, "as_needed"),
    "OD": (1, "daily"), "BD": (2, "daily"), "HS": (1, "bedtime"),
}  # fmt: skip
GLUE_INSTR = {"AC": "before food", "PC": "after food"}
_GLUE_CODE = "TDS|QID|SOS|OD|BD|HS|AC|PC"
GLUED_RE = re.compile(
    rf"(?:(?<![\w.\-/])(?P<n>\d+(?:\.\d+)?)\s*(?P<u>(?i:ml|tabs?|caps?))|(?<![A-Za-z\-/]))"
    rf"(?P<codes>(?:{_GLUE_CODE}){{1,3}})(?![\w\-/])"
)
QUANTITY_RE = re.compile(r"(?<![\w\-/])(?:qty|quantity|no\.|#)\s*[:.\-]?\s*(?P<n>\d{1,4})(?![\w\-/])", re.I)

UNIT_CANONICAL = {
    "mg": "mg", "mcg": "mcg", "µg": "mcg", "μg": "mcg", "ug": "mcg", "g": "g", "gm": "g", "gms": "g",
    "iu": "IU", "i.u.": "IU", "%": "%", "meq": "mEq", "mmol": "mmol", "ml": "mL",
}  # fmt: skip


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


@dataclass
class Hit:
    start: int
    end: int
    value: object
    extra: dict = field(default_factory=dict)


def _overlaps(start: int, end: int, consumed: list[tuple[int, int]]) -> bool:
    return any(start < e and end > s for s, e in consumed)


def canonical_form(word: str) -> str:
    w = re.sub(r"\s+", "", word.lower())
    for prefix, form in FORM_CANONICAL:
        if w.startswith(prefix):
            return form
    return w


def _unit(u: Optional[str]) -> Optional[str]:
    if u is None:
        return None
    return UNIT_CANONICAL.get(u.lower(), u)


def _num(n: str) -> str:
    return n.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", n) else n


def find_strength(text: str, consumed: list[tuple[int, int]]) -> Optional[Hit]:
    for m in STRENGTH_RE.finditer(text):
        if _overlaps(m.start(), m.end(), consumed):
            continue
        ua, ub, uc = _unit(m["ua"]), _unit(m["ub"]), _unit(m["uc"])
        if not (ua or ub or uc):
            continue  # a bare number ("Dolo 650") is part of the name, not a strength
        if m["sep"] and m["b"]:
            sep = "/" if m["sep"] == "/" else " + "
            if ua and (ub or uc):
                value = f"{_num(m['a'])} {ua}{sep}{_num(m['b'])} {ub or uc}"
            elif ua:
                value = f"{_num(m['a'])} {ua}{sep}{_num(m['b'])}"
            else:
                value = f"{_num(m['a'])}{sep.strip()}{_num(m['b'])} {ub or uc}"
        else:
            if not ua:
                continue
            value = f"{_num(m['a'])} {ua}"
        value = value.replace(" %", "%")
        if ub == "mL" and not ua:
            continue  # "5 ml" on its own is a dose, not a strength
        return Hit(m.start(), m.end(), value)
    return None


def _pattern_values(raw: str) -> list[float]:
    cleaned = raw.translate(str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1"}))
    out = []
    for part in re.split(r"\s*[-–—]\s*", cleaned.strip()):
        part = part.strip()
        out.append(0.5 if part in ("1/2", "½") else float(part))
    return out


def _fmt_qty(v: float) -> str:
    if v == 0.5:
        return "1/2"
    return str(int(v)) if float(v).is_integer() else str(v)


def find_pattern(text: str, consumed: list[tuple[int, int]]) -> Optional[Hit]:
    for m in PATTERN_RE.finditer(text):
        if _overlaps(m.start(), m.end(), consumed) or not re.search(r"\d|½", m["p"]):
            continue
        values = _pattern_values(m["p"])
        canonical = "-".join(_fmt_qty(v) for v in values)
        return Hit(m.start("p"), m.end("p"), canonical, {"values": values})
    return None


def find_abbreviations(text: str, consumed: list[tuple[int, int]]) -> list[Hit]:
    hits: list[Hit] = []
    for regex, per_day, kind in FREQ_ABBREVIATIONS:
        for m in regex.finditer(text):
            if _overlaps(m.start(), m.end(), consumed):
                continue
            raw = m.group(0)
            value = raw.replace(".", "").upper() if len(raw.replace(".", "")) <= 4 else raw.lower()
            hits.append(Hit(m.start(), m.end(), value, {"per_day": per_day, "kind": kind}))
    for m in HOURLY_RE.finditer(text):
        if _overlaps(m.start(), m.end(), consumed):
            continue
        hours = int(m["a"] or m["b"])
        if 1 <= hours <= 24:
            hits.append(Hit(m.start(), m.end(), re.sub(r"\s+", "", m.group(0)).upper(), {"per_day": 24 / hours, "kind": "hourly"}))
    return sorted(hits, key=lambda h: h.start)


def find_duration(text: str, consumed: list[tuple[int, int]]) -> Optional[Hit]:
    hits: list[Hit] = []
    for regex in DURATION_RES:
        for m in regex.finditer(text):
            if _overlaps(m.start(), m.end(), consumed):
                continue
            n = int(m["n"])
            u = m["u"].lower()
            unit = "day" if u.startswith("d") else "week" if u.startswith("w") else "month"
            hits.append(Hit(m.start(), m.end(), f"{n} {unit}{'s' if n != 1 else ''}"))
    for m in DURATION_SLASH_RE.finditer(text):
        if _overlaps(m.start(), m.end(), consumed):
            continue
        n = int(m["n"])
        unit = {"7": "day", "52": "week", "12": "month"}[m["d"]]
        hits.append(Hit(m.start(), m.end(), f"{n} {unit}{'s' if n != 1 else ''}"))
    for m in DURATION_ONGOING_RE.finditer(text):
        if not _overlaps(m.start(), m.end(), consumed):
            hits.append(Hit(m.start(), m.end(), m.group(0).lower()))
    return min(hits, key=lambda h: h.start) if hits else None


def find_dose(text: str, consumed: list[tuple[int, int]]) -> Optional[Hit]:
    for m in DOSE_RE.finditer(text):
        if _overlaps(m.start(), m.end(), consumed):
            continue
        n = NUMBER_WORDS.get(m["n"].lower(), m["n"])
        u = m["u"].lower().rstrip("s")
        for key, unit in DOSE_UNIT.items():
            if u.startswith(key):
                break
        else:
            unit = u
        plural = n not in ("1", "1/2") and unit not in ("mL",)
        return Hit(m.start(), m.end(), f"{n} {unit}{'s' if plural else ''}")
    return None


def _split_codes(codes: str) -> Optional[list[str]]:
    out: list[str] = []
    i = 0
    while i < len(codes):
        for size in (3, 2):
            part = codes[i : i + size]
            if part in GLUE_FREQ or part in GLUE_INSTR:
                out.append(part)
                i += size
                break
        else:
            return None
    return out


def find_glued(
    text: str, consumed: list[tuple[int, int]], name_start: int = 0
) -> tuple[Optional[Hit], list[Hit], list[Hit]]:
    """Split glued tokens such as "5mlBD" or "ODAC" into dose, frequency and timing hits.

    A bare code cluster right where the medicine name starts (e.g. a brand
    printed in capitals) is left alone, so it stays part of the name.
    """
    dose: Optional[Hit] = None
    freqs: list[Hit] = []
    instrs: list[Hit] = []
    for m in GLUED_RE.finditer(text):
        if _overlaps(m.start(), m.end(), consumed):
            continue
        parts = _split_codes(m["codes"])
        if not parts or (m["n"] is None and len(parts) < 2):
            continue  # a lone, space-separated code is handled by the normal patterns
        if m["n"] is None and name_start and not text[name_start : m.start()].strip():
            continue
        if m["n"] is not None and dose is None:
            u = m["u"].lower().rstrip("s")
            unit = {"ml": "mL", "tab": "tablet", "cap": "capsule"}[u]
            plural = m["n"] != "1" and unit != "mL"
            dose = Hit(m.start("n"), m.end("u"), f"{m['n']} {unit}{'s' if plural else ''}")
        pos = m.start("codes")
        for part in parts:
            end = pos + len(part)
            if part in GLUE_FREQ:
                per_day, kind = GLUE_FREQ[part]
                freqs.append(Hit(pos, end, part, {"per_day": per_day, "kind": kind}))
            else:
                instrs.append(Hit(pos, end, GLUE_INSTR[part]))
            pos = end
    return dose, freqs, instrs


def find_instructions(text: str, consumed: list[tuple[int, int]]) -> list[Hit]:
    hits: list[Hit] = []
    for regex, value in INSTRUCTIONS:
        for m in regex.finditer(text):
            if not _overlaps(m.start(), m.end(), consumed):
                hits.append(Hit(m.start(), m.end(), value(m) if callable(value) else value))
    return sorted(hits, key=lambda h: h.start)


def find_route(text: str, consumed: list[tuple[int, int]]) -> Optional[Hit]:
    best: Optional[Hit] = None
    for regex, route in ROUTES:
        for m in regex.finditer(text):
            if not _overlaps(m.start(), m.end(), consumed) and (best is None or m.start() < best.start):
                best = Hit(m.start(), m.end(), route)
    return best


def find_quantity(text: str, consumed: list[tuple[int, int]]) -> Optional[Hit]:
    for m in QUANTITY_RE.finditer(text):
        if not _overlaps(m.start(), m.end(), consumed):
            return Hit(m.start(), m.end(), m["n"])
    return None


# --------------------------------------------------------------------------
# Field extraction for one medication
# --------------------------------------------------------------------------


@dataclass
class ExtractedFields:
    hits: dict[str, Hit]
    consumed: list[tuple[int, int]]
    abbreviations: list[Hit]
    instructions: list[Hit]


def extract_fields(text: str, start: int = 0) -> ExtractedFields:
    """Find all medication fields in ``text[start:]``. Spans are absolute offsets."""
    consumed: list[tuple[int, int]] = [(0, start)] if start else []
    hits: dict[str, Hit] = {}

    def take(name: str, hit: Optional[Hit]) -> None:
        if hit is not None:
            hits[name] = hit
            consumed.append((hit.start, hit.end))

    take("strength", find_strength(text, consumed))
    take("pattern", find_pattern(text, consumed))
    take("duration", find_duration(text, consumed))
    glued_dose, glued_freqs, glued_instrs = find_glued(text, consumed, start)
    consumed.extend((h.start, h.end) for h in glued_freqs + glued_instrs)
    take("dosage", glued_dose or find_dose(text, consumed))
    abbreviations = sorted(glued_freqs + find_abbreviations(text, consumed), key=lambda h: h.start)
    consumed.extend((h.start, h.end) for h in abbreviations)
    instructions = sorted(glued_instrs + find_instructions(text, consumed), key=lambda h: h.start)
    consumed.extend((h.start, h.end) for h in instructions)
    take("route", find_route(text, consumed))
    take("quantity", find_quantity(text, consumed))
    return ExtractedFields(hits, consumed, abbreviations, instructions)


def _leftover_letters(text: str, consumed: list[tuple[int, int]]) -> str:
    chars = [c for i, c in enumerate(text) if not any(s <= i < e for s, e in consumed)]
    return re.sub(r"[^A-Za-z]", "", "".join(chars))


def has_medication_signal(text: str) -> bool:
    ex = extract_fields(text)
    return bool(ex.hits.get("strength") or ex.hits.get("pattern") or ex.abbreviations or ex.hits.get("duration"))


def is_unlabelled_medication_row(text: str) -> bool:
    """Recognise prescription table rows without a Tab/Cap prefix or list number.

    Require a medicine-name prefix before at least one parsed clinical field.
    Common patient/header/advice rows are excluded so arbitrary text is not
    promoted to a medication record.
    """
    if START_RE.match(text) or NUMBERED_RE.match(text) or END_RE.match(text):
        return False

    if re.match(
        r"^\s*(?:patient|age|gender|sex|date|dt\.?|symptoms?|diagnosis|"
        r"clinical\s+notes?|instructions?|advice|follow[ -]?up|review|"
        r"doctor|dr\.?|registration|signature|medicine|medicines|dosage|"
        r"frequency|duration|quantity|route)\b",
        text,
        re.I,
    ):
        return False

    extracted = extract_fields(text)
    if not (
        extracted.hits.get("strength")
        or extracted.hits.get("pattern")
        or extracted.abbreviations
        or extracted.hits.get("duration")
    ):
        return False

    field_starts = [hit.start for hit in extracted.hits.values()]
    field_starts.extend(hit.start for hit in extracted.abbreviations)
    field_starts.extend(hit.start for hit in extracted.instructions)
    if not field_starts:
        return False

    name_prefix = text[: min(field_starts)].strip(" \t:.,;|-•")
    return bool(re.search(r"[A-Za-z]{3,}", name_prefix))


def is_continuation(text: str) -> bool:
    """A row holding only dose/frequency/duration/timing info for the medication above."""
    if START_RE.match(text) or END_RE.match(text) or NUMBERED_RE.match(text):
        return False
    ex = extract_fields(text)
    if not (ex.hits or ex.abbreviations or ex.instructions):
        return False
    leftover = _leftover_letters(text, ex.consumed)
    return len(leftover) <= 3  # e.g. "x", or stray brackets


# --------------------------------------------------------------------------
# Segmentation into medications
# --------------------------------------------------------------------------


def segment_medications(rows: list[Row]) -> list[list[Row]]:
    has_rx = any(RX_RE.match(r.text) for r in rows)
    in_rx = not has_rx
    groups: list[list[Row]] = []
    current: Optional[list[Row]] = None
    for row in rows:
        text = row.text
        if RX_RE.match(text) and not START_RE.match(text):
            in_rx = True
            if not re.sub(r"[\W_]", "", RX_RE.sub("", text, count=1)):  # "Rx", "Rx:", OCR "Rx$"
                continue
        if END_RE.match(text):
            if current:
                groups.append(current)
                current = None
            in_rx = False
            continue
        starts = (
            bool(START_RE.match(text))
            or (in_rx and bool(NUMBERED_RE.match(text)) and has_medication_signal(text))
            or (in_rx and is_unlabelled_medication_row(text))
        )
        if starts:
            if current:
                groups.append(current)
            current = [row]
            in_rx = in_rx or not has_rx
            continue
        if current and current[-1].page == row.page and is_continuation(text):
            current.append(row)
            continue
        if current:
            groups.append(current)
            current = None
    if current:
        groups.append(current)
    return groups


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------


@dataclass
class PrescriptionParse:
    prescriber: NamedField
    clinic: NamedField
    document_date: DateField
    patient_details: Optional[dict[str, NamedField]]
    medications: list[Medication]
    flags: list[str]
    field_confidences: list[float]



_PATIENT_NAME_LABEL = re.compile(r"\b(?:patient\s+name|name\s+of\s+patient)\b", re.I)
_PATIENT_ID_LABEL = re.compile(r"\b(?:patient\s*(?:id|no\.?|number)|uhid|mrn)\b", re.I)
_PATIENT_AGE_LABEL = re.compile(r"\b(?:age\s*/?\s*gender|age\s+and\s+gender|age)\b", re.I)
_PATIENT_AGE_GENDER = re.compile(
    r"(?P<age>\d{1,3}\s*(?:years?|yrs?|y/o|yo))"
    r"(?:\s*[/|,;-]\s*(?P<gender>male|female|other|non[- ]?binary|m|f))?",
    re.I,
)
_PATIENT_DATE_TAIL = re.compile(
    r"\s+(?:\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\.?[,]?\s+\d{2,4}|"
    r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{1,2}-\d{1,2})\b.*$",
    re.I,
)
_PATIENT_NONVALUES = re.compile(
    r"^(?:date|doctor|dr\.?|registration(?:\s+no\.?)?|patient\s+id|age|gender|sex|name)\.?$",
    re.I,
)


def _patient_named_field(row: Row, value: str, threshold: float) -> Optional[NamedField]:
    value = re.sub(r"\s+", " ", value).strip(" :|,;.-\t")
    if not value:
        return None
    start = row.text.find(value)
    provenance = row.provenance(start, start + len(value)) if start >= 0 else row.all_provenance()
    confidence = provenance.confidence
    return NamedField(
        name=value,
        confidence=confidence,
        uncertain=confidence is None or confidence < threshold,
        source_box_ids=provenance.box_ids,
    )


def _next_patient_value_row(rows: list[Row], index: int) -> Optional[Row]:
    page = rows[index].page
    for row in rows[index + 1 :]:
        if row.page != page:
            return None
        if row.text.strip():
            return row
    return None


def find_patient_details(rows: list[Row], threshold: float = 0.75) -> Optional[dict[str, NamedField]]:
    """Extract printed patient identity from labelled header rows, never account identity."""
    details: dict[str, NamedField] = {}
    for index, row in enumerate(rows):
        name_label = _PATIENT_NAME_LABEL.search(row.text)
        if name_label and "name" not in details:
            same_row_value = row.text[name_label.end() :].strip(" :|,;.-\t")
            source_row = row
            value = same_row_value
            if not value or _PATIENT_NONVALUES.fullmatch(value):
                source_row = _next_patient_value_row(rows, index)
                value = source_row.text if source_row else ""
            value = _PATIENT_DATE_TAIL.sub("", value).strip()
            value = re.split(r"\s+(?:patient\s+id|age\s*/?\s*gender|doctor|dr\.)\b", value, maxsplit=1, flags=re.I)[0]
            if value and not _PATIENT_NONVALUES.fullmatch(value):
                field_value = _patient_named_field(source_row, value, threshold) if source_row else None
                if field_value:
                    details["name"] = field_value

        id_label = _PATIENT_ID_LABEL.search(row.text)
        if id_label and "patient_id" not in details:
            same_row_value = row.text[id_label.end() :].strip(" :|,;.-\t")
            source_row = row
            value_text = same_row_value
            if not value_text or _PATIENT_NONVALUES.fullmatch(value_text):
                source_row = _next_patient_value_row(rows, index)
                value_text = source_row.text if source_row else ""
            if source_row and value_text and not re.match(r"^(?:dr\.?|doctor)\b", value_text, re.I):
                match = re.match(r"\s*(?P<id>[A-Za-z0-9][A-Za-z0-9._/-]{2,})", value_text)
                if match:
                    field_value = _patient_named_field(source_row, match.group("id"), threshold)
                    if field_value:
                        details["patient_id"] = field_value

        age_label = _PATIENT_AGE_LABEL.search(row.text)
        if age_label and "age" not in details:
            same_row_value = row.text[age_label.end() :].strip(" :|,;.-\t")
            source_row = row
            value_text = same_row_value
            if not value_text or _PATIENT_NONVALUES.fullmatch(value_text):
                source_row = _next_patient_value_row(rows, index)
                value_text = source_row.text if source_row else ""
            match = _PATIENT_AGE_GENDER.search(value_text)
            if match and source_row:
                age_field = _patient_named_field(source_row, match.group("age"), threshold)
                if age_field:
                    details["age"] = age_field
                if match.group("gender"):
                    gender_field = _patient_named_field(source_row, match.group("gender"), threshold)
                    if gender_field:
                        details["gender"] = gender_field

    return details or None


def _field(row: Row, hit: Optional[Hit]) -> tuple[Optional[object], Provenance]:
    if hit is None:
        return None, Provenance(None)
    return hit.value, row.provenance(hit.start, hit.end)


def _fv(value: object, prov: Provenance) -> FieldValue:
    return FieldValue(value, prov.confidence if value not in (None, "") else None, prov.box_ids)


def parse_medication(rows: list[Row], index: int, threshold: float, document_id: Optional[str] = None) -> tuple[Medication, list[str]]:
    row = join_rows(rows)
    text = row.text
    label = f"med-{index}"
    info_flags: list[str] = []

    form: Optional[str] = None
    form_prov = Provenance(None)
    m = START_RE.match(text)
    if m:
        form = canonical_form(m["form"])
        form_prov = row.provenance(*m.span("form"))
        name_start = m.end()
    else:
        n = NUMBERED_RE.match(text)
        name_start = n.end() if n else 0

    ex = extract_fields(text, name_start)
    hits = ex.hits

    # Name: from after the form word to the first recognised field on the first row.
    first_row_end = len(rows[0].text)
    field_starts = [h.start for h in hits.values() if h.start >= name_start]
    field_starts += [h.start for h in ex.abbreviations + ex.instructions if h.start >= name_start]
    name_end = min([first_row_end, *field_starts])
    raw_name = text[name_start:name_end]
    name = re.sub(r"\s+", " ", raw_name).strip(" -,:;.(")
    name_prov = row.provenance(name_start, name_end) if name else Provenance(None)

    strength, strength_prov = _field(row, hits.get("strength"))
    duration, duration_prov = _field(row, hits.get("duration"))
    quantity, quantity_prov = _field(row, hits.get("quantity"))
    dosage, dosage_prov = _field(row, hits.get("dosage"))

    # Frequency: a dose pattern wins; abbreviations fill in or become timing notes.
    frequency: Optional[str] = None
    frequency_prov = Provenance(None)
    per_day: Optional[float] = None
    instructions: list[str] = [h.value for h in ex.instructions]  # type: ignore[misc]
    instruction_provs = [row.provenance(h.start, h.end) for h in ex.instructions]
    pattern = hits.get("pattern")
    item_flags: list[str] = []
    if pattern is not None:
        frequency, frequency_prov = _field(row, pattern)  # type: ignore[assignment]
        values = pattern.extra["values"]
        per_day = float(sum(1 for v in values if v > 0))
        for ab in ex.abbreviations:
            if ab.extra["kind"] == "bedtime":
                instructions.append("at bedtime")
                instruction_provs.append(row.provenance(ab.start, ab.end))
            elif ab.extra["kind"] == "as_needed":
                instructions.append("when required")
                instruction_provs.append(row.provenance(ab.start, ab.end))
            elif ab.extra["per_day"] is not None and ab.extra["per_day"] != per_day:
                item_flags.append(f"conflicting frequency ({frequency} vs {ab.value}) for {label}")
        if dosage is None and form in SOLID_FORMS:
            nonzero = {v for v in values if v > 0}
            if len(nonzero) == 1:
                qty = nonzero.pop()
                dosage = f"{_fmt_qty(qty)} {form}{'s' if qty > 1 else ''}"
                dosage_prov = Provenance.merge(frequency_prov, form_prov)
            elif len(nonzero) > 1:
                item_flags.append(f"dose differs between times of day for {label}; see frequency")
    elif ex.abbreviations:
        main = next((a for a in ex.abbreviations if a.extra["kind"] != "bedtime"), ex.abbreviations[0])
        frequency, frequency_prov = _field(row, main)  # type: ignore[assignment]
        per_day = main.extra["per_day"]
        for ab in ex.abbreviations:
            if ab is main:
                continue
            if ab.extra["kind"] == "bedtime":
                instructions.append("at bedtime")
                instruction_provs.append(row.provenance(ab.start, ab.end))
            elif ab.extra["per_day"] is not None and main.extra["per_day"] is not None and ab.extra["per_day"] != main.extra["per_day"]:
                item_flags.append(f"conflicting frequency ({frequency} vs {ab.value}) for {label}")

    route, route_prov = _field(row, hits.get("route"))
    if route is None and form in FORM_ROUTE:
        route, route_prov = FORM_ROUTE[form], form_prov

    instructions_text = "; ".join(dict.fromkeys(instructions)) or None
    fields = {
        "medicineName": _fv(name or None, name_prov),
        "strength": _fv(strength, strength_prov),
        "dosage": _fv(dosage, dosage_prov),
        "frequency": _fv(frequency, frequency_prov),
        "route": _fv(route, route_prov),
        "duration": _fv(duration, duration_prov),
        "quantity": _fv(quantity, quantity_prov),
        "dosageForm": _fv(form, form_prov),
        "instructions": _fv(instructions_text, Provenance.merge(*instruction_provs)),
    }
    assessment = assess_item(
        label, fields, ["medicineName", "strength", "dosage", "frequency", "duration"], threshold, item_flags
    )

    boxes = [ln.output_box for ln in row.lines]  # input-image pixels
    bbox = [
        round(min(p[0] for b in boxes for p in b), 1),
        round(min(p[1] for b in boxes for p in b), 1),
        round(max(p[0] for b in boxes for p in b), 1),
        round(max(p[1] for b in boxes for p in b), 1),
    ]
    candidates = (
        match_medicine(
            name,
            strength=strength,  # type: ignore[arg-type]
            dosage_form=form,
            ocr_confidence=name_prov.confidence,
            page=row.page,
            bounding_box=bbox,
            document_id=document_id,
        )
        if name
        else []
    )
    if name and not candidates:
        info_flags.append(f"medicineName '{name}' for {label} not found in the medicine list; check the spelling")

    med = Medication(
        id=label,
        medicineName=name or None,
        strength=strength,  # type: ignore[arg-type]
        dosage=dosage,  # type: ignore[arg-type]
        frequency=frequency,
        route=route,  # type: ignore[arg-type]
        duration=duration,  # type: ignore[arg-type]
        quantity=quantity,  # type: ignore[arg-type]
        dosageForm=form,
        instructions=instructions_text,
        frequency_per_day=round(per_day, 3) if per_day is not None else None,
        confidence=assessment.confidence,
        uncertain=assessment.uncertain,
        field_confidence=assessment.field_confidence,
        candidates=candidates,
        source_box_ids=sorted(ln.id for ln in row.lines),
        page=row.page,
        bounding_box=bbox,
        source_text=text,
    )
    return med, assessment.flags + info_flags


def parse_prescription(
    lines: list[TextLine], threshold: float = 0.75, document_id: Optional[str] = None
) -> PrescriptionParse:
    rows = group_rows(lines)
    reading_order = [ln for r in rows for ln in r.lines]
    flags: list[str] = []
    confidences: list[float] = []

    def header(label: str, fv: Optional[FieldValue]) -> NamedField:
        fv = fv or FieldValue(None, None)
        uncertain, header_flags = assess_header(label, fv, threshold)
        flags.extend(header_flags)
        if fv.present and fv.confidence is not None:
            confidences.append(fv.confidence)
        return NamedField(name=fv.value, confidence=fv.confidence, uncertain=uncertain, source_box_ids=fv.box_ids)

    prescriber = header("prescriber name", find_prescriber(reading_order))
    clinic = header("clinic name", find_named_line(reading_order, CLINIC_RE))

    found = find_document_date(reading_order, [r"\b(date|dt)\b"])
    date_fv = found.field if found else FieldValue(None, None)
    date_uncertain, date_flags = assess_header("prescription date", date_fv, threshold)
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
    patient_details = find_patient_details(rows, threshold)

    medications: list[Medication] = []
    for i, group in enumerate(segment_medications(rows), start=1):
        med, med_flags = parse_medication(group, i, threshold, document_id)
        medications.append(med)
        flags.extend(med_flags)
        confidences.extend(med.field_confidence.values())
    if not medications:
        flags.append("no medications found")

    return PrescriptionParse(prescriber, clinic, document_date, patient_details, medications, flags, confidences)
