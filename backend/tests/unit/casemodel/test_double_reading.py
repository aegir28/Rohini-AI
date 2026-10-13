"""Reading lab and prescription text with code, comparing it with the model's reading, and judging results by range."""

import pytest

from app.casemodel import labs, ranges, rxparse
from app.casemodel.build import FactIn, SourceDoc
from app.casemodel.crosscheck import reconcile
from app.casemodel.labparse import parse_lab_text


def row(text: str):  # type: ignore[no-untyped-def]
    got = parse_lab_text(text).results
    assert len(got) == 1, got
    return got[0]


@pytest.mark.parametrize(
    ("line", "label", "value", "unit", "lo", "hi"),
    [
        ("Haemoglobin 13.2 g/dL (13.0-17.0)", "Haemoglobin", "13.2", "g/dL", 13.0, 17.0),
        ("Hemoglobin | 13.2 | g/dL | 13.0 - 17.0", "Hemoglobin", "13.2", "g/dL", 13.0, 17.0),
        (
            "Total Leucocyte Count (TLC) 11,800 cells/cumm (4000-11000)",
            "Total Leucocyte Count (TLC)",
            "11,800",
            "cells/cumm",
            4000,
            11000,
        ),
        ("Platelet Count 1.42 lakh/cumm 1.5-4.1", "Platelet Count", "1.42", "lakh/cumm", 1.5, 4.1),
        (
            "Platelet Count 142000 /cumm Ref: 1.5 - 4.1 lakh",
            "Platelet Count",
            "142000",
            "/cumm",
            150000,
            410000,
        ),
        ("WBC | 11.8 | x10^3/µL | 4.0 - 11.0", "WBC", "11.8", "x10^3/µL", 4.0, 11.0),
        (
            "C-Reactive Protein (CRP) 18.4 mg/L Normal Range: < 6",
            "C-Reactive Protein (CRP)",
            "18.4",
            "mg/L",
            None,
            6,
        ),
        ("HbA1c 6.9 % Non-diabetic: <5.7", "HbA1c", "6.9", "%", None, 5.7),
        ("TSH 2.10 µIU/mL 0.4 - 4.2", "TSH", "2.10", "µIU/mL", 0.4, 4.2),
        ("Fasting Blood Sugar 132 mg/dL 70 - 100", "Fasting Blood Sugar", "132", "mg/dL", 70, 100),
    ],
)
def test_lab_layouts(
    line: str, label: str, value: str, unit: str, lo: float | None, hi: float | None
) -> None:
    p = row(line)
    assert (p.label, p.value, p.unit) == (label, value, unit)
    assert (p.ref_low, p.ref_high) == (lo, hi)


def test_a_flag_column_is_read_not_taken_for_the_unit() -> None:
    p = row("Platelet Count   1.42   L   lakh/cumm   1.5-4.0")
    assert p.flag == "L" and p.unit == "lakh/cumm" and (p.ref_low, p.ref_high) == (1.5, 4.0)


def test_word_and_index_results_follow_the_labs_own_word() -> None:
    assert row("NS1 Antigen: NEGATIVE").interpretation == "negative"
    assert row("Malaria Parasite (MP): Not seen").interpretation == "negative"
    p = row("Dengue NS1 Index 0.32 (Cut-off <0.9) NEGATIVE")
    assert p.interpretation == "negative" and p.ref_high == 0.9


def test_comments_are_notes_and_kit_lines_are_hidden() -> None:
    text = (
        "Patient Name: Mr. A\nSample collected: 28/09/2026\nHaemoglobin 13.2 g/dL (13.0-17.0)\n"
        "Internal control line: Valid\nNote: CRP above 10 mg/L suggests infection and should be correlated.\n"
        "Interpretation: values must be correlated clinically.\n"
    )
    read = parse_lab_text(text)
    assert [r.label for r in read.results] == ["Haemoglobin"]
    assert read.hidden == ["Internal control line: Valid"]
    assert len(read.notes) == 2


def test_ranges_judge_with_the_printed_range_then_the_usual_one() -> None:
    printed = labs.PrintedRange("13.0-17.0", 13.0, 17.0)
    got = ranges.resolve("Haemoglobin", 9.8, "9.8", "g/dL", printed, None, "", None, None)
    assert (got.source, got.status) == ("printed", "low")
    usual = ranges.resolve("Haemoglobin", 9.8, "9.8", "g/dL", None, None, "", 30, "female")
    assert (usual.source, usual.status, usual.low, usual.high) == ("usual", "low", 12.0, 15.5)
    none = ranges.resolve("Zzzz level", 5.0, "5", "u", None, None, "", None, None)
    assert (none.source, none.status) == ("none", "no_range")


def test_counts_compare_in_one_unit_against_a_usual_range() -> None:
    got = ranges.resolve("Platelet Count", 1.42, "1.42", "lakh/cumm", None, None, "", None, None)
    assert got.source == "usual" and got.status == "low" and got.low == pytest.approx(1.5)


def test_glucose_in_mmol_is_converted_by_code() -> None:
    got = ranges.resolve("Fasting Blood Sugar", 7.2, "7.2", "mmol/L", None, None, "fasting", None, None)
    assert got.status == "high" and got.source == "usual"


def test_index_with_negative_word_is_normal() -> None:
    printed = labs.PrintedRange("<0.9", None, 0.9)
    got = ranges.resolve("Dengue NS1 Index", 0.32, "0.32", None, printed, "negative", "", None, None)
    assert got.status == "normal" and got.interpretation == "negative"


# ── prescriptions ───────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("line", "name", "dose", "per_day", "days"),
    [
        ("Medicine 1: Tab Paracetamol 650 mg | 1-1-1 | 5 days", "Paracetamol", "650 mg", 3, 5),
        ("Cap Azee 500 OD x 3d", "Azee", "500", 1, 3),
        ("Syp Ascoril 5 ml TDS x 5/7", "Ascoril", "5 ml", 3, 5),
        ("T. Pan 40 BD before food x 1 week", "Pan", "40", 2, 7),
        ("Povidone iodine gargle TDS x 5 days", "Povidone iodine gargle", None, 3, 5),
        ("Tab Dolo 650 1-0-1 for 5 days", "Dolo", "650", 2, 5),
        ("Syp Cough syrup 10ml HS x 2/52", "Cough syrup", "10 ml", 1, 14),
    ],
)
def test_prescription_shorthand(line: str, name: str, dose: str | None, per_day: int, days: int) -> None:
    r = rxparse.parse_line(line)
    assert r is not None
    assert (r.name, r.dose, r.per_day, r.days) == (name, dose, per_day, days)


def test_a_header_or_follow_up_line_is_not_a_medicine() -> None:
    assert rxparse.parse_line("Follow-up: Review after 5 days if fever persists") is None
    assert rxparse.parse_line("Patient name: Sunil Verma") is None
    assert rxparse.parse_line("Diagnosis: Viral fever") is None


def test_an_illegible_line_is_unreadable_not_guessed() -> None:
    r = rxparse.parse_line("Medicine 4: Syp ........ (illegible)")
    assert r is not None and r.unreadable and r.name == "UNREADABLE"


# ── the two readings ────────────────────────────────────────────────────────────────────────────────
def fact(i: int, quote: str, label: str, value: str, unit: str | None, doc: str = "lab") -> FactIn:
    return FactIn(
        fact_id=f"f{i}",
        doc_id=doc,
        page=1,
        quote=quote,
        category="lab_result",
        label=label,
        value=value,
        unit=unit,
    )


LAB = SourceDoc(
    "lab",
    "lab",
    [
        "Report date: 10/10/2026\nHaemoglobin 13.9 g/dL 13-17\nC-Reactive Protein (CRP) 18.4 mg/L Normal Range: < 6\n"
        "Internal control line: Valid\n"
    ],
)


def test_a_result_the_model_skipped_is_recovered_from_the_text() -> None:
    facts = [fact(1, "Haemoglobin 13.9 g/dL 13-17", "Haemoglobin", "13.9", "g/dL")]
    out, rep = reconcile([LAB], facts)
    assert {f.label for f in out} == {"Haemoglobin", "C-Reactive Protein (CRP)"}
    assert rep.agreed == 1 and rep.text_only == 1


def test_a_kit_line_the_model_returned_is_hidden() -> None:
    facts = [fact(1, "Internal control line: Valid", "Internal control line", "Valid", None)]
    out, rep = reconcile([LAB], facts)
    assert all("control" not in f.label.lower() for f in out)
    assert rep.hidden == ["Internal control line: Valid"]


def test_a_value_not_in_the_document_is_dropped() -> None:
    facts = [fact(1, "Ferritin 999 ng/mL", "Ferritin", "999", "ng/mL")]
    out, rep = reconcile([LAB], facts)
    assert all(f.label != "Ferritin" for f in out) and rep.dropped_ungrounded == ["Ferritin 999"]


def test_disagreement_is_unreadable_unless_a_reread_settles_it() -> None:
    facts = [fact(1, "Haemoglobin 13.9 g/dL 13-17", "Haemoglobin", "18.9", "g/dL")]
    out, rep = reconcile([LAB], facts)
    hb = next(f for f in out if f.label == "Haemoglobin")
    assert hb.unreadable and hb.value is None and rep.unreadable == 1
    out2, rep2 = reconcile([LAB], facts, reread=lambda doc, label, what: "13.9")
    assert not next(f for f in out2 if f.label == "Haemoglobin").unreadable and rep2.unreadable == 0


def test_count_units_agree_across_the_two_readings() -> None:
    doc = SourceDoc("lab", "lab", ["Platelet Count 1.42 lakh/cumm 1.5-4.1\n"])
    facts = [fact(1, "Platelet Count 1.42 lakh/cumm", "Platelet Count", "142000", "cells/cumm")]
    out, rep = reconcile([doc], facts)
    assert rep.agreed == 1 and rep.unreadable == 0 and len(out) == 1


def test_all_five_medicines_are_read_and_an_unreadable_one_is_counted_once() -> None:
    rx = SourceDoc(
        "rx",
        "prescription",
        [
            "Date: 10/10/2026\n1) Tab Paracetamol 650 mg 1-1-1 x 5 days\n2) Syp Dextromethorphan 10 ml TDS x 5 days\n"
            "3) Povidone iodine gargle TDS x 5 days\n4) Tab Cetirizine 10 mg 0-0-1 x 5 days\n"
            "5) Tab Azithromycin 500 mg OD x 3 days\nMedicine 6: Syp ........ (illegible)\n"
        ],
    )
    model = [
        FactIn(
            "m1", "rx", 1, "Tab Paracetamol 650 mg 1-1-1 x 5 days", "medication", "Paracetamol", "650", "mg"
        ),
        FactIn(
            "m2",
            "rx",
            1,
            "Medicine 6: Syp ........ (illegible)",
            "medication",
            "UNREADABLE",
            None,
            None,
            confidence=0.1,
        ),
    ]
    out, _rep = reconcile([rx], model)
    meds = [f for f in out if f.category == "medication"]
    assert len(meds) == 6
    assert sum(1 for f in meds if f.label == "UNREADABLE") == 1


def test_a_result_read_with_low_confidence_is_never_shown_as_a_fact() -> None:
    from app.casemodel.build import build_case

    doc = SourceDoc("lab", "lab", ["Haemoglobin 13.9 g/dL 13-17\n"])
    shaky = fact(1, "Haemoglobin 13.9 g/dL 13-17", "Haemoglobin", "13.9", "g/dL")
    shaky.confidence = 0.4
    case = build_case("c", [doc], [shaky])
    o = case.observations[0]
    assert o.unreadable and o.value == "UNREADABLE" and o.value_num is None and o.status == "no_range"
