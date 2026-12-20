"""Text, strength, dosage-form, and ingredient normalisation utilities."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Optional

from app.logging_config import get_logger
from app.schemas.medicines import NormalisedMedicineResult

if TYPE_CHECKING:
    from app.medicines.catalogue import MedicineCatalogue

logger = get_logger("medicines.normaliser")

DOSAGE_FORM_SYNONYMS: dict[str, str] = {
    "tab": "tablet",
    "tabs": "tablet",
    "tablet": "tablet",
    "tablets": "tablet",
    "cap": "capsule",
    "caps": "capsule",
    "capsule": "capsule",
    "capsules": "capsule",
    "syp": "suspension",
    "syrup": "suspension",
    "susp": "suspension",
    "suspension": "suspension",
    "liquid": "suspension",
    "inh": "inhaler",
    "inhaler": "inhaler",
    "mdi": "inhaler",
    "rotacap": "inhaler",
    "respule": "inhaler",
    "inj": "injection",
    "injection": "injection",
    "vial": "injection",
    "amp": "injection",
    "ampoule": "injection",
    "sachet": "sachet",
    "powder": "sachet",
    "drop": "drops",
    "drops": "drops",
    "cream": "cream",
    "gel": "gel",
    "ointment": "ointment",
    "oint": "ointment",
}

FORM_PREFIX_RE = re.compile(
    r"^\s*(?:tab(?:let)?s?|cap(?:sule)?s?|syp|syrup|susp(?:ension)?|inj(?:ection)?|inh(?:aler)?|rx)\s*\.?\s+",
    re.IGNORECASE,
)
STRENGTH_PATTERN_RE = re.compile(
    r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(k|mg/5\s*ml|mg|mcg|ug|g|gm|iu|ml|%)?",
    re.IGNORECASE,
)
UNIT_NORMALISATION: dict[str, str] = {
    "ug": "mcg",
    "gm": "g",
    "mg/5 ml": "mg/5ml",
    "mg/5ml": "mg/5ml",
    "mcg": "mcg",
    "mg": "mg",
    "g": "g",
    "iu": "iu",
    "ml": "ml",
    "%": "%",
}


def normalise_text(value: str) -> str:
    """Lowercase, strip prescription prefixes/punctuation, and collapse whitespace."""
    if not value:
        return ""
    cleaned = value.strip()
    cleaned = FORM_PREFIX_RE.sub("", cleaned)
    cleaned = cleaned.replace("+", " + ").replace("/", " / ")
    cleaned = re.sub(r"\(\s*\?\s*\)", " ", cleaned)  # strip uncertain OCR marker (?)
    cleaned = re.sub(r"[^a-zA-Z0-9+/\.\s-]", " ", cleaned)
    cleaned = cleaned.replace("-", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned


def normalise_ocr_confusables(value: str) -> str:
    """
    Create an OCR-tolerant variant of a medicine string by mapping common glyph
    confusions inside alphabetic tokens (e.g. '0'->'o', '1'->'l', '|'->'l', 'rn'->'m').
    Numbers representing strengths (e.g. '650', '500') are preserved separately.
    """
    text = normalise_text(value)
    text = text.replace("|", "l")
    tokens: list[str] = []
    for tok in text.split():
        if any(ch.isalpha() for ch in tok) and not re.match(r"^\d+(?:mg|mcg|g|iu|ml|k)$", tok):
            tok = tok.replace("0", "o").replace("1", "l").replace("5", "s").replace("8", "b")
            tok = tok.replace("rn", "m")
        tokens.append(tok)
    return " ".join(tokens)


def normalise_dosage_form(dosage_form: Optional[str]) -> Optional[str]:
    """Map abbreviated dosage forms (e.g., 'Tab.', 'Cap') to canonical lowercase forms."""
    if not dosage_form:
        return None
    key = re.sub(r"[^a-zA-Z]", "", dosage_form).lower()
    if not key:
        return None
    return DOSAGE_FORM_SYNONYMS.get(key, key)


def extract_strength_components(text: Optional[str]) -> list[tuple[float, str]]:
    """
    Extract normalised (numeric_value, unit) pairs from strength strings such as:
    - '650 mg' -> [(650.0, 'mg')]
    - '200 mcg / 6 mcg' -> [(200.0, 'mcg'), (6.0, 'mcg')]
    - '60,000 IU' -> [(60000.0, 'iu')]
    - '60K' -> [(60000.0, '')]
    - '500/125 mg' -> [(500.0, 'mg'), (125.0, 'mg')]
    """
    if not text:
        return []
    cleaned = text.replace("(?)", " ").strip()
    matches = STRENGTH_PATTERN_RE.findall(cleaned)
    parsed: list[tuple[float, str]] = []
    for raw_num, raw_unit in matches:
        num = float(raw_num.replace(",", ""))
        unit_raw = re.sub(r"\s+", " ", raw_unit).strip().lower()
        if unit_raw == "k":
            num *= 1000.0
            unit = ""
        else:
            unit = UNIT_NORMALISATION.get(unit_raw, unit_raw)
        parsed.append((num, unit))

    # Propagate trailing unit to preceding unitless numbers (e.g. "500 / 125 mg")
    if parsed:
        last_known_unit = ""
        for idx in range(len(parsed) - 1, -1, -1):
            val, unit = parsed[idx]
            if unit:
                last_known_unit = unit
            elif last_known_unit and val < 10000:
                parsed[idx] = (val, last_known_unit)
    return parsed


def compare_strengths(query_strength: Optional[str], candidate_strength: str) -> Optional[bool]:
    """
    Compare parsed strength strings.
    Returns:
      - True if all numeric values match (and units match when supplied)
      - False if both contain numeric strengths and they clearly disagree
      - None if query_strength is missing or has no parseable number
    """
    q_parts = extract_strength_components(query_strength)
    if not q_parts:
        return None
    c_parts = extract_strength_components(candidate_strength)
    if not c_parts:
        return None

    # Compare exact multiset of numeric values (with unit compatibility)
    q_nums = sorted(v for v, _ in q_parts)
    c_nums = sorted(v for v, _ in c_parts)
    if q_nums != c_nums:
        # Handle single-value query against combination medicine (partial match = False for strict strength)
        return False

    q_by_val = {v: u for v, u in q_parts}
    for v, cu in c_parts:
        qu = q_by_val.get(v, "")
        if qu and cu and qu != cu:
            return False
    return True


def strip_embedded_strength(text: str) -> str:
    """Remove trailing/embedded strength expressions like '650 mg' or '60K' for clean name matching."""
    cleaned = normalise_text(text)
    cleaned = re.sub(
        r"\b\d+(?:,\d{3})*(?:\.\d+)?\s*(?:mg/5\s*ml|mg|mcg|ug|gm|g|iu|ml|%|k)?\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s*/\s*", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


class IngredientNormaliser:
    """Maps confirmed medicines (by ID, generic name, or brand alias) to canonical ingredients."""

    def __init__(self, catalogue: MedicineCatalogue) -> None:
        self.catalogue = catalogue

    def normalise_medicine(
        self,
        *,
        medicine_id: Optional[str] = None,
        medicine_name: Optional[str] = None,
        strength: Optional[str] = None,
        dosage_form: Optional[str] = None,
        is_verified: bool = True,
    ) -> NormalisedMedicineResult:
        """
        Resolve a confirmed medicine to its canonical active ingredients and IDs.
        Never fabricates ingredients for unknown or unverified entries.
        """
        if not is_verified:
            return NormalisedMedicineResult(
                input_medicine_name=medicine_name,
                matched_medicine_id=medicine_id,
                resolved=False,
                resolution_status="unverified_input_rejected",
                notes=["Only human-verified medicines may enter ingredient normalisation."],
            )

        # 1. Exact medicine_id lookup
        if medicine_id:
            item = self.catalogue.get_by_id(medicine_id)
            if item:
                return self._build_resolved_result(item, medicine_name, ["Matched by canonical medicine_id."])

        if not medicine_name or not medicine_name.strip():
            return NormalisedMedicineResult(
                resolved=False,
                resolution_status="missing_identifier_or_name",
                notes=["Neither medicine_id nor medicine_name was provided."],
            )

        # 2. Exact normalised generic/brand alias match (with optional strength/form disambiguation)
        norm_name = normalise_text(medicine_name)
        exact_matches = self.catalogue.find_exact_alias(norm_name)
        if not exact_matches:
            stripped = strip_embedded_strength(medicine_name)
            if stripped:
                exact_matches = self.catalogue.find_exact_alias(stripped)

        if exact_matches:
            chosen = self._disambiguate_exact(exact_matches, strength or medicine_name, dosage_form)
            notes = [f"Matched exact catalogue alias for '{medicine_name}'."]
            if len(exact_matches) > 1:
                notes.append(f"Disambiguated among {len(exact_matches)} strength/form variants.")
            return self._build_resolved_result(chosen, medicine_name, notes)

        # 3. Combination split match (e.g. "Budesonide + Formoterol", "Paracetamol + Caffeine")
        if "+" in norm_name or "/" in norm_name:
            parts = [p.strip() for p in re.split(r"[+/]", norm_name) if p.strip()]
            matched_ings = []
            seen_ids: set[str] = set()
            for part in parts:
                part_clean = strip_embedded_strength(part) or part
                ing = self.catalogue.find_ingredient_by_name(part_clean)
                if ing and ing.ingredient_id not in seen_ids:
                    matched_ings.append(ing)
                    seen_ids.add(ing.ingredient_id)
            if matched_ings:
                # Prefer catalogue combination record if exact ingredient set matches
                ing_id_set = frozenset(i.ingredient_id for i in matched_ings)
                for med in self.catalogue.items:
                    if frozenset(mi.ingredient_id for mi in med.active_ingredients) == ing_id_set:
                        return self._build_resolved_result(
                            med,
                            medicine_name,
                            ["Matched combination medicine by active ingredient set."],
                        )
                return NormalisedMedicineResult(
                    input_medicine_name=medicine_name,
                    canonical_generic_name=" + ".join(i.canonical_name for i in matched_ings),
                    strength=strength,
                    dosage_form=normalise_dosage_form(dosage_form),
                    is_combination=len(matched_ings) > 1,
                    resolved=len(matched_ings) == len(parts),
                    resolution_status="resolved_by_ingredients" if len(matched_ings) == len(parts) else "partial_ingredient_match",
                    active_ingredients=matched_ings,
                    notes=["Resolved directly from documented canonical ingredient names."],
                )

        # 4. Direct single ingredient synonym match (e.g. "Acetaminophen", "Vitamin D3")
        direct_ing = self.catalogue.find_ingredient_by_name(
            strip_embedded_strength(medicine_name) or norm_name
        )
        if direct_ing:
            # Find strength-matching catalogue entry if possible, else return canonical ingredient
            candidates = [
                m
                for m in self.catalogue.items
                if len(m.active_ingredients) == 1
                and m.active_ingredients[0].ingredient_id == direct_ing.ingredient_id
            ]
            if candidates:
                chosen = self._disambiguate_exact(candidates, strength or medicine_name, dosage_form)
                return self._build_resolved_result(
                    chosen,
                    medicine_name,
                    [f"Matched canonical ingredient synonym '{direct_ing.canonical_name}'."],
                )
            return NormalisedMedicineResult(
                input_medicine_name=medicine_name,
                canonical_generic_name=direct_ing.canonical_name,
                strength=strength,
                dosage_form=normalise_dosage_form(dosage_form),
                is_combination=False,
                resolved=True,
                resolution_status="resolved_by_ingredient_synonym",
                active_ingredients=[direct_ing],
                source=direct_ing.source,
                notes=[f"Mapped to documented ingredient {direct_ing.ingredient_id}."],
            )

        logger.info("Unresolved medicine during normalisation: '%s'", medicine_name)
        return NormalisedMedicineResult(
            input_medicine_name=medicine_name,
            strength=strength,
            dosage_form=normalise_dosage_form(dosage_form),
            resolved=False,
            resolution_status="unmatched_reference",
            notes=[
                "Medicine could not be mapped to a documented catalogue entry or active ingredient. "
                "Verify manually; ingredients are NOT inferred."
            ],
        )

    def _disambiguate_exact(
        self,
        matches: list,
        strength_hint: Optional[str],
        dosage_form: Optional[str],
    ):
        if len(matches) == 1:
            return matches[0]
        norm_form = normalise_dosage_form(dosage_form)
        best = matches[0]
        best_rank = -1
        for item in matches:
            rank = 0
            s_cmp = compare_strengths(strength_hint, item.strength)
            if s_cmp is True:
                rank += 2
            if norm_form and normalise_dosage_form(item.dosage_form) == norm_form:
                rank += 1
            if rank > best_rank:
                best_rank = rank
                best = item
        return best

    def _build_resolved_result(
        self,
        item,
        input_name: Optional[str],
        notes: list[str],
    ) -> NormalisedMedicineResult:
        ingredients = [
            ing
            for mi in item.active_ingredients
            if (ing := self.catalogue.get_ingredient(mi.ingredient_id)) is not None
        ]
        return NormalisedMedicineResult(
            input_medicine_name=input_name,
            matched_medicine_id=item.medicine_id,
            canonical_generic_name=item.generic_name,
            strength=item.strength,
            dosage_form=item.dosage_form,
            is_combination=item.is_combination,
            resolved=True,
            resolution_status="resolved_catalogue_match",
            active_ingredients=ingredients,
            ingredient_strengths=item.active_ingredients,
            source=item.source,
            notes=notes,
        )
