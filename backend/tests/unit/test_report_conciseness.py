"""Report conciseness guards: medicine wording is never doubled, a schedule is never shown as a dose, and
the question lists stay short. Synthetic wording only."""

import pytest

from app.orchestration.journey import dose_and_frequency
from app.orchestration.journey_questions import MAX_CURRENT, MAX_SECOND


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
    assert MAX_CURRENT <= 10
    assert MAX_SECOND <= 6
