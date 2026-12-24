"""Prescription parsing: shorthand, strengths, durations, and never inventing data."""
import pytest

from app.parsers.prescription import (
    canonical_form,
    find_duration,
    find_pattern,
    find_strength,
    parse_prescription,
)
from tests.conftest import make_lines


def meds_of(rows):
    return {m.id: m for m in parse_prescription(make_lines(rows)).medications}


# ---------------------------------------------------------------- frequency


@pytest.mark.parametrize(
    "line, frequency, per_day",
    [
        ("Tab Paracetamol 500 mg 1-0-1 x 5 days", "1-0-1", 2),
        ("Tab Paracetamol 500 mg 1-1-1 x 5 days", "1-1-1", 3),
        ("Tab Paracetamol 500 mg 1 - 0 - 1 x 5 days", "1-0-1", 2),
        ("Tab Paracetamol 500 mg 1-O-l x 5 days", "1-0-1", 2),  # OCR read 0 as O, 1 as l
        ("Tab Paracetamol 500 mg 1-1-1-1 x 5 days", "1-1-1-1", 4),
        ("Tab Paracetamol 500 mg 1 tab OD x 5 days", "OD", 1),
        ("Tab Paracetamol 500 mg 1 tab BD x 5 days", "BD", 2),
        ("Tab Paracetamol 500 mg 1 tab TDS x 5 days", "TDS", 3),
        ("Tab Paracetamol 500 mg 1 tab QID x 5 days", "QID", 4),
        ("Tab Paracetamol 500 mg 1 tab b.d. x 5 days", "BD", 2),
        ("Tab Paracetamol 500 mg 1 tab HS x 5 days", "HS", 1),
        ("Tab Paracetamol 500 mg 1 tab twice daily x 5 days", "twice daily", 2),
        ("Tab Paracetamol 500 mg 1 tab Q6H x 2 days", "Q6H", 4),
    ],
)
def test_frequency_shorthand(line, frequency, per_day):
    med = meds_of([line])["med-1"]
    assert med.frequency == frequency
    assert med.frequency_per_day == pytest.approx(per_day, abs=0.01)


def test_sos_has_no_per_day_count():
    med = meds_of(["Tab Dolo 650 1 tab SOS"])["med-1"]
    assert med.frequency == "SOS"
    assert med.frequency_per_day is None


def test_dose_pattern_with_halves():
    hit = find_pattern("1/2-0-1/2", [])
    assert hit is not None and hit.value == "1/2-0-1/2"
    med = meds_of(["Tab Clonazepam 0.5 mg ½-0-½ x 10 days"])["med-1"]
    assert med.frequency == "1/2-0-1/2"
    assert med.dosage == "1/2 tablet"


def test_dates_are_not_dose_patterns():
    assert find_pattern("Date: 01-12-2026", []) is None


@pytest.mark.parametrize(
    "line, instructions",
    [
        ("Tab Pantoprazole 40 mg 1 tab OD AC x 14 days", "before food"),
        ("Tab Metformin 500 mg 1-0-1 PC x 30 days", "after food"),
        ("Tab Metformin 500 mg 1-0-1 after meals x 30 days", "after meals"),
        ("Tab Atorvastatin 10 mg 0-0-1 HS x 30 days", "at bedtime"),
    ],
)
def test_timing_instructions(line, instructions):
    assert meds_of([line])["med-1"].instructions == instructions


def test_conflicting_frequency_is_flagged():
    result = parse_prescription(make_lines(["Tab Paracetamol 500 mg 1-0-1 TDS x 5 days"]))
    med = result.medications[0]
    assert med.frequency == "1-0-1"
    assert med.uncertain is True
    assert any("conflicting frequency" in f for f in result.flags)


# ---------------------------------------------------------------- strength


@pytest.mark.parametrize(
    "text, strength",
    [
        ("Paracetamol 500mg", "500 mg"),
        ("Paracetamol 500 mg", "500 mg"),
        ("Levothyroxine 50 mcg", "50 mcg"),
        ("Levothyroxine 50 µg", "50 mcg"),
        ("Alprazolam 0.25 mg", "0.25 mg"),
        ("Ambroxol 15 mg/5 ml", "15 mg/5 mL"),
        ("Augmentin 500/125 mg", "500/125 mg"),
        ("Augmentin 500 mg + 125 mg", "500 mg + 125 mg"),
        ("Clobetasol 0.05%", "0.05%"),
        ("Vitamin D3 60,000 IU", "60000 IU"),
    ],
)
def test_strength_parsing(text, strength):
    hit = find_strength(text, [])
    assert hit is not None and hit.value == strength


@pytest.mark.parametrize("text", ["Dolo 650", "Vitamin B12", "x 5 days", "1-0-1", "5 ml"])
def test_not_a_strength(text):
    assert find_strength(text, []) is None


# ---------------------------------------------------------------- duration


@pytest.mark.parametrize(
    "text, duration",
    [
        ("x 5 days", "5 days"),
        ("x5days", "5 days"),  # OCR dropped the spaces
        ("X 5 Days", "5 days"),
        ("× 7 days", "7 days"),
        ("for 2 weeks", "2 weeks"),
        ("x 1 month", "1 month"),
        ("x 10d", "10 days"),
        ("5/7", "5 days"),
        ("2/52", "2 weeks"),
        ("to continue", "to continue"),
    ],
)
def test_duration_parsing(text, duration):
    hit = find_duration(text, [])
    assert hit is not None and hit.value == duration


def test_dates_are_not_durations():
    assert find_duration("01/12/2026", []) is None


# ---------------------------------------------------------------- forms, routes, dosage


@pytest.mark.parametrize(
    "word, form",
    [("Tab", "tablet"), ("Tab.", "tablet"), ("Cap", "capsule"), ("Syp", "syrup"), ("Inj", "injection"), ("Oint", "ointment")],
)
def test_dosage_forms(word, form):
    assert canonical_form(word.rstrip(".")) == form


def test_route_from_form_and_explicit_route():
    meds = meds_of(["Tab Paracetamol 500 mg 1 tab BD x 3 days", "Inj Pantoprazole 40 mg 1 vial IV OD x 3 days"])
    assert meds["med-1"].route == "oral"
    assert meds["med-2"].route == "intravenous"


def test_injection_without_printed_route_stays_null():
    med = meds_of(["Inj Ceftriaxone 1 g OD x 5 days"])["med-1"]
    assert med.route is None


def test_explicit_dose_units():
    meds = meds_of(
        [
            "Syp Ambroxol 15 mg/5 ml 5 ml BD x 5 days",
            "Cap Amoxicillin 500 mg 1 cap TDS x 7 days",
            "Inh Budecort 200 mcg 2 puffs BD x 30 days",
        ]
    )
    assert meds["med-1"].dosage == "5 mL"
    assert meds["med-1"].strength == "15 mg/5 mL"
    assert meds["med-2"].dosage == "1 capsule"
    assert meds["med-3"].dosage == "2 puffs"


# ---------------------------------------------------------------- never invent data


def test_missing_dosage_stays_null_and_uncertain():
    result = parse_prescription(make_lines(["Rx", "1. Tab Pantoprazole 40 mg OD AC x 14 days"]))
    med = result.medications[0]
    assert med.dosage is None
    assert med.uncertain is True
    assert "dosage missing for med-1" in result.flags
    assert med.status == "pending"


def test_brand_number_is_not_turned_into_a_strength():
    result = parse_prescription(make_lines(["Tab Dolo 650 1-0-1 x 3 days"]))
    med = result.medications[0]
    assert med.medicineName == "Dolo 650"
    assert med.strength is None
    assert med.uncertain is True
    assert "strength missing for med-1" in result.flags
    assert med.candidates and med.candidates[0].name == "Paracetamol"  # a suggestion, not a fill-in


def test_unequal_dose_pattern_does_not_invent_a_dosage():
    result = parse_prescription(make_lines(["Tab Insulin-free 500 mg 1-0-2 x 5 days"]))
    med = result.medications[0]
    assert med.dosage is None
    assert med.uncertain is True


def test_syrup_pattern_does_not_invent_a_unit():
    med = meds_of(["Syp Cetirizine 5 mg/5 ml 1-0-1 x 5 days"])["med-1"]
    assert med.dosage is None  # "1" of what? not printed


def test_missing_everything_after_name():
    result = parse_prescription(make_lines(["Tab Dolo 650 SOS"]))
    med = result.medications[0]
    assert (med.strength, med.dosage, med.duration) == (None, None, None)
    for field in ("strength", "dosage", "duration"):
        assert f"{field} missing for med-1" in result.flags


# ---------------------------------------------------------------- document structure


def test_full_prescription(prescription_lines):
    result = parse_prescription(prescription_lines)
    assert result.prescriber.name == "Dr. Ananya Rao"
    assert result.clinic.name == "Sunrise Family Clinic"
    assert result.document_date.value == "2026-12-01"
    assert result.document_date.raw == "01/12/2026"
    meds = result.medications
    assert [m.medicineName for m in meds] == ["Paracetamol", "Amoxicillin", "Pantoprazole"]
    para = meds[0]
    assert (para.strength, para.dosage, para.frequency, para.route, para.duration) == (
        "500 mg", "1 tablet", "1-0-1", "oral", "5 days",
    )
    assert para.instructions == "after food"
    assert para.uncertain is False
    assert para.candidates[0].name == "Paracetamol"
    assert para.candidates[0].ingredients == ["paracetamol"]
    assert set(para.field_confidence) >= {"medicineName", "strength", "dosage", "frequency", "duration"}
    assert para.source_box_ids == [5, 6, 7, 8]
    assert all(m.status == "pending" for m in meds)


def test_medication_split_over_two_lines():
    meds = meds_of(["Rx", "1. Tab Paracetamol 500 mg", "1-0-1 x 5 days (after food)", "2. Cap Omez 20 mg 1-0-0 AC x 14 days"])
    assert len(meds) == 2
    assert meds["med-1"].frequency == "1-0-1"
    assert meds["med-1"].duration == "5 days"
    assert meds["med-2"].medicineName == "Omez"


def test_unlabelled_prescription_table_rows_are_parsed():
    result = parse_prescription(
        make_lines([
            "CITY CARE CLINIC",
            "SAMPLE MEDICAL PRESCRIPTION - FICTIONAL TEST DATA",
            "Patient: Aarav Sharma",
            "Age / Gender: 24 years / Male",
            "Date: 22 December 2026",
            "Patient ID: DEMO-1024",
            "Clinical Notes",
            "Symptoms: Fever, sore throat and cough",
            "Diagnosis: Viral upper respiratory tract infection (demo text)",
            "Prescription",
            "Medicine Dosage Frequency Duration",
            "Paracetamol 500 mg 1 tablet Twice daily 3 days",
            "Cetirizine 10 mg 1 tablet Once daily 5 days",
            "Vitamin C 500 mg 1 tablet Once daily 5 days",
            "Instructions: Take medicines after food.",
            "Synthetic test content only; not medical advice.",
            "Doctor: Dr. Neha Kulkarni",
            "Registration: DEMO-MH-000123",
        ])
    )

    meds = result.medications
    assert [med.medicineName for med in meds] == ["Paracetamol", "Cetirizine", "Vitamin C"]
    assert [(med.strength, med.dosage, med.frequency, med.duration) for med in meds] == [
        ("500 mg", "1 tablet", "twice daily", "3 days"),
        ("10 mg", "1 tablet", "once daily", "5 days"),
        ("500 mg", "1 tablet", "once daily", "5 days"),
    ]
    assert all(med.status == "pending" for med in meds)


def test_advice_lines_are_not_medications():
    meds = meds_of(["Rx", "1. Tab Paracetamol 500 mg 1-0-1 x 5 days", "Advice: rest x 2 days", "Review after 5 days"])
    assert list(meds) == ["med-1"]


def test_brand_with_hyphenated_code_keeps_its_name():
    med = meds_of(["Tab. Doxt-SL 100 mg 1-0-0 PC 5/7"])["med-1"]
    assert med.medicineName == "Doxt-SL"
    assert med.route == "oral"
    assert med.duration == "5 days"


# ---------------------------------------------------------------- real OCR quirks
# These strings are what PaddleOCR actually read from sample_documents/.


def test_glued_dose_and_frequency_are_split():
    med = meds_of(["3. Syp Ambroxol 15 mg/5 ml 5mlBD x5days"])["med-1"]
    assert (med.strength, med.dosage, med.frequency, med.duration) == ("15 mg/5 mL", "5 mL", "BD", "5 days")


def test_glued_frequency_and_timing_are_split():
    med = meds_of(["4. Tab Pantoprazole 40 mg ODAC x14days"])["med-1"]
    assert (med.frequency, med.instructions, med.duration) == ("OD", "before food", "14 days")
    assert med.dosage is None  # OD alone does not say how many tablets


def test_comma_after_list_number_and_noisy_rx_heading():
    meds = meds_of(["Rx$", "1,Tab Metformin 500 mg 1-0-1 PC x30days", "2.Tab Telmisartan 40 mg 1-0-0 x30days"])
    assert [m.medicineName for m in meds.values()] == ["Metformin", "Telmisartan"]
    assert meds["med-1"].instructions == "after food"


def test_capitalised_brand_made_of_codes_keeps_its_name():
    med = meds_of(["Tab HSAC 10 mg 1-0-1 x 5 days"])["med-1"]
    assert med.medicineName == "HSAC"
    assert med.instructions is None


def test_ordinary_words_are_not_split_into_codes():
    med = meds_of(["Tab Odac 10 mg BD x 5 days"])["med-1"]
    assert (med.medicineName, med.frequency, med.instructions) == ("Odac", "BD", None)


def test_low_confidence_field_is_flagged():
    lines = make_lines([["Tab Paracetamol 500 mg", ("1-0-1", 0.55), "x 5 days"]])
    result = parse_prescription(lines)
    med = result.medications[0]
    assert med.field_confidence["frequency"] == pytest.approx(0.55)
    assert med.uncertain is True
    assert any("frequency low confidence (0.55)" in f for f in result.flags)


def test_missing_header_fields_are_flagged():
    result = parse_prescription(make_lines(["Rx", "Tab Paracetamol 500 mg 1-0-1 x 5 days"]))
    assert result.prescriber.name is None and result.prescriber.uncertain
    assert result.document_date.value is None and result.document_date.uncertain
    assert "prescriber name not found" in result.flags
    assert "prescription date not found" in result.flags


def test_date_formats():
    for text, iso in [
        ("Date: 1-12-26", "2026-12-01"),
        ("Dt. 2026-12-01", "2026-12-01"),
        ("Date: 1st Dec 2026", "2026-12-01"),
        ("Date: December 1, 2026", "2026-12-01"),
        ("Date: 25.12.2026", "2026-12-25"),
    ]:
        result = parse_prescription(make_lines([text, "Tab Paracetamol 500 mg 1-0-1 x 5 days"]))
        assert result.document_date.value == iso, text




def test_patient_identity_fields_are_extracted_from_labelled_header():
    lines = make_lines([
        "CITY CARE CLINIC",
        ["PATIENT NAME", "DATE"],
        ["ROHAN SAMPLE", "24 December 2026"],
        ["PATIENT ID", "DOctor"],
        ["VEYRA-OCR-TEST-2048", "Dr.Ananya Demo"],
        ["AGE /GENDER", "REGISTRATION NO."],
        ["24 years / Male", "DEMO-TEST-0001"],
        "Tab Paracetamol 500 mg 1 tab BD x 3 days",
    ])
    result = parse_prescription(lines)

    assert result.patient_details is not None
    assert result.patient_details["name"].name == "ROHAN SAMPLE"
    assert result.patient_details["patient_id"].name == "VEYRA-OCR-TEST-2048"
    assert result.patient_details["age"].name == "24 years"
    assert result.patient_details["gender"].name.lower() == "male"

def test_invalid_dates_are_ignored():
    result = parse_prescription(make_lines(["Date: 31/02/2026", "Tab Paracetamol 500 mg 1-0-1 x 5 days"]))
    assert result.document_date.value is None
