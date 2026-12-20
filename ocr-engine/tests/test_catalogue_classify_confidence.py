"""Candidate matching, document classification and confidence scoring."""
import httpx
import pytest

from app.catalogue import load_catalogue, match_local, match_medicine
from app.catalogue import matcher as matcher_module
from app.confidence import FieldValue, assess_item, document_confidence
from app.parsers.classify import classify, detect_document_type, normalise_document_type

# ---------------------------------------------------------------- catalogue


def test_seed_catalogue_size_and_shape():
    entries = load_catalogue()
    assert 45 <= len(entries) <= 60
    assert all(e.ingredients and e.terms for e in entries)


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Paracetamol", "Paracetamol"),
        ("Paracetam0l", "Paracetamol"),  # OCR read o as 0
        ("Paracetarnol", "Paracetamol"),  # OCR read m as rn
        ("Dolo 650", "Paracetamol"),
        ("Augmentn 625", "Amoxicillin + Clavulanic Acid"),
        ("Pan 40", "Pantoprazole"),
        ("Pan-D", "Pantoprazole + Domperidone"),
        ("Azithral 500", "Azithromycin"),
        ("Tab. Metformin 500 mg", "Metformin"),
        ("Combiflam", "Ibuprofen + Paracetamol"),
    ],
)
def test_match_medicine_finds_the_right_entry(query, expected):
    candidates = match_medicine(query)
    assert candidates, query
    assert candidates[0].name == expected


def test_match_returns_at_most_three_sorted_candidates():
    candidates = match_medicine("Montair")
    assert 1 <= len(candidates) <= 3
    assert [c.score for c in candidates] == sorted((c.score for c in candidates), reverse=True)
    assert candidates[0].ingredients == ["montelukast"]


def test_gibberish_has_no_candidates():
    assert match_local("Xqzvkwplm") == []
    assert match_medicine("") == []


def test_medical_intelligence_matcher_and_fallback(monkeypatch):
    """With OCR_MEDICINE_MATCHER=medical_intelligence, candidates come from Person 04's
    POST /api/v1/medicines/match-ocr; if it fails, the local list is used."""
    monkeypatch.setenv("OCR_MEDICINE_MATCHER", "medical_intelligence")
    sent = {}

    def fake_post(url, json, timeout):
        sent["url"], sent["json"] = url, json
        body = {
            "candidates": [
                {
                    "medicine_id": "MED-0002",
                    "generic_name": "Paracetamol",
                    "active_ingredients": [{"ingredient_id": "ING-PARACETAMOL", "name": "Paracetamol"}],
                    "strength": "500 mg",
                    "dosage_form": "tablet",
                    "similarity_score": 99.0,
                    "explanation": {"matched_term": "Paracetamol"},
                }
            ]
        }
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(matcher_module.httpx, "post", fake_post)
    cands = match_medicine("Paracetamol", "500 mg", "tablet", ocr_confidence=0.9, page=1, bounding_box=[1, 2, 3, 4])
    assert sent["url"].endswith("/api/v1/medicines/match-ocr")
    assert sent["json"]["medicine_name"] == "Paracetamol" and sent["json"]["bounding_box"] == [1, 2, 3, 4]
    assert cands[0].medicine_id == "MED-0002" and cands[0].source == "medical_intelligence"
    assert cands[0].ingredients == ["paracetamol"]

    def broken_post(*args, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(matcher_module.httpx, "post", broken_post)
    fallback = match_medicine("Paracetamol")
    assert fallback[0].source == "seed_catalogue"


# ---------------------------------------------------------------- classification


@pytest.mark.parametrize(
    "value, expected",
    [
        ("prescription", "prescription"),
        ("Prescription", "prescription"),  # frontend label
        ("lab_report", "lab_report"),
        ("Lab report", "lab_report"),  # frontend label
        ("lab-report", "lab_report"),
        ("general", None),  # backend default -> detect
        ("Other", None),
        ("Discharge summary", None),
        (None, None),
    ],
)
def test_normalise_document_type(value, expected):
    assert normalise_document_type(value) == expected


def test_detect_document_type():
    assert detect_document_type("Rx\nTab Paracetamol 500 mg 1-0-1 x 5 days") == "prescription"
    assert detect_document_type("Test Name Result Unit Reference Range\nHbA1c 5.6 % 4.0-5.6\nLaboratory") == "lab_report"
    assert detect_document_type("Hello world") == "other"


def test_caller_type_wins_over_keywords():
    assert classify("lab_report", "Rx Tab Paracetamol 1-0-1 x 5 days") == ("lab_report", "caller")
    assert classify("general", "Rx Tab Paracetamol 1-0-1 x 5 days") == ("prescription", "detected")


# ---------------------------------------------------------------- confidence


def test_assess_item_rules():
    fields = {
        "medicineName": FieldValue("Paracetamol", 0.97, [1]),
        "strength": FieldValue("500 mg", 0.70, [1]),
        "dosage": FieldValue(None, None),
    }
    a = assess_item("med-1", fields, ["medicineName", "strength", "dosage"], 0.75)
    assert a.uncertain is True
    assert a.field_confidence == {"medicineName": 0.97, "strength": 0.7}
    assert a.confidence == pytest.approx(0.835)
    assert "dosage missing for med-1" in a.flags
    assert "strength low confidence (0.70) for med-1" in a.flags


def test_assess_item_certain_when_complete_and_confident():
    fields = {"testName": FieldValue("HbA1c", 0.99), "result": FieldValue("5.6", 0.98)}
    a = assess_item("lab-1", fields, ["testName", "result"], 0.75)
    assert a.uncertain is False and a.flags == []


def test_document_confidence_is_mean_of_fields():
    assert document_confidence([0.9, 0.8, None, 1.0]) == pytest.approx(0.9)
    assert document_confidence([]) == 0.0
