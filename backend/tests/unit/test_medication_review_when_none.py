"""Live validation finding: with a real model, `medication_safety` was unavailable on a case with no medicine,
because the model was never shown the shape of `medication_review.v1` and returned null / {} / an incomplete dict.

The prompt now spells the shape out; the backend completes ONLY an empty review of a case that documents no
medicine (fixed schema version, the model's own limitation or one fixed sentence) and invents nothing else."""

import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.orchestration.medication_shape import NO_MEDICINES_LIMITATION
from app.orchestration.medication_shape import review_when_no_medicines as _review_when_no_medicines
from app.orchestration.promptstore import load
from app.schemas.medication_review import MedicationReview
from tests.journey_support import quiet
from tests.orch_support import drive, make_rig, specialist_json

pytestmark = pytest.mark.anyio

NO_MED_TEXT = "My knee has been sore for two weeks and I would like a second opinion."


def _no_facts(_: Any) -> str:
    return json.dumps({"facts": []})


def _medication_answer(review: Any) -> str:
    body = quiet()
    if review is not ...:
        body["medication_review"] = review
    return json.dumps(body)


async def _run(review: Any) -> dict[str, Any]:
    rig = await make_rig(
        concern=NO_MED_TEXT,
        pdf_document=False,
        responders={
            "FactsModelOutput": _no_facts,
            "SpecialistModelOutput:general": lambda _: json.dumps(quiet()),
            "SpecialistModelOutput:medication": lambda _: _medication_answer(review),
        },
    )
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "medication_safety")
    assert art is not None
    return dict(art.payload)


@pytest.mark.parametrize(
    "review", [..., None, {}, {"medicines": [], "concerns": []}, {"schema_version": "medication_review.v1"}]
)
async def test_an_empty_review_on_a_case_without_medicines_is_completed_not_unavailable(review: Any) -> None:
    payload = await _run(review)
    assert payload["status"] == "ok", payload
    got = MedicationReview.model_validate(payload["report"]["extensions"]["medication_review"])
    assert got.medicines == [] and got.concerns == [] and got.discussion_points == []
    assert got.limitations == [NO_MEDICINES_LIMITATION]


async def test_the_models_own_limitations_are_kept() -> None:
    payload = await _run({"limitations": ["Nothing was listed to review."]})
    assert payload["status"] == "ok"
    assert payload["report"]["extensions"]["medication_review"]["limitations"] == [
        "Nothing was listed to review."
    ]


async def test_a_review_that_invents_a_medicine_on_a_no_medicine_case_is_still_refused() -> None:
    invented = json.loads(specialist_json(medication=True))["medication_review"]
    payload = await _run(invented)
    # The medicine cites a fact that is not in this case: the strict contract still rejects it.
    assert payload["status"] == "unavailable"
    assert payload["reason_code"] == "invalid_medication_review"


async def test_a_malformed_review_that_names_things_is_not_repaired() -> None:
    payload = await _run({"concerns": [{"id": "c1"}]})
    assert payload["status"] == "unavailable" and payload["reason_code"] == "invalid_medication_review"


async def test_a_case_with_a_medicine_is_never_completed_by_the_backend() -> None:
    rig = await make_rig(
        responders={
            "SpecialistModelOutput:medication": lambda _: _medication_answer(None),
        }
    )
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "medication_safety")
    assert art is not None
    assert (
        art.payload["status"] == "unavailable" and art.payload["reason_code"] == "invalid_medication_review"
    )


def test_the_helper_changes_nothing_when_a_medicine_is_documented() -> None:
    case: Any = SimpleNamespace(medications=[object()])  # the helper reads only `medications`
    assert _review_when_no_medicines(None, case) is None
    assert _review_when_no_medicines({"x": 1}, case) == {"x": 1}
    empty: Any = SimpleNamespace(medications=[])
    assert _review_when_no_medicines(None, empty) is not None


def test_the_prompt_defines_the_whole_shape_and_the_empty_example() -> None:
    text = load("medication_addendum").text
    for needle in (
        "medication_review.v1",
        "schema_version",
        "medicines",
        "concerns",
        "discussion_points",
        "missing_information",
        "limitations",
        "at least one sentence",
        "NO medicine is documented",
        '"medicines": []',
    ):
        assert needle in text, needle
    example = text[text.index('{"schema_version"') :].split("\n")[0]
    MedicationReview.model_validate(json.loads(example))  # the empty example is itself a valid review
