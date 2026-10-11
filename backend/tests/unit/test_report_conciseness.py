"""Report conciseness guards: medicine wording is never doubled, a schedule is never shown as a dose, and
the question lists stay short. Synthetic wording only."""

from typing import Any

import pytest

from app.orchestration.journey import dose_and_frequency
from app.orchestration.journey_questions import MAX_TOTAL, MAX_TOTAL_HARD


@pytest.mark.parametrize(
    ("dose", "freq", "expected"),
    [
        ("twice daily", "twice daily", (None, "twice daily")),  # the "twice daily twice daily" defect
        ("twice daily", "Twice Daily", (None, "twice daily")),
        ("twice daily", None, (None, "twice daily")),
        ("500 mg", "twice daily", ("500 mg", "twice daily")),  # a real strength is kept as it was written
        ("500 mg twice daily", "twice daily", ("500 mg twice daily", None)),
        (None, None, (None, None)),
        ("  ", "once daily", (None, "once daily")),
    ],
)
def test_dose_and_frequency_never_repeat_or_invent(
    dose: str | None, freq: str | None, expected: tuple[str | None, str | None]
) -> None:
    assert dose_and_frequency(dose, freq) == expected


def test_a_schedule_is_not_turned_into_a_dose_and_a_missing_dose_stays_missing() -> None:
    dose, freq = dose_and_frequency("twice daily", "twice daily")
    assert dose is None  # reported as "not written", never guessed
    assert freq == "twice daily"


def test_question_lists_stay_short() -> None:
    assert MAX_TOTAL <= 5 and MAX_TOTAL_HARD <= 6  # across the whole report, both audiences together


def test_covered_by_folds_restatements_but_never_negations_or_new_points() -> None:
    from app.orchestration.journey import covered_by

    pool = ["You describe: thirsty.", "HbA1c: 8.4 %.", "Metformin tablet twice daily."]
    assert covered_by("The record shows an HbA1c of 8.4 % and thirsty symptoms", pool, 0.5)
    assert not covered_by("No thirst and no HbA1c result were reported by the person", pool, 0.1)  # negation
    assert not covered_by("Kidney function creatinine eGFR documented recently", pool)  # a new point
    assert not covered_by("HbA1c high", pool)  # too short to judge


# ── extraction clean-up found in a live run (a model filed the whole line as the "dose", and "I take no medicines"
#    as a medicine) ─────────────────────────────────────────────────────────────────────────────────────
def _fact(text: str, value: str | None = None, unit: str | None = None, category: str = "medication") -> Any:
    from app.docintel.contracts import ExtractedFact
    from app.schemas.common import SourceRef

    extra = {k: v for k, v in (("value", value), ("unit", unit)) if v is not None}
    return ExtractedFact(
        id="f1",
        doc_id="d",
        category=category,  # type: ignore[arg-type]
        text=text,
        entities=[],
        confidence="high",
        source=SourceRef(doc_id="d", page=1, snippet=text),
        **extra,
    )


def test_a_whole_line_in_value_is_not_a_dose_and_the_name_has_no_trailing_dash() -> None:
    from app.docintel.normalize import _medication

    d = _medication(_fact("Metformin tablet - twice daily", "Metformin tablet - twice daily"))
    assert d.name == "Metformin tablet" and d.dose is None and d.frequency == "twice daily"
    real = _medication(_fact("Amlodipine 5 mg - once daily", "5", "mg"))
    assert (real.name, real.dose, real.unit) == ("Amlodipine", "5", "mg")  # a real number is still a dose


@pytest.mark.parametrize(
    "statement",
    ["take no medicines at all", "I take no medicines", "not taking any medicines", "no regular medicines"],
)
def test_a_statement_of_taking_no_medicine_is_never_filed_as_a_medicine(statement: str) -> None:
    from app.docintel.normalize import normalize_facts

    facts = normalize_facts([_fact(statement)]).facts
    assert [f.category for f in facts] == ["history"] and facts[0].detail is None


def test_a_real_medicine_with_a_not_taken_status_is_still_a_medicine() -> None:
    from app.docintel.normalize import normalize_facts

    facts = normalize_facts([_fact("Aspirin 75 mg - not taken")]).facts
    assert facts[0].category == "medication"
