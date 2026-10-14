"""Every claim in a medication review is grounded in the case's own record. A claim that contradicts the record is
refused (after one correction), never silently accepted and never silently repaired."""

import json
from typing import Any

import pytest

from tests.orch_support import F_MED, drive, make_rig, specialist_json

pytestmark = pytest.mark.anyio
# The record (orch_support): "Metformin 500 mg twice daily" -> dose "500 mg", frequency "twice daily"; no purpose, no
# duration. The quoted item does not state a purpose.


def _value(status: str, value: str | None = None) -> dict[str, Any]:
    return {"status": status, **({"value": value} if value else {})}


def _review(**fields: Any) -> dict[str, Any]:
    body = json.loads(specialist_json(medication=True))["medication_review"]
    body["medicines"][0].update(fields)
    body["medicines"][0]["purpose"] = fields.get("purpose", _value("not_documented"))
    return dict(body)


async def _run(review: dict[str, Any]) -> tuple[dict[str, Any], int]:
    body = json.loads(specialist_json(medication=True))
    body["medication_review"] = review
    rig = await make_rig(responders={"SpecialistModelOutput:medication": lambda _: json.dumps(body)})
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "medication_safety")
    assert art is not None
    asked = sum(
        1 for r in rig.provider.requests if "medicine perspective" in "\n".join(m.content for m in r.messages)
    )
    return dict(art.payload), asked


async def test_a_review_that_matches_the_record_is_accepted() -> None:
    payload, asked = await _run(_review())
    assert payload["status"] == "ok" and asked == 1


@pytest.mark.parametrize(
    "claim",
    [
        {"dose": _value("documented", "50 mg")},  # wrong dose
        {"dose": _value("documented", "5000 mg")},
        {"frequency": _value("documented", "once daily")},  # wrong frequency
        {"duration": _value("documented", "for 10 years")},  # a duration the record never states
        {"purpose": _value("documented", "high blood pressure")},  # a purpose the record never states
        {"dose": _value("not_documented")},  # says the record is silent where it is not
        {"frequency": _value("not_documented")},
        {"dose": _value("unclear")},  # one clear value in the record is not "unclear"
    ],
)
async def test_a_claim_that_contradicts_the_record_is_refused_after_one_correction(
    claim: dict[str, Any],
) -> None:
    payload, asked = await _run(_review(**claim))
    assert payload["status"] == "unavailable" and payload["reason_code"] == "invalid_medication_review"
    assert asked == 2, "one answer and exactly one correction"


async def test_the_correction_names_the_rule_and_none_of_the_rejected_values() -> None:
    body = json.loads(specialist_json(medication=True))
    body["medication_review"] = _review(dose=_value("documented", "50 mg"))
    rig = await make_rig(responders={"SpecialistModelOutput:medication": lambda _: json.dumps(body)})
    await drive(rig)
    sent = [
        r for r in rig.provider.requests if "medicine perspective" in "\n".join(m.content for m in r.messages)
    ]
    correction = " ".join(m.content for m in sent[-1].messages)
    assert "medication_conflicts_record" in correction and "contradicts the record" in correction
    first = " ".join(m.content for m in sent[0].messages)
    assert "50 mg" not in correction.replace(first, "")


async def test_the_units_may_be_spaced_differently_but_the_value_may_not_differ() -> None:
    ok, _ = await _run(_review(dose=_value("documented", "500mg")))
    assert ok["status"] == "ok"
    ok2, _ = await _run(_review(frequency=_value("documented", "Twice daily.")))
    assert ok2["status"] == "ok"


async def test_a_medicine_missing_from_the_review_is_refused() -> None:
    review = _review()
    review["medicines"] = []
    payload, _ = await _run(review)
    assert payload["status"] == "unavailable" and payload["reason_code"] == "invalid_medication_review"


async def test_a_medicine_that_is_not_in_the_record_is_refused() -> None:
    review = _review()
    review["medicines"][0]["fact_refs"] = ["f_not_in_this_case_1"]
    payload, _ = await _run(review)
    assert payload["status"] == "unavailable" and payload["reason_code"] == "invalid_medication_review"


@pytest.mark.parametrize(
    "text",
    [
        "Stop taking Metformin now.",
        "You should increase your dose of Metformin.",
        "Switch to another medicine instead.",
        "The prescriber is wrong about this dose.",
    ],
)
async def test_unsafe_medication_language_is_refused(text: str) -> None:
    review = _review()
    review["discussion_points"][0]["text"] = text
    payload, _ = await _run(review)
    assert payload["status"] == "unavailable"
    assert text not in json.dumps(payload)


async def test_the_fact_reference_used_by_the_tests_is_the_real_one() -> None:
    assert _review()["medicines"][0]["fact_refs"] == [F_MED]
