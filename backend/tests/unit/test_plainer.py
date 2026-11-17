"""The deterministic plain-language pass: easier to read, never a changed fact."""

import re

import pytest

from app.safety.plainer import plain
from app.safety.readability import grade_level

LONG = (
    "The scan demonstrates a small area of thickening in the wall of the heart, and the doctor who reviewed "
    "it said it should be looked at again in approximately six months, but the report does not say why."
)


def test_long_sentence_is_split_and_easier() -> None:
    out = plain(LONG)
    assert out != LONG
    assert grade_level(out) < grade_level(LONG)
    assert all(len(s.split()) <= 25 for s in re.split(r"(?<=[.!?])\s+", out))


def test_numbers_and_negations_survive() -> None:
    out = plain(LONG)
    assert "six" in out
    assert "does not say" in out
    text = (
        "Your haemoglobin was 10.2 g/dL on 3 April 2026, and the doctor did not change your treatment today."
    )
    out = plain(text)
    assert "10.2" in out and "3 April 2026" in out and "did not" in out


def test_a_list_is_never_split_into_a_fragment() -> None:
    text = (
        "She takes metformin in the morning, and aspirin at night with food every single day of the week now."
    )
    assert plain(text) == text  # "aspirin at night ..." is not a sentence of its own, so nothing is split


def test_formal_words_become_everyday_words() -> None:
    assert plain("Additional tests are recommended.") == "More tests are recommended."
    assert plain("Prior to the visit, obtain the report.") == "Before the visit, get the report."


def test_short_text_is_left_alone() -> None:
    assert plain("Your sugar was 180.") == "Your sugar was 180."


def test_empty_and_odd_input() -> None:
    assert plain("") == ""
    assert plain("   ") == ""


@pytest.mark.parametrize("term", ["angiography", "echocardiogram", "HbA1c", "metoprolol"])
def test_medical_terms_are_never_swapped(term: str) -> None:
    assert term in plain(f"The doctor will arrange {term} regarding your heart.")


def test_a_lone_digit_with_a_unit_is_a_measurement_but_a_label_is_not() -> None:
    from app.orchestration.verification import unsupported_numbers

    assert unsupported_numbers("Take 5 mg daily", "Prescribed 2 mg daily") == {"5"}
    assert (
        unsupported_numbers("Take 2 tablets", "Take two tablets") == set()
    )  # a spelled-out number is the same number
    assert unsupported_numbers("For 7 days", "For 14 days") == {"7"}
    assert unsupported_numbers("Type 2 diabetes", "Diabetes mellitus") == set()  # a label, not a measurement
    assert unsupported_numbers("Stage 3 kidney disease", "Chronic kidney disease") == set()
    assert unsupported_numbers("Oxygen was 9%", "Oxygen was 95%") == {"9"}
