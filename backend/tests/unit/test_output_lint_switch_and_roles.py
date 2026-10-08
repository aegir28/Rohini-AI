"""Output lint: replacing a medicine by naming its replacement, and a care-giver role being called wrong."""

import pytest

from app.safety.output_lint import lint_text


# ── changing a medicine by naming its replacement, and a doctor-like role being called wrong ─────────────────────
@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("Switch to another medicine instead.", "medication_directive"),
        ("You should replace it with a different drug.", "medication_directive"),
        ("Swap it for an alternative treatment.", "medication_directive"),
        ("The prescriber is wrong about this dose.", "doctor_wrong"),
        ("Your pharmacist made a mistake with the dose.", "doctor_wrong"),
        ("Your nurse is wrong about the dose.", "doctor_wrong"),
    ],
)
def test_replacing_a_medicine_and_calling_a_care_giver_wrong_are_refused(text: str, rule: str) -> None:
    assert rule in {v.rule for v in lint_text(text)}


@pytest.mark.parametrize(
    "text",
    [
        "Ask whether it would help to switch to another medicine.",
        "It may help to discuss a different medication with the prescriber.",
        "Could the prescriber explain why this medicine was chosen?",
        "The pharmacist is available to answer questions about the medicine.",
        "A nurse can explain how the dressing is changed.",
    ],
)
def test_discussion_framing_about_the_same_things_is_still_allowed(text: str) -> None:
    assert lint_text(text) == []
