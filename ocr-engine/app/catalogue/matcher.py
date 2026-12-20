"""Medicine-name candidate matching with RapidFuzz.

``match_medicine(name)`` is the only entry point the pipeline uses, so the seed
list can be swapped for Person 04's catalogue without touching the parsers:

- ``OCR_MEDICINE_MATCHER=local`` (default): ``medicines.json`` next to this file.
- ``OCR_MEDICINE_MATCHER=medical_intelligence``: medical-intelligence's
  ``POST /api/v1/medicines/match-ocr``; falls back to local if it fails.

Candidates are suggestions for the patient to confirm, never a confirmation.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

import httpx
from rapidfuzz import fuzz

from app.config import get_settings
from app.schemas.output import Candidate

logger = logging.getLogger(__name__)

CATALOGUE_PATH = Path(__file__).with_name("medicines.json")
MIN_SCORE = 70.0
MAX_CANDIDATES = 3

_FORM_WORDS = re.compile(
    r"^(tab(let)?s?|cap(sule)?s?|syp|syr(up)?|susp(ension)?|inj(ection)?|oint(ment)?|cream|gel|drops?|inh(aler)?)\b\.?\s*",
    re.I,
)
_STRENGTH = re.compile(r"\d+(?:\.\d+)?\s*(mg|mcg|µg|ug|g|gm|ml|iu|%|k)\b", re.I)


@dataclass(frozen=True)
class CatalogueEntry:
    name: str
    ingredients: tuple[str, ...]
    terms: tuple[str, ...]  # generic name + brand names


def normalise(text: str) -> str:
    """Lowercase, drop form words and punctuation, undo common OCR digit/letter swaps."""
    text = _FORM_WORDS.sub("", text.strip())
    text = text.lower().replace("&", "+")
    text = re.sub(r"[^a-z0-9+/\- ]", " ", text)
    tokens = []
    for tok in text.split():
        letters = sum(c.isalpha() for c in tok)
        if letters and letters / len(tok) >= 0.6:  # mostly letters: 0->o, 1->l
            tok = tok.replace("0", "o").replace("1", "l")
        tokens.append(tok)
    return " ".join(tokens)


def _name_only(text: str) -> str:
    """Normalised text without strengths or bare numbers ("dolo 650" -> "dolo")."""
    text = _STRENGTH.sub(" ", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", " ", text)
    return " ".join(text.split())


@lru_cache
def load_catalogue(path: str = str(CATALOGUE_PATH)) -> tuple[CatalogueEntry, ...]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return tuple(
        CatalogueEntry(
            name=m["name"],
            ingredients=tuple(i.lower() for i in m.get("ingredients", [])),
            terms=tuple([m["name"], *m.get("brands", [])]),
        )
        for m in data["medicines"]
    )


def _score(query: str, term: str) -> float:
    q_full, t_full = normalise(query), normalise(term)
    q_name, t_name = _name_only(q_full), _name_only(t_full)
    scores = [fuzz.ratio(q_full, t_full), fuzz.token_sort_ratio(q_full, t_full)]
    if q_name and t_name:
        scores.append(fuzz.ratio(q_name, t_name))
    return max(scores)


def match_local(name: str, limit: int = MAX_CANDIDATES) -> list[Candidate]:
    if not name or not normalise(name):
        return []
    best: dict[str, Candidate] = {}
    for entry in load_catalogue():
        for term in entry.terms:
            score = round(_score(name, term), 1)
            if score < MIN_SCORE:
                continue
            current = best.get(entry.name)
            if current is None or score > current.score:
                best[entry.name] = Candidate(
                    name=entry.name, ingredients=list(entry.ingredients), score=score, matched_on=term
                )
    return sorted(best.values(), key=lambda c: (-c.score, c.name))[:limit]


def match_medical_intelligence(
    name: str,
    strength: Optional[str],
    dosage_form: Optional[str],
    ocr_confidence: Optional[float],
    page: Optional[int],
    bounding_box: Optional[list[float]],
    document_id: Optional[str],
    limit: int = MAX_CANDIDATES,
) -> list[Candidate]:
    """Ask medical-intelligence (Person 04) for candidates. Raises on any failure."""
    settings = get_settings()
    payload = {
        "medicine_name": name[:255],
        "strength": strength,
        "dosage_form": dosage_form,
        "ocr_confidence": ocr_confidence,
        "document_id": document_id,
        "page": page,
        "bounding_box": bounding_box,
        "max_candidates": limit,
    }
    url = settings.medical_intelligence_url.rstrip("/") + "/api/v1/medicines/match-ocr"
    response = httpx.post(url, json=payload, timeout=settings.medical_intelligence_timeout)
    response.raise_for_status()
    body = response.json()
    candidates = []
    for c in body.get("candidates", [])[:limit]:
        candidates.append(
            Candidate(
                name=c["generic_name"],
                ingredients=[i["name"].lower() for i in c.get("active_ingredients", [])],
                score=round(float(c["similarity_score"]), 1),
                matched_on=(c.get("explanation") or {}).get("matched_term"),
                medicine_id=c.get("medicine_id"),
                strength=c.get("strength"),
                dosage_form=c.get("dosage_form"),
                source="medical_intelligence",
            )
        )
    return candidates


def match_medicine(
    name: str,
    strength: Optional[str] = None,
    dosage_form: Optional[str] = None,
    *,
    ocr_confidence: Optional[float] = None,
    page: Optional[int] = None,
    bounding_box: Optional[list[float]] = None,
    document_id: Optional[str] = None,
) -> list[Candidate]:
    """Up to 3 catalogue candidates for an OCR'd medicine name, best first."""
    if not name:
        return []
    if get_settings().medicine_matcher == "medical_intelligence":
        try:
            return match_medical_intelligence(
                name, strength, dosage_form, ocr_confidence, page, bounding_box, document_id
            )
        except Exception as exc:  # unreachable, timeout, bad response: never fail the OCR
            logger.warning("medical-intelligence matcher unavailable (%s); using local seed list", exc)
    return match_local(name)
