"""Tests for medicine catalogue integrity, search, and ingredient normalisation."""

import json
from pathlib import Path

from app.config import get_settings
from app.medicines.normaliser import (
    compare_strengths,
    extract_strength_components,
    normalise_dosage_form,
    normalise_text,
)


def test_dataset_cross_reference_integrity(services):
    """Every medicine/ingredient/interaction/allergy source_id and ingredient_id must exist."""
    cat = services.catalogue
    assert len(cat.items) >= 30
    assert len(cat.ingredients) >= 25
    assert len(cat.sources) >= 5

    for med in cat.items:
        assert med.source_id in cat.sources, f"Missing source {med.source_id} on {med.medicine_id}"
        assert med.active_ingredients, f"Medicine {med.medicine_id} has no active ingredients"
        for mi in med.active_ingredients:
            assert mi.ingredient_id in cat.ingredients, f"Unknown ingredient {mi.ingredient_id}"

    data_dir: Path = get_settings().data_path
    with (data_dir / "drug_interactions.json").open("r", encoding="utf-8") as f:
        interactions = json.load(f)["interactions"]
    for inter in interactions:
        assert inter["ingredient_a_id"] in cat.ingredients
        assert inter["ingredient_b_id"] in cat.ingredients
        assert inter["source_id"] in cat.sources
        assert inter["severity"] in {"HIGH", "MODERATE", "INFO"}


def test_catalogue_search_generic_brand_and_synonym(services):
    cat = services.catalogue
    by_generic = cat.search("Paracetamol")
    assert any(m.medicine_id == "MED-0001" for m in by_generic)

    by_brand = cat.search("Dolo 650")
    assert by_brand[0].medicine_id == "MED-0001"

    by_synonym = cat.search("acetaminophen")
    assert any(m.medicine_id == "MED-0001" for m in by_synonym)

    combos = cat.search("", combination_only=True, limit=50)
    assert all(m.is_combination for m in combos)
    assert len(combos) >= 5

    inhalers = cat.search("budesonide", dosage_form="inhaler")
    assert len(inhalers) >= 1
    assert all(m.dosage_form == "inhaler" for m in inhalers)


def test_normalisation_helpers():
    assert normalise_text("Tab. Dolo-650 mg (?)") == "dolo 650 mg"
    assert normalise_dosage_form("Tabs.") == "tablet"
    assert normalise_dosage_form("Cap") == "capsule"
    assert normalise_dosage_form("MDI") == "inhaler"
    assert extract_strength_components("200 mcg / 6 mcg") == [(200.0, "mcg"), (6.0, "mcg")]
    assert extract_strength_components("60,000 IU") == [(60000.0, "iu")]
    assert compare_strengths("650mg", "650 mg") is True
    assert compare_strengths("500 mg", "650 mg") is False
    assert compare_strengths(None, "650 mg") is None


def test_ingredient_normaliser_brands_combinations_and_unverified(services):
    norm = services.normaliser

    # Brand alias -> canonical ingredient ID
    res_dolo = norm.normalise_medicine(medicine_name="Dolo 650", strength="650 mg", is_verified=True)
    assert res_dolo.resolved is True
    assert [i.ingredient_id for i in res_dolo.active_ingredients] == ["ING-PARACETAMOL"]

    # Combination FDC -> both canonical ingredients
    res_aug = norm.normalise_medicine(medicine_name="Augmentin 625 Duo", is_verified=True)
    assert res_aug.resolved is True
    assert res_aug.is_combination is True
    assert {i.ingredient_id for i in res_aug.active_ingredients} == {
        "ING-AMOXICILLIN",
        "ING-CLAVULANIC-ACID",
    }

    # Unverified input must be rejected
    res_unverified = norm.normalise_medicine(medicine_name="Dolo 650", is_verified=False)
    assert res_unverified.resolved is False
    assert res_unverified.resolution_status == "unverified_input_rejected"

    # Unknown drug must NOT fabricate ingredients
    res_unknown = norm.normalise_medicine(medicine_name="Zyxelopine 999", is_verified=True)
    assert res_unknown.resolved is False
    assert res_unknown.active_ingredients == []
