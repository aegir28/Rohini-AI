"""Reviewer output is RE-VERIFIED against what it cites (hardening gap 1).

A reviewer item that cites a perfectly valid claim id can still state a wrong number, an interpretation the record
does not support, or flip an affirmative record into a negative. Citing is not proof: the item is checked with
the same deterministic floor evidence verification uses, and an item that fails is removed."""

import json
from typing import Any

import pytest

from app.ai.types import ModelRequest
from app.orchestration.contracts import SynthesisArtifact
from tests.orch_support import Rig, drive, make_rig

pytestmark = pytest.mark.anyio

GOOD: dict[str, Any] = {
    "text": "Your records show you take Metformin for type 2 diabetes.",
    "kind": "patient_fact",
    "group": "fact",
    "confidence": "high",
    "derived_from": ["cl_general_medicine_fd1"],
}
LAB = "cl_general_medicine_fd2"  # "HbA1c was 8.2 % on 12 March 2026"


def item(
    text: str, derived_from: str = LAB, kind: str = "patient_fact", group: str = "fact"
) -> dict[str, object]:
    return {"text": text, "kind": kind, "group": group, "confidence": "high", "derived_from": [derived_from]}


async def synthesis_after(*items: dict[str, Any]) -> tuple[SynthesisArtifact, Rig]:
    def review(_: ModelRequest) -> str:
        return json.dumps({"items": list(items)})

    rig = await make_rig(responders={"ReviewModelOutput": review})
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "synthesis")
    assert art is not None
    return SynthesisArtifact.model_validate(art.payload), rig


def texts(syn: SynthesisArtifact) -> list[str]:
    return [i.text for i in syn.synthesis.items]


async def test_a_wrong_number_under_a_valid_citation_is_removed() -> None:
    syn, _ = await synthesis_after(GOOD, item("Your HbA1c on 12 March 2026 was 11.9 %."))
    assert syn.produced_by == "model"
    assert not any("11.9" in t for t in texts(syn))
    assert syn.dropped.get("reviewer_number_not_in_source") == 1
    assert any("Metformin" in t for t in texts(syn))  # the supported item stays


async def test_an_invented_number_is_removed_even_when_the_rest_matches() -> None:
    syn, _ = await synthesis_after(
        GOOD, item("Your HbA1c was 8.2 % and your creatinine was 140 on 12 March 2026.")
    )
    assert not any("140" in t for t in texts(syn))
    assert syn.dropped.get("reviewer_number_not_in_source") == 1


async def test_an_interpretation_the_record_does_not_support_is_removed() -> None:
    syn, _ = await synthesis_after(
        GOOD,
        item(
            "Your records suggest advanced cardiomyopathy with reduced ejection performance.",
            kind="interpretation",
            group="interpretation",
        ),
    )
    assert not any("cardiomyopathy" in t for t in texts(syn))
    assert syn.dropped.get("reviewer_not_supported_by_source") == 1


async def test_an_affirmative_record_cannot_be_turned_into_a_negative() -> None:
    syn, _ = await synthesis_after(
        GOOD,
        item("Your records do not show you take Metformin for type 2 diabetes.", "cl_general_medicine_fd1"),
    )
    assert sum("Metformin" in t for t in texts(syn)) == 1  # only the faithful item
    assert syn.dropped.get("reviewer_negation_not_in_source") == 1


async def test_a_fact_that_only_loosely_resembles_its_source_is_removed_but_an_interpretation_may_connect() -> (
    None
):
    loose = "Your records mention a pancreas and diabetes follow-up."
    syn, _ = await synthesis_after(
        GOOD,
        item(loose, "cl_general_medicine_fd1"),
        item(loose, "cl_general_medicine_fd1", "interpretation", "interpretation"),
    )
    assert syn.dropped.get("reviewer_not_supported_by_source", 0) >= 1


async def test_when_every_reviewer_item_fails_the_run_falls_back_to_verified_claims() -> None:
    syn, rig = await synthesis_after(item("Your HbA1c on 12 March 2026 was 11.9 %."))
    assert syn.produced_by == "fallback"
    assert syn.dropped.get("reviewer_number_not_in_source") == 1
    assert any("8.2" in t for t in texts(syn)), "the fallback restates the verified claims, nothing invented"
    steps = await rig.store.step_statuses(rig.run_id)
    assert steps["interim_review"][:2] == ("warning", "reviewer_fallback")


async def test_the_report_never_contains_a_dropped_reviewer_item() -> None:
    _, rig = await synthesis_after(GOOD, item("Your HbA1c on 12 March 2026 was 11.9 %."))
    report = await rig.service.final_report(rig.run_id)
    assert report is not None
    assert "11.9" not in json.dumps(report.model_dump(mode="json"))


async def test_faithful_items_pass_untouched_so_the_check_is_not_a_silent_fallback() -> None:
    syn, _ = await synthesis_after(GOOD, item("Your HbA1c on 12 March 2026 was 8.2 %."))
    assert syn.produced_by == "model" and syn.dropped == {}
    assert sum("HbA1c" in t or "Metformin" in t for t in texts(syn)) == 2
