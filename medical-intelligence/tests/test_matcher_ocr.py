"""Tests for RapidFuzz OCR candidate matching and safety invariants."""

from app.medicines.matcher import match_ocr_medicine
from app.schemas.common import MatchStatus, VerificationStatus
from app.schemas.medicines import OCRMatchRequest


def test_ocr_match_handles_typos_and_ocr_errors_never_auto_confirms(services):
    req = OCRMatchRequest(
        medicine_name="Tab. Paracetam0l",
        strength="650 mg",
        dosage_form="tab",
        ocr_confidence=0.92,
        document_id="doc_ocr_01",
        page=1,
        bounding_box=[100, 200, 420, 260],
    )
    res = services.matcher.match_ocr_candidate(req)
    assert res.auto_confirmed is False
    assert res.requires_human_verification is True
    assert res.verification_status == VerificationStatus.PENDING
    assert res.candidates
    top = res.candidates[0]
    assert top.generic_name == "Paracetamol"
    assert top.strength == "650 mg"
    assert top.explanation.strength_matched is True
    assert top.explanation.dosage_form_matched is True
    assert top.verification_status == VerificationStatus.PENDING


def test_ocr_match_flags_brand_spelling_mistake(services):
    res = services.matcher.search_fuzzy("Augmentn 625", strength="500/125 mg", dosage_form="tablet")
    assert res.auto_confirmed is False
    assert res.candidates
    assert res.candidates[0].medicine_id == "MED-0010"
    assert res.candidates[0].explanation.matched_field == "brand_name"


def test_ocr_match_flags_low_confidence_as_ambiguous(services):
    res = match_ocr_medicine(
        "Montair 10",
        strength="10 mg",
        ocr_confidence=0.55,
        document_id="doc_blur_01",
        catalogue=services.catalogue,
    )
    assert res.match_status == MatchStatus.AMBIGUOUS
    assert res.is_ambiguous is True
    assert res.auto_confirmed is False


def test_ocr_match_ambiguous_without_strength(services):
    res = services.matcher.search_fuzzy("Atorvastatin")
    assert res.candidates
    # Both 10 mg and 20 mg exist -> should be flagged ambiguous
    assert res.match_status == MatchStatus.AMBIGUOUS
    assert res.is_ambiguous is True
    assert len(res.candidates) >= 2


def test_ocr_match_unmatched_gibberish(services):
    res = services.matcher.search_fuzzy("Xqzvkwplm 42 mg")
    assert res.match_status == MatchStatus.UNMATCHED
    assert res.candidates == []
    assert res.auto_confirmed is False
