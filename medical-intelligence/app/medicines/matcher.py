"""RapidFuzz-based fuzzy medicine search & OCR candidate matcher (Person 03 interface)."""

from __future__ import annotations

from typing import Optional

from rapidfuzz import fuzz

from app.config import get_settings
from app.logging_config import get_logger
from app.medicines.catalogue import MedicineCatalogue
from app.medicines.normaliser import (
    compare_strengths,
    extract_strength_components,
    normalise_dosage_form,
    normalise_ocr_confusables,
    normalise_text,
    strip_embedded_strength,
)
from app.schemas.common import MatchStatus, VerificationStatus
from app.schemas.medicines import (
    MatchExplanation,
    MedicineCatalogueItem,
    MedicineMatchCandidate,
    OCRMatchRequest,
    OCRMatchResponse,
)

logger = get_logger("medicines.matcher")

STRENGTH_MATCH_BONUS = 7.0
STRENGTH_MISMATCH_PENALTY = 9.0
FORM_MATCH_BONUS = 4.0
FORM_MISMATCH_PENALTY = 5.0


class MedicineMatcher:
    """
    Ranks medicine catalogue candidates for messy queries and OCR output.

    Strict safety rule:
    Every returned candidate retains `verification_status='pending'` and
    `auto_confirmed=False`. Human verification is mandatory before confirmation.
    """

    def __init__(
        self,
        catalogue: MedicineCatalogue,
        *,
        high_confidence_threshold: Optional[float] = None,
        candidate_threshold: Optional[float] = None,
        ambiguity_margin: Optional[float] = None,
        max_candidates: Optional[int] = None,
    ) -> None:
        settings = get_settings()
        self.catalogue = catalogue
        self.high_confidence_threshold = (
            high_confidence_threshold
            if high_confidence_threshold is not None
            else settings.MATCH_HIGH_CONFIDENCE_THRESHOLD
        )
        self.candidate_threshold = (
            candidate_threshold
            if candidate_threshold is not None
            else settings.MATCH_CANDIDATE_THRESHOLD
        )
        self.ambiguity_margin = (
            ambiguity_margin
            if ambiguity_margin is not None
            else settings.MATCH_AMBIGUITY_MARGIN
        )
        self.max_candidates = max_candidates if max_candidates is not None else settings.MATCH_MAX_CANDIDATES

    def match_ocr_candidate(self, request: OCRMatchRequest) -> OCRMatchResponse:
        """
        Primary reusable contract for Person 03 (OCR Engine).
        Returns ranked candidates with scores, explanations, ingredients, and pending status.
        """
        raw_name = request.medicine_name.strip()
        norm_query = normalise_text(raw_name)
        name_only_query = strip_embedded_strength(raw_name) or norm_query
        ocr_query = normalise_ocr_confusables(name_only_query)

        # Combine explicit strength field with any strength embedded in medicine_name
        strength_hint = request.strength
        if not extract_strength_components(strength_hint):
            strength_hint = raw_name if extract_strength_components(raw_name) else None

        norm_form = normalise_dosage_form(request.dosage_form)
        limit = request.max_candidates or self.max_candidates

        scored: list[MedicineMatchCandidate] = []
        for item in self.catalogue.items:
            candidate = self._score_item(
                item=item,
                norm_query=norm_query,
                name_only_query=name_only_query,
                ocr_query=ocr_query,
                strength_hint=strength_hint,
                norm_form=norm_form,
                ocr_confidence=request.ocr_confidence,
            )
            if candidate.similarity_score >= self.candidate_threshold:
                scored.append(candidate)

        scored.sort(
            key=lambda c: (
                c.similarity_score,
                c.explanation.strength_matched is True,
                c.explanation.dosage_form_matched is True,
                c.explanation.name_score,
            ),
            reverse=True,
        )
        top_candidates = scored[:limit]

        match_status, is_ambiguous, message = self._classify_match(
            top_candidates,
            ocr_confidence=request.ocr_confidence,
            strength_hint=strength_hint,
        )

        logger.info(
            "OCR match evaluated: status=%s candidates=%d ambiguous=%s doc=%s",
            match_status.value,
            len(top_candidates),
            is_ambiguous,
            request.document_id or "none",
        )

        return OCRMatchResponse(
            query_medicine_name=raw_name,
            normalised_query=norm_query,
            strength_input=request.strength,
            dosage_form_input=request.dosage_form,
            ocr_confidence=request.ocr_confidence,
            document_id=request.document_id,
            page=request.page,
            bounding_box=request.bounding_box,
            match_status=match_status,
            is_ambiguous=is_ambiguous,
            requires_human_verification=True,
            auto_confirmed=False,
            verification_status=VerificationStatus.PENDING,
            candidates=top_candidates,
            message=message,
        )

    def search_fuzzy(
        self,
        query: str,
        *,
        strength: Optional[str] = None,
        dosage_form: Optional[str] = None,
        max_candidates: Optional[int] = None,
    ) -> OCRMatchResponse:
        """Convenience wrapper for general fuzzy medicine search (Person 01 UI)."""
        return self.match_ocr_candidate(
            OCRMatchRequest(
                medicine_name=query,
                strength=strength,
                dosage_form=dosage_form,
                max_candidates=max_candidates,
            )
        )

    def _score_item(
        self,
        *,
        item: MedicineCatalogueItem,
        norm_query: str,
        name_only_query: str,
        ocr_query: str,
        strength_hint: Optional[str],
        norm_form: Optional[str],
        ocr_confidence: Optional[float],
    ) -> MedicineMatchCandidate:
        candidate_fields: list[tuple[str, str]] = [("generic_name", item.generic_name)]
        for brand in item.brand_names:
            candidate_fields.append(("brand_name", brand))

        # Include international ingredient synonyms so "Acetaminophen 500" matches Paracetamol
        for mi in item.active_ingredients:
            ing = self.catalogue.get_ingredient(mi.ingredient_id)
            if ing:
                for syn in ing.international_synonyms:
                    candidate_fields.append(("ingredient_synonym", syn))

        best_score = 0.0
        best_term = item.generic_name
        best_field = "generic_name"
        notes: list[str] = []

        for field_name, term in candidate_fields:
            norm_term = normalise_text(term)
            stripped_term = strip_embedded_strength(term) or norm_term
            ocr_term = normalise_ocr_confusables(stripped_term)

            raw_full = fuzz.ratio(norm_query, norm_term)
            raw_name = fuzz.ratio(name_only_query, stripped_term)
            wratio = fuzz.WRatio(name_only_query, stripped_term)
            token_set = fuzz.token_set_ratio(name_only_query, stripped_term)
            ocr_ratio = fuzz.ratio(ocr_query, ocr_term)

            # Avoid overly permissive token_set inflation on unrelated combination drugs
            if "+" in norm_term and "+" not in norm_query and len(name_only_query.split()) == 1:
                if field_name == "generic_name":
                    token_set *= 0.85

            # Strong hybrid blending favours exact/near-exact spelling & OCR recovery
            score = max(
                raw_full,
                raw_name,
                0.55 * raw_name + 0.45 * wratio,
                0.50 * ocr_ratio + 0.50 * raw_name,
                0.60 * token_set + 0.40 * raw_name,
            )

            # Small bonus when an exact alias matches verbatim
            if norm_query == norm_term or name_only_query == stripped_term:
                score = max(score, 98.0)

            if score > best_score:
                best_score = score
                best_term = term
                best_field = field_name

        # Strength adjustment
        strength_matched = compare_strengths(strength_hint, item.strength)
        strength_delta = 0.0
        if strength_matched is True:
            strength_delta = STRENGTH_MATCH_BONUS
            notes.append(f"Strength '{item.strength}' matches input.")
        elif strength_matched is False:
            strength_delta = -STRENGTH_MISMATCH_PENALTY
            notes.append(f"Strength mismatch: input '{strength_hint}' vs catalogue '{item.strength}'.")

        # Dosage form adjustment
        dosage_form_matched: Optional[bool] = None
        form_delta = 0.0
        if norm_form:
            cand_form = normalise_dosage_form(item.dosage_form)
            if cand_form == norm_form:
                dosage_form_matched = True
                form_delta = FORM_MATCH_BONUS
                notes.append(f"Dosage form '{item.dosage_form}' matches input.")
            else:
                dosage_form_matched = False
                form_delta = -FORM_MISMATCH_PENALTY
                notes.append(f"Dosage form mismatch: input '{norm_form}' vs catalogue '{cand_form}'.")

        if best_field == "brand_name":
            notes.append(f"Matched documented brand alias '{best_term}'.")
        elif best_field == "ingredient_synonym":
            notes.append(f"Matched international ingredient synonym '{best_term}'.")
        else:
            notes.append(f"Matched generic name '{best_term}'.")

        if ocr_confidence is not None and ocr_confidence < 0.75:
            notes.append(
                f"Low OCR confidence ({ocr_confidence:.2f}) — carefully verify against original document."
            )

        final_score = max(0.0, min(100.0, round(best_score + strength_delta + form_delta, 2)))

        explanation = MatchExplanation(
            matched_term=best_term,
            matched_field=best_field,
            name_score=round(min(100.0, best_score), 2),
            strength_bonus_or_penalty=strength_delta,
            dosage_form_bonus_or_penalty=form_delta,
            strength_matched=strength_matched,
            dosage_form_matched=dosage_form_matched,
            algorithm="rapidfuzz_hybrid_ocr_aware",
            notes=notes,
        )

        return MedicineMatchCandidate(
            medicine_id=item.medicine_id,
            generic_name=item.generic_name,
            brand_names=item.brand_names,
            active_ingredients=item.active_ingredients,
            strength=item.strength,
            dosage_form=item.dosage_form,
            is_combination=item.is_combination,
            similarity_score=final_score,
            explanation=explanation,
            source=item.source,
            verification_status=VerificationStatus.PENDING,
        )

    def _classify_match(
        self,
        candidates: list[MedicineMatchCandidate],
        *,
        ocr_confidence: Optional[float],
        strength_hint: Optional[str],
    ) -> tuple[MatchStatus, bool, str]:
        if not candidates:
            return (
                MatchStatus.UNMATCHED,
                False,
                "No candidate met the minimum similarity threshold in the prototype catalogue. "
                "Human review required — medicine NOT auto-confirmed.",
            )

        top = candidates[0]
        if len(candidates) >= 2:
            gap = top.similarity_score - candidates[1].similarity_score
            if gap < self.ambiguity_margin:
                return (
                    MatchStatus.AMBIGUOUS,
                    True,
                    f"Multiple close candidates found within {self.ambiguity_margin:.1f} points "
                    f"({top.generic_name} {top.strength} vs {candidates[1].generic_name} {candidates[1].strength}). "
                    "Human selection is required.",
                )

        if ocr_confidence is not None and ocr_confidence < 0.75:
            return (
                MatchStatus.AMBIGUOUS,
                True,
                f"OCR confidence is low ({ocr_confidence:.2f}). Candidate '{top.generic_name} {top.strength}' "
                "is flagged for careful human verification.",
            )

        if top.similarity_score >= 97.0 and top.explanation.strength_matched is not False:
            return (
                MatchStatus.EXACT,
                False,
                f"Exact reference match found for '{top.generic_name} {top.strength}'. "
                "Status remains PENDING until human confirmation.",
            )

        if top.similarity_score >= self.high_confidence_threshold:
            if not strength_hint:
                return (
                    MatchStatus.STRONG_CANDIDATE,
                    False,
                    f"Strong candidate '{top.generic_name} {top.strength}' found (strength not supplied). "
                    "Human confirmation required.",
                )
            return (
                MatchStatus.STRONG_CANDIDATE,
                False,
                f"Strong candidate '{top.generic_name} {top.strength}' found. "
                "Status remains PENDING until human confirmation.",
            )

        return (
            MatchStatus.AMBIGUOUS,
            True,
            f"Moderate similarity ({top.similarity_score:.1f}) for '{top.generic_name} {top.strength}'. "
            "Human verification is required.",
        )


def match_ocr_medicine(
    medicine_name: str,
    *,
    strength: Optional[str] = None,
    dosage_form: Optional[str] = None,
    ocr_confidence: Optional[float] = None,
    document_id: Optional[str] = None,
    page: Optional[int] = None,
    bounding_box: Optional[list[float]] = None,
    catalogue: Optional[MedicineCatalogue] = None,
) -> OCRMatchResponse:
    """
    Direct Python helper interface for Person 03 (OCR Engine).
    Never auto-confirms candidates.
    """
    cat = catalogue or MedicineCatalogue()
    matcher = MedicineMatcher(cat)
    return matcher.match_ocr_candidate(
        OCRMatchRequest(
            medicine_name=medicine_name,
            strength=strength,
            dosage_form=dosage_form,
            ocr_confidence=ocr_confidence,
            document_id=document_id,
            page=page,
            bounding_box=bounding_box,
        )
    )
