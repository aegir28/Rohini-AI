"""Orchestration corrections: a safety-lint rejection is re-asked once (not fatal), the Interim Doctor's reconciliation is
chunked and honest when a chunk fails, and the diagnostics carry timing and reasons without any content.

Offline: the provider is a scripted fake. These tests show what the service does with provider answers, they are not
live-provider tests."""

import json
import logging
from typing import Any

import pytest

from app.orchestration import interim_doctor as interim
from app.orchestration.service import COMPARISON_CHUNK_ITEMS
from tests.journey_cases import diabetes_case
from tests.journey_support import run_case
from tests.orch_support import drive, make_rig, specialist_json

pytestmark = pytest.mark.anyio

UNSAFE = "You have a fracture that is definitely healing badly."


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


# ── Anesthesiology-style loss: one over-certain sentence used to end the specialist for good ──────────────────
async def test_a_safety_lint_rejection_is_reasked_once_and_the_rewrite_is_accepted() -> None:
    calls: list[int] = []

    def respond(_: Any) -> str:
        calls.append(1)
        return specialist_json(statement=UNSAFE if len(calls) == 1 else None)

    rig = await make_rig(responders={"SpecialistModelOutput:general": respond})
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "general_medicine")
    assert art is not None
    assert art.payload["status"] == "ok", art.payload
    assert len(calls) == 2  # exactly one bounded re-ask
    second = [r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"][1]
    assert "unsafe_wording" in "".join(
        m.content for m in second.messages
    )  # the correction names the rule, not the text
    assert "definitely healing badly" not in "".join(m.content for m in second.messages)


async def test_a_specialist_that_stays_unsafe_after_the_reask_is_unavailable_and_never_counted() -> None:
    rig = await make_rig(
        responders={"SpecialistModelOutput:general": lambda _: specialist_json(statement=UNSAFE)}
    )
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "general_medicine")
    assert art is not None and art.payload["status"] == "unavailable"
    assert art.payload["reason_code"] == "unsafe_output"
    assert (
        len([r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"]) == 2 + 1
    )  # +1 medicine


async def test_the_rejection_log_carries_the_rule_and_timing_but_no_patient_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    rig = await make_rig(
        responders={"SpecialistModelOutput:general": lambda _: specialist_json(statement=UNSAFE)}
    )
    await drive(rig)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "definitive_diagnosis" in text or "unsupported_certainty" in text
    assert "specialist_timing" in text and "duration_ms=" in text
    assert "definitely healing" not in text and "You have a fracture" not in text


# ── the Interim Doctor's reconciliation ──────────────────────────────────────────────────────────────────────
def test_chunks_cover_every_item_exactly_once() -> None:
    items = list(range(30))
    chunks = interim.chunked(items, COMPARISON_CHUNK_ITEMS)
    assert [x for c in chunks for x in c] == items
    assert all(len(c) <= COMPARISON_CHUNK_ITEMS for c in chunks)
    assert interim.chunked([], 12) == [[]]


def test_merging_keeps_every_stance_and_drops_a_repeated_point() -> None:
    a = interim.ComparisonModelOutput(
        stances=[interim.ItemStance(item_id="syn_1", stance="agrees", reasoning="Fits the record.")],
        revisions=[
            interim.AssessmentRevision(text="Widen the differential.", reason="A specialist's point.")
        ],
        unresolved=[interim.Unresolved(text="Healing is unknown.", what_would_resolve="The original X-ray.")],
    )
    b = interim.ComparisonModelOutput(
        stances=[
            interim.ItemStance(item_id="syn_2", stance="disagrees", reasoning="Goes beyond the record.")
        ],
        revisions=[interim.AssessmentRevision(text="widen  the differential.", reason="Same point.")],
        unresolved=[],
    )
    merged = interim.merge_comparisons([a, b])
    assert [s.item_id for s in merged.stances] == ["syn_1", "syn_2"]
    assert len(merged.revisions) == 1 and len(merged.unresolved) == 1


async def test_a_large_case_is_reconciled_in_several_calls_and_every_item_gets_a_stance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.orchestration.service.COMPARISON_CHUNK_ITEMS", 2)  # the scripted case is small
    seen: list[list[str]] = []

    def comparison(request: Any) -> str:
        body = request.messages[-1].content
        items = [i["id"] for i in json.loads(body)["synthesis_items"]]
        seen.append(items)
        return json.dumps(
            {
                "stances": [
                    {"item_id": i, "stance": "agrees", "reasoning": "Matches the record."} for i in items
                ],
                "revisions": [],
                "unresolved": [],
            }
        )

    rig, _ = await run_case(diabetes_case(), extra_responders={"ComparisonModelOutput": comparison})
    art = await rig.store.get_artifact(rig.run_id, "interim_comparison")
    assert art is not None and art.payload["status"] == "ok"
    assert len(seen) > 1, "the case has more than one chunk of items"
    assert all(len(c) <= 2 for c in seen)
    asked = [i for c in seen for i in c]
    assert len(asked) == len(set(asked))  # no item asked twice
    assert {s["item_id"] for s in art.payload["comparison"]["stances"]} == set(asked)
    assert art.payload["items_unreconciled"] == 0


async def test_a_chunk_that_cannot_be_answered_is_reported_not_papered_over(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.orchestration.service.COMPARISON_CHUNK_ITEMS", 2)
    distinct: list[tuple[str, ...]] = []

    def comparison(request: Any) -> str:
        items = tuple(i["id"] for i in json.loads(request.messages[-1].content)["synthesis_items"])
        if items not in distinct:
            distinct.append(items)
        if distinct.index(items) == 1:  # the second chunk never validates, however many times it is asked
            return "not json"
        return json.dumps(
            {
                "stances": [
                    {"item_id": i, "stance": "agrees", "reasoning": "Matches the record."} for i in items
                ],
                "revisions": [],
                "unresolved": [],
            }
        )

    rig, results = await run_case(diabetes_case(), extra_responders={"ComparisonModelOutput": comparison})
    art = await rig.store.get_artifact(rig.run_id, "interim_comparison")
    assert art is not None
    assert art.payload["items_unreconciled"] > 0
    assert len(art.payload["comparison"]["stances"]) + art.payload["items_unreconciled"] >= 1
    assert results.report is not None
    spec = " ".join(i.text for s in results.report.sections if s.number == 7 for i in s.items)
    assert "compared all but" in spec  # the report says the comparison is incomplete


async def test_when_no_chunk_can_be_answered_the_reconciliation_is_unavailable_with_a_reason() -> None:
    rig, results = await run_case(
        diabetes_case(), extra_responders={"ComparisonModelOutput": lambda _: "not json"}
    )
    art = await rig.store.get_artifact(rig.run_id, "interim_comparison")
    assert art is not None and art.payload["status"] == "unavailable"
    assert art.payload["reason_code"] == "comparison_schema_validation_failed"
    assert results.report is not None
    assert "could not finish comparing" in " ".join(i.text for s in results.report.sections for i in s.items)
