"""Reuse of an unchanged specialist's answer from the baseline run: only when the input is exactly the same, never for
the medication specialist, always re-checked, and never at the cost of a fresh answer when anything differs."""

import dataclasses
import json
from typing import Any

import pytest

from app.orchestration import reuse
from app.orchestration.contracts import SpecialistArtifact
from tests.orch_support import drive, make_rig
from tests.unit.test_reanalysis import again

pytestmark = pytest.mark.anyio


def specialist_calls(rig) -> list[str]:  # type: ignore[no-untyped-def]
    """Which specialists the model was asked for (the prompt names the perspective)."""
    out = []
    for r in rig.provider.requests:
        if r.schema_name == "SpecialistModelOutput":
            text = "\n".join(m.content for m in r.messages)
            out.append("medication_safety" if "medicine perspective" in text else "general_medicine")
    return out


def stored(rig, kind: str, key: str):  # type: ignore[no-untyped-def]
    return rig.store.artifacts.get((rig.run_id, kind, key))


# ── the fingerprint ──────────────────────────────────────────────────────────────────────────────
BASE: dict[str, Any] = dict(
    system="rules",
    segments=[("template", "a"), ("free_text", "case")],
    schema_name="SpecialistModelOutput",
    wire_schema=None,
    tier=1,
    model_id="m1",
    agent_version="1",
)


def test_the_fingerprint_changes_with_anything_the_model_would_be_sent() -> None:
    base = reuse.fingerprint(**BASE)
    assert reuse.fingerprint(**BASE) == base
    for change in (
        {"system": "rules2"},
        {"segments": [("template", "a"), ("free_text", "case!")]},
        {"segments": [("free_text", "a"), ("free_text", "case")]},  # same text, different kind
        {"segments": [("template", "case"), ("free_text", "a")]},  # same parts, other order
        {"schema_name": "Other"},
        {"wire_schema": {"x": 1}},
        {"tier": 2},
        {"model_id": "m2"},
        {"agent_version": "2"},
    ):
        assert reuse.fingerprint(**{**BASE, **change}) != base, change


def test_parts_cannot_bleed_into_each_other() -> None:
    a = reuse.fingerprint(**{**BASE, "segments": [("template", "ab"), ("template", "c")]})
    b = reuse.fingerprint(**{**BASE, "segments": [("template", "a"), ("template", "bc")]})
    assert a != b


def test_the_stored_record_holds_a_hash_and_versions_only() -> None:
    rec = reuse.record(reuse.fingerprint(**BASE), "1")
    assert set(rec) == {"hash", "agent_version", "fingerprint_version"} and len(rec["hash"]) == 64
    assert (
        reuse.matches(rec, rec["hash"]) and not reuse.matches(rec, "0" * 64) and not reuse.matches(None, "x")
    )


# ── on a real re-analysis ────────────────────────────────────────────────────────────────────────
async def test_an_unchanged_specialist_is_reused_and_the_medication_one_is_asked_again() -> None:
    first = await make_rig()
    await drive(first)
    assert sorted(specialist_calls(first)) == ["general_medicine", "medication_safety"]
    second = await again(first, "quick", None, key="reuse-01")
    assert specialist_calls(second) == ["medication_safety"], "only the medication specialist asked the model"
    art = SpecialistArtifact.model_validate(stored(second, "specialist", "general_medicine").payload)
    assert art.status == "ok" and art.report is not None
    # the reused answer belongs to the NEW run
    assert (
        art.report.run_id == str(second.run_id)
        and art.report.id == f"sr_general_medicine_{str(second.run_id)[:8]}"
    )
    old = SpecialistArtifact.model_validate(stored(first, "specialist", "general_medicine").payload)
    assert [f.statement for f in art.report.findings] == [f.statement for f in old.report.findings]  # type: ignore[union-attr]


async def test_the_reused_run_records_its_input_so_the_next_review_can_reuse_it_too() -> None:
    first = await make_rig()
    await drive(first)
    second = await again(first, "quick", None, key="reuse-02")
    assert stored(second, reuse.KIND, "general_medicine") is not None
    assert stored(second, reuse.KIND, "medication_safety") is None, (
        "the medication specialist is never reused"
    )
    third = await again(second, "quick", None, key="reuse-03")
    assert specialist_calls(third) == ["medication_safety"]


async def test_a_note_changes_what_every_specialist_is_sent_so_nobody_is_reused() -> None:
    first = await make_rig()
    await drive(first)
    second = await again(first, "quick", "I forgot to say I travelled last week.", key="reuse-04")
    assert sorted(specialist_calls(second)) == ["general_medicine", "medication_safety"]


async def test_a_first_run_has_nothing_to_reuse_and_records_its_input() -> None:
    first = await make_rig()
    await drive(first)
    assert stored(first, reuse.KIND, "general_medicine") is not None
    assert len(specialist_calls(first)) == 2


async def test_a_baseline_answer_that_was_not_usable_is_never_reused() -> None:
    first = await make_rig()
    await drive(first)
    key = (first.run_id, "specialist", "general_medicine")
    art = first.store.artifacts[key]
    bad = {**art.payload, "status": "unavailable", "reason_code": "item_deadline_exceeded", "report": None}
    first.store.artifacts[key] = dataclasses.replace(art, payload=bad)
    second = await again(first, "quick", None, key="reuse-05")
    assert "general_medicine" in specialist_calls(second)


async def test_a_reused_answer_that_now_fails_the_safety_lint_is_refused_and_the_model_is_asked() -> None:
    first = await make_rig()
    await drive(first)
    key = (first.run_id, "specialist", "general_medicine")
    art = first.store.artifacts[key]
    payload = json.loads(json.dumps(art.payload))
    payload["report"]["findings"][0]["statement"] = "You should stop taking metformin today."  # a directive
    first.store.artifacts[key] = dataclasses.replace(art, payload=payload)
    second = await again(first, "quick", None, key="reuse-06")
    assert "general_medicine" in specialist_calls(second), "unsafe text is never carried into a new review"
    new = SpecialistArtifact.model_validate(stored(second, "specialist", "general_medicine").payload)
    assert new.report is not None and "stop taking" not in json.dumps(new.report.model_dump())


async def test_a_different_input_record_means_a_fresh_answer() -> None:
    first = await make_rig()
    await drive(first)
    key = (first.run_id, reuse.KIND, "general_medicine")
    art = first.store.artifacts[key]
    other = {**art.payload, "hash": "0" * 64}
    first.store.artifacts[key] = dataclasses.replace(art, payload=other)
    second = await again(first, "quick", None, key="reuse-07")
    assert "general_medicine" in specialist_calls(second)


async def test_failing_to_save_the_input_record_never_fails_the_specialist() -> None:
    first = await make_rig()
    real = first.store.put_artifact

    async def flaky(run_id, kind, key, *a, **k):  # type: ignore[no-untyped-def]
        if kind == reuse.KIND:
            raise RuntimeError("db hiccup")
        return await real(run_id, kind, key, *a, **k)

    first.store.put_artifact = flaky  # type: ignore[method-assign]
    await drive(first)
    art = SpecialistArtifact.model_validate(stored(first, "specialist", "general_medicine").payload)
    assert art.status == "ok"
