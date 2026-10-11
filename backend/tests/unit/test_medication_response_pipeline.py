"""Medication response through the REAL pipeline (scripted model answers, synthetic text, no provider)."""

import re

import pytest

from tests.journey_cases import answer, finding
from tests.journey_support import Case, fact, run_case, section, texts

pytestmark = pytest.mark.anyio


def fracture_case(*, follow_up: str | None, side_effect: bool = False, extra_lab: bool = False) -> Case:
    pages = [
        "Date: 02 September 2026\nX-ray left wrist: fracture of the distal radius.\n"
        "Tab. Ibuprofen 400 mg three times daily for 5 days, started 02 September 2026\n"
        + ("HbA1c 5.4 % on 02 September 2026\n" if extra_lab else "")
    ]
    doc = [
        fact(
            "imaging_finding",
            "fracture of the distal radius",
            "X-ray left wrist: fracture of the distal radius",
        ),
        fact(
            "medication",
            "Ibuprofen 400 mg three times daily",
            "Tab. Ibuprofen 400 mg three times daily for 5 days, started 02 September 2026",
            value="400",
            unit="mg",
            date="02 September 2026",
        ),
    ]
    if extra_lab:
        doc.append(
            fact(
                "lab_result",
                "HbA1c",
                "HbA1c 5.4 % on 02 September 2026",
                value="5.4",
                unit="%",
                date="02 September 2026",
            )
        )
    own = "My left wrist hurt badly on 1 September 2026."
    own_facts = [
        fact(
            "symptom",
            "left wrist pain was severe",
            "My left wrist hurt badly on 1 September 2026",
            date="1 September 2026",
        )
    ]
    if follow_up:
        own += f" {follow_up}"
        own_facts.append(
            fact(
                "symptom",
                follow_up.split(" on ")[0].rstrip("."),
                follow_up.rstrip("."),
                date=follow_up.split(" on ")[1].rstrip("."),
            )
        )
    if side_effect:
        own += " I felt sick to my stomach on 8 September 2026."
        own_facts.append(
            fact(
                "symptom",
                "nausea after the tablets",
                "I felt sick to my stomach on 8 September 2026",
                date="8 September 2026",
            )
        )
    c = Case(name="fracture", pages=pages, doc_facts=doc, own_text=own, own_facts=own_facts)
    c.specialists = {
        "orthopedics": answer(
            findings=[
                finding(
                    1, "The X-ray report describes a fracture of the distal radius.", [c.doc_ref(1)], "high"
                )
            ]
        )
    }
    return c


async def meds(case: Case) -> tuple[list[dict[str, str]], str]:
    _, results = await run_case(case)
    cards = [i.meta or {} for i in section(results, 3) if (i.meta or {}).get("medicine")]
    whole = " ".join(texts(results, 3) + [str(v) for c in cards for v in c.values()])
    return cards, whole.lower()


async def test_pain_getting_better_is_reported_as_symptom_change_and_never_as_a_healed_fracture() -> None:
    cards, whole = await meds(
        fracture_case(follow_up="My left wrist pain is much less on 10 September 2026.")
    )
    card = next(c for c in cards if "ibuprofen" in c["medicine"].lower())
    assert card["response"] == "Evidence suggests improvement"
    assert "does not show that the injury has healed" in card["response_limit"]
    claim = whole.replace(
        card["response_limit"].lower(), ""
    )  # the limit sentence says the opposite on purpose
    assert not re.search(r"\b(has|have|is|are|been|now) (healed|healing)\b|healing well|fully healed", claim)


async def test_without_any_after_start_description_the_outcome_is_cannot_assess() -> None:
    cards, _ = await meds(fracture_case(follow_up=None))
    card = next(c for c in cards if "ibuprofen" in c["medicine"].lower())
    assert card["response"] == "Cannot assess with available information"


async def test_a_reported_side_effect_is_a_safety_review_item_not_a_benefit_claim() -> None:
    cards, _ = await meds(
        fracture_case(follow_up="My left wrist pain is much less on 10 September 2026.", side_effect=True)
    )
    card = next(c for c in cards if "ibuprofen" in c["medicine"].lower())
    assert card["response"] == "Potential safety concern requiring clinician review"
    assert "do not start, stop or change" in card["response_note"].lower()


async def test_an_unrelated_normal_blood_test_creates_no_medicine_or_diagnosis_claim_and_is_not_shown() -> (
    None
):
    _, results = await run_case(fracture_case(follow_up=None, extra_lab=True))
    shown = " ".join(texts(results, 4)).lower()
    assert "hba1c" not in shown, "an unrelated, unflagged laboratory result is not shown or explained"
    whole = " ".join(texts(results, 3)).lower()
    assert "hba1c" not in whole and "diabet" not in " ".join(texts(results, 2) + texts(results, 8)).lower()


async def test_no_prescription_at_all_says_medicines_cannot_be_assessed_and_never_that_none_were_prescribed() -> (
    None
):
    case = fracture_case(follow_up=None)
    case.pages = ["Date: 02 September 2026\nX-ray left wrist: fracture of the distal radius."]
    case.doc_facts = case.doc_facts[:1]
    _, results = await run_case(case)
    text = " ".join(texts(results, 3)).lower()
    assert "cannot be assessed" in text
    assert (
        "no medicines were prescribed" not in text
        and "not prescribed" not in text
        and "no medicines were found" not in text
    )
