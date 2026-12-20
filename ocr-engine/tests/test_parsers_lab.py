"""Lab report parsing: ranges, units, printed flags; values kept as printed."""
import pytest

from app.parsers.lab_report import parse_lab_report
from tests.conftest import make_lines


def labs_of(rows):
    return parse_lab_report(make_lines(rows)).labs


def test_full_lab_report(lab_lines):
    result = parse_lab_report(lab_lines)
    assert result.lab_name.name == "CityCare Diagnostics Laboratory"
    assert result.document_date.value == "2026-12-05"  # report date preferred over collection date
    labs = result.labs
    assert [lab.testName for lab in labs] == ["HbA1c", "TSH", "Haemoglobin"]
    hba1c = labs[0]
    assert (hba1c.result, hba1c.units, hba1c.referenceRange, hba1c.flag) == ("5.6", "%", "4.0-5.6", None)
    assert hba1c.uncertain is False and hba1c.status == "pending"
    assert labs[1].referenceRange == "0.4-4.0" and labs[1].flag == "H"
    assert labs[2].flag == "L"


@pytest.mark.parametrize(
    "row, expected_range",
    [
        (["Glucose", "92", "mg/dL", "70-100"], "70-100"),
        (["Glucose", "92", "mg/dL", "70 – 100"], "70-100"),
        (["Total Cholesterol", "212", "mg/dL", "< 200"], "< 200"),
        (["HDL Cholesterol", "45", "mg/dL", ">40"], ">40"),
        (["Triglycerides", "140", "mg/dL", "Up to 150"], "Up to 150"),
        (["Creatinine", "0.9", "mg/dL", "0.7-1.3"], "0.7-1.3"),
    ],
)
def test_reference_range_parsing(row, expected_range):
    lab = labs_of([row])[0]
    assert lab.referenceRange == expected_range


@pytest.mark.parametrize(
    "row, units",
    [
        (["HbA1c", "5.6", "%", "4.0-5.6"], "%"),
        (["TSH", "2.1", "µIU/mL", "0.4-4.0"], "µIU/mL"),
        (["Platelets", "2.5", "lakh/cumm", "1.5-4.5"], "lakh/cumm"),
        (["WBC", "7.2", "10^3/uL", "4.0-11.0"], "10^3/uL"),
        (["Sodium", "139", "mmol/L", "135-145"], "mmol/L"),
        (["MCV", "88", "fL", "80-100"], "fL"),
    ],
)
def test_units(row, units):
    assert labs_of([row])[0].units == units


def test_column_order_result_range_unit():
    lab = labs_of([["Hemoglobin", "13.5", "13.0-17.0", "g/dL"]])[0]
    assert (lab.result, lab.referenceRange, lab.units) == ("13.5", "13.0-17.0", "g/dL")


def test_test_names_with_digits():
    labs = labs_of(
        [
            ["Vitamin D (25-OH)", "18.2", "ng/mL", "30-100", "L"],
            ["Vitamin B12", "450", "pg/mL", "200-900"],
            ["T3", "1.2", "ng/mL", "0.8-2.0"],
        ]
    )
    assert [(lab.testName, lab.result) for lab in labs] == [("Vitamin D (25-OH)", "18.2"), ("Vitamin B12", "450"), ("T3", "1.2")]


def test_unit_written_in_test_name():
    lab = labs_of([["HbA1c (%)", "5.6", "4.0-5.6"]])[0]
    assert (lab.testName, lab.units) == ("HbA1c", "%")


def test_qualitative_result_needs_no_unit():
    lab = labs_of([["HIV I & II Antibody", "Non-Reactive"]])[0]
    assert lab.result == "Non-Reactive"
    assert lab.units is None
    assert lab.uncertain is False


def test_missing_unit_is_flagged_not_invented():
    result = parse_lab_report(make_lines([["Serum Creatinine", "0.9", "0.6-1.3"]]))
    lab = result.labs[0]
    assert lab.units is None and lab.uncertain is True
    assert "units missing for lab-1" in result.flags


def test_flag_only_when_printed():
    lab = labs_of([["TSH", "6.8", "uIU/mL", "0.4-4.0"]])[0]
    assert lab.flag is None  # out of range, but the report does not say so: no flag


def test_headers_and_non_test_rows_are_skipped():
    labs = labs_of(
        [
            ["Test Name", "Result", "Unit", "Reference Range"],
            ["Patient: Sample Patient", "Age: 45 Yrs"],
            "Plot No. 12, MG Road, Pune 411001",
            "Lab No: 445566",
            ["Ph: 020-1234567"],
            ["HbA1c", "5.6", "%", "4.0-5.6"],
        ]
    )
    assert [lab.testName for lab in labs] == ["HbA1c"]


def test_low_confidence_result_is_flagged():
    result = parse_lab_report(make_lines([["HbA1c", ("5.6", 0.6), "%", "4.0-5.6"]]))
    assert result.labs[0].uncertain is True
    assert any("result low confidence (0.60)" in f for f in result.flags)
