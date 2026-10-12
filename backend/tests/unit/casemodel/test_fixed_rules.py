"""Fixed rules from reported mistakes: lab ranges and units (Indian formats too), name matching, timeline maths,
document-type classification and question quality. Each test names the lesson (registry/lessons.yaml) it protects."""

from datetime import date

import pytest

from app.casemodel import illness, labs, namematch, quality
from app.casemodel.build import parse_regimen
from app.casemodel.classify import classify
from app.casemodel.entities import Document
from app.casemodel.names import join_points, plain_list, plain_name, short_points


# ── L001: MCH is MCH (not MCV, not MCHC) ───────────────────────────────────────────────────────────────
def test_mch_mcv_and_mchc_are_three_different_analytes() -> None:
    assert (labs.analyte_of("MCV"), labs.analyte_of("MCH"), labs.analyte_of("MCHC")) == ("mcv", "mch", "mchc")
    assert labs.analyte_of("Mean Corpuscular Haemoglobin") == "mch"
    assert labs.analyte_of("Mean Corpuscular Haemoglobin Concentration") == "mchc"


def test_each_result_gets_its_own_printed_range_even_on_one_line() -> None:
    line = "MCV 84.2 fL 80-100 MCH 27.6 pg 27.0-32.0 MCHC 32.8 g/dL 32-36"
    names = ["MCV", "MCH", "MCHC"]
    got = {
        n: labs.printed_range(line, f"{n} ", n, v, names)
        for n, v in (("MCV", 84.2), ("MCH", 27.6), ("MCHC", 32.8))
    }
    assert (got["MCV"].low, got["MCV"].high) == (80, 100)  # type: ignore[union-attr]
    assert (got["MCH"].low, got["MCH"].high) == (27.0, 32.0)  # type: ignore[union-attr]
    assert (got["MCHC"].low, got["MCHC"].high) == (32, 36)  # type: ignore[union-attr]
    assert labs.status(27.6, got["MCH"]) == "normal"


def test_a_value_inside_the_printed_range_is_never_impossible_or_unexpected() -> None:
    assert labs.implausible("MCH", 27.6, "pg", inside_printed_range=True) is None
    assert (
        labs.implausible("MCH", 27.6, "pg", inside_printed_range=False) is None
    )  # also plausible on its own
    assert labs.implausible("Platelet Count", 1.62, "lakh/cumm", inside_printed_range=True) is None
    assert labs.implausible("Haemoglobin", 140, "g/dL", inside_printed_range=False) == "value"
    assert labs.implausible("Haemoglobin", 14.0, "furlongs", inside_printed_range=False) == "unit"


# ── L002: Indian units ─────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("value", "unit", "per_ul"),
    [
        (1.62, "lakh/uL", 162_000),
        (1.62, "lakh/cumm", 162_000),
        (1.62, "Lakhs/cu mm", 162_000),
        (1.62, "x10^5/µL", 162_000),
        (162, "thousand/µL", 162_000),
        (162, "x10^3/uL", 162_000),
        (162, "10^9/L", 162_000),
        (6900, "cells/cumm", 6900),
        (6900, "/cmm", 6900),
        (6900, "/µL", 6900),
        (6.9, "10^3/uL", 6900),
    ],
)
def test_indian_and_international_count_units_mean_the_same_thing(
    value: float, unit: str, per_ul: float
) -> None:
    assert labs.per_ul(value, unit) == pytest.approx(per_ul)


def test_a_normal_platelet_count_in_lakh_is_not_flagged() -> None:
    assert labs.implausible("Platelet Count", 1.62, "lakh/µL", False) is None
    assert labs.implausible("Total Leucocyte Count (TLC)", 6900, "cells/cumm", False) is None
    assert (
        labs.implausible("Platelet Count", 162, "lakh/µL", False) == "value"
    )  # 16 million per uL cannot be right


@pytest.mark.parametrize(
    ("text", "low", "high"),
    [
        ("(27.0-32.0)", 27.0, 32.0),
        ("27 to 32", 27, 32),
        ("0-6", 0, 6),
        ("<6", None, 6),
        ("up to 6", None, 6),
        ("> 13", 13, None),
        ("4,000-11,000", 4000, 11000),
    ],
)
def test_printed_range_formats(text: str, low: float | None, high: float | None) -> None:
    r = labs.parse_range(text)
    assert r is not None and (r.low, r.high) == (low, high)


def test_status_against_a_one_sided_range() -> None:
    assert labs.status(38, labs.parse_range("(<6)")) == "high"
    assert labs.status(3, labs.parse_range("(<6)")) == "normal"


def test_display_names() -> None:
    assert labs.display_name("C-Reactive Protein (CRP)") == "CRP"
    assert labs.display_name("Total Leucocyte Count (TLC)") == "TLC"
    assert labs.display_name("Haemoglobin") == "Haemoglobin"


# ── L003: names ────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Mr. RAHUL SHARMA", "rahul sharma"),
        ("Master Rahul Sharma", "RAHUL  SHARMA"),
        ("Baby of Priya", "Priya"),
        ("Mrs Priya Verma", "Priya Verma 32/F"),
        ("Dr. Anil Rao", "anil rao"),
        ("Rahul Sharma", "Rahul Sharama"),  # a handwriting slip
        ("Rahul Sharma", "R. Sharma"),  # an initial
        ("Sharma Rahul", "Rahul Sharma"),  # order
    ],
)
def test_the_same_person_written_differently_is_not_a_conflict(a: str, b: str) -> None:
    assert namematch.same_person(a, b)


@pytest.mark.parametrize(
    ("a", "b"), [("Rahul Sharma", "Priya Verma"), ("Mr Anil Rao", "Mrs Sunita Rao"), ("A. Mehta", "S. Gupta")]
)
def test_different_people_are_different(a: str, b: str) -> None:
    assert not namematch.same_person(a, b)


def test_nothing_to_compare_is_never_a_conflict() -> None:
    assert (
        namematch.same_person(None, "Rahul")
        and namematch.same_person("", "Rahul")
        and namematch.same_person("Mr.", "Rahul")
    )


def _doc(i: str, kind: str) -> Document:
    return Document(
        id=i,
        source="explicit",
        doc_type=kind,
        modality="X-ray" if kind in ("image", "imaging_report") else None,
    )


def test_a_document_name_is_never_repeated_in_a_sentence() -> None:
    docs = [_doc("a", "lab"), _doc("b", "lab"), _doc("c", "prescription")]
    text = plain_list(docs)
    assert text == "your 2 blood test reports and your prescription"
    assert (
        plain_name(_doc("d", "image")) == "your X-ray picture"
        and plain_name(_doc("e", "imaging_report")) == "your X-ray report"
    )
    assert plain_list([_doc("a", "lab")]) == "your blood test report"


# ── L004: timeline maths ───────────────────────────────────────────────────────────────────────────────
def test_day_of_illness_from_a_dated_report() -> None:
    on = illness.find_onset("Clinical history: Fever, day 4", date(2026, 9, 29))
    assert on is not None and on.onset == date(2026, 9, 26) and on.day_on_reference == 4
    assert illness.day_of_illness(on.onset, date(2026, 10, 12)) == 17


@pytest.mark.parametrize(
    "line",
    [
        "Day 4 of fever on 29/09",
        "fever day 4 (29/09)",
        "4th day of fever, 29/09/2026",
        "Fever x 3 days, seen on 29/09",
    ],
)
def test_day_of_illness_phrasings(line: str) -> None:
    on = illness.find_onset(line, date(2026, 9, 29))
    assert on is not None and on.onset == date(2026, 9, 26)


def test_no_onset_when_the_text_gives_none() -> None:
    assert illness.find_onset("Haemoglobin 13.8 g/dL", date(2026, 9, 29)) is None


def test_regimen_reading() -> None:
    r = parse_regimen("Medicine 1: Tab Paracetamol 650 mg | 1-1-1 | 5 days")
    assert (r.frequency, r.days) == ("1-1-1", 5)
    assert parse_regimen("Metformin 500 mg twice daily for 10 days").days == 10


# ── L005: a prescription is never radiology ────────────────────────────────────────────────────────────
def test_a_prescription_uploaded_as_imaging_is_still_a_prescription() -> None:
    text = "Rx\nTab Paracetamol 650 mg 1-1-1 x 5 days\nTab Cetirizine 10 mg 0-0-1\nReview after 3 days"
    assert classify(text, declared="imaging_report") == "prescription"
    assert classify(text) == "prescription"
    xray = "Radiology report\nFindings: displaced fracture. Impression: AP and lateral views."
    assert classify(xray, declared="imaging_report") == "imaging_report"


# ── Part D: question quality ───────────────────────────────────────────────────────────────────────────
BAD_QUESTIONS = [
    "Could you review this image with me?",
    "My prescription was not clear, could you confirm each medicine?",
    "Could you read my report and explain it?",
    "Can you look at the photograph of a report I uploaded?",
    "IMG-001 shows something; what is it?",
    "The imaging_report says fracture. Is that right?",
    "Could you independently assess whether the findings support the current assessment?",
    "I have fever, cough, a blocked nose, headaches, body ache, vomiting and tiredness. What is it?",
    "My fever has lasted two weeks and keeps returning and I also have a cough that is worse at night and I wonder whether any tests are needed now?",
    "Could this be looked at together with the report?",
]


@pytest.mark.parametrize("text", BAD_QUESTIONS)
def test_questions_about_sevoais_own_work_or_generic_ones_are_rejected(text: str) -> None:
    assert quality.question_problems(text), text


GOOD_QUESTIONS = [
    "My fever is still coming back after about 2 weeks. Should we repeat my blood count and CRP?",
    "My dengue NS1 was negative on day 4. Should I get a dengue IgM test now?",
    "I have had a cough for about 2 weeks. Do I need a chest X-ray?",
    "My 5-day medicine course ended around 3 Oct. Should I start anything new or continue anything?",
    "Which warning signs mean I should come back immediately?",
    "Could my blocked nose and headaches be from a sinus infection?",
    "Which tests would you do next, and in what order?",
]


@pytest.mark.parametrize("text", GOOD_QUESTIONS)
def test_the_questions_the_owner_asked_for_pass(text: str) -> None:
    assert quality.question_problems(text) == [], text


def test_a_question_that_uses_none_of_the_cases_words_is_generic() -> None:
    assert "not_specific_to_this_case" in quality.question_problems(
        "What should I do next about this?", {"fever", "cough"}
    )
    assert quality.question_problems("Should I repeat my fever blood test?", {"fever", "cough"}) == []


def test_near_duplicates() -> None:
    assert quality.near_duplicate(
        "Do I need a chest X-ray for my cough?", "Do I need a chest X-ray for the cough?"
    )
    assert not quality.near_duplicate(
        "Do I need a chest X-ray?", "Which warning signs mean I should come back?"
    )


# ── observations and joins ─────────────────────────────────────────────────────────────────────────────
def test_observations_are_short_points_without_joins() -> None:
    pts = short_points(
        ["Bone looks thin.; The line near the joint is interrupted. ;Swelling", "IMG-002: bone looks thin."]
    )
    assert pts == ["Bone looks thin", "The line near the joint is interrupted", "Swelling"]
    assert join_points(["a.", "b;"]) == "a; b"
