"""The progress bar follows how long the stages take, not how many there are.

Counting finished stages made it crawl: the specialist wait is about a third of a run yet one stage of eighteen. Each stage
has a `weight` (seconds it adds to a typical run) in registry/workflows.yaml; progress is the finished weight over the
total. It is real progress (it moves when something finishes), it never goes down, and it never reaches 1 by itself."""

import dataclasses
from typing import Any

import pytest

from app.orchestration.progress import weighted_progress
from app.orchestration.workflows import WorkflowRegistry
from tests.orch_support import drive, make_rig
from tests.unit.test_specialist_resilience import advance_to_fanout

pytestmark = pytest.mark.anyio


# ── the arithmetic ──────────────────────────────────────────────────────────────────────────────────────
def test_progress_is_the_finished_weight_over_the_total() -> None:
    weights = {"a": 1, "b": 3, "c": 0, "d": 6}
    assert weighted_progress({"a": "done", "b": "pending"}, weights) == pytest.approx(0.1)
    assert weighted_progress({"a": "done", "b": "done", "c": "skipped"}, weights) == pytest.approx(0.4)
    assert weighted_progress({k: "done" for k in weights}, weights) == pytest.approx(1.0)


def test_a_warning_and_a_skip_count_as_finished_but_running_and_failed_do_not() -> None:
    weights = {"a": 2, "b": 2, "c": 2, "d": 2}
    statuses = {"a": "warning", "b": "skipped", "c": "running", "d": "failed"}
    assert weighted_progress(statuses, weights) == pytest.approx(0.5)


def test_a_running_stage_can_be_given_a_share_of_its_own_weight() -> None:
    weights = {"a": 1, "wait": 8, "z": 1}
    assert weighted_progress({"a": "done", "wait": "pending"}, weights, {"wait": 0.5}) == pytest.approx(0.5)
    # a stage that is already finished is not counted twice, and a share is clamped to 0..1
    assert weighted_progress({"a": "done", "wait": "done"}, weights, {"wait": 0.5}) == pytest.approx(0.9)
    assert weighted_progress({"a": "done", "wait": "running"}, weights, {"wait": 9}) == pytest.approx(0.9)


def test_with_no_weights_it_is_the_share_of_finished_stages_as_before() -> None:
    assert weighted_progress({"a": "done", "b": "pending", "c": "done", "d": "pending"}, {}) == 0.5
    assert weighted_progress({}, {}) == 0.0


# ── the weights themselves ───────────────────────────────────────────────────────────────────────────────
def test_every_stage_has_a_weight_and_the_specialist_wait_is_the_biggest_share() -> None:
    reg = WorkflowRegistry.from_file()
    for wid, weights in reg.progress_weights().items():
        assert set(weights) == {s.id for s in reg.get(wid).stages}
        assert all(w >= 0 for w in weights.values())
        total = sum(weights.values())
        assert total > 0
        assert max(weights, key=lambda k: weights[k]) == "specialist_collect"
        assert weights["specialist_collect"] / total > 0.3, (
            "the wait is a third of a run: that is why it is weighted"
        )
    full = reg.progress_weights()["case_analysis"]
    assert 100 <= sum(full.values()) <= 250, "about the length of a real run, in seconds"


# ── through a real run (in memory) ───────────────────────────────────────────────────────────────────────
async def test_a_run_reaches_the_end_without_ever_going_down() -> None:
    rig = await make_rig()
    seen: list[float] = []
    original = rig.store.set_step

    async def watch(run_id: Any, stage_id: str, status: str, **kw: Any) -> None:
        await original(run_id, stage_id, status, **kw)
        seen.append(rig.store.runs[run_id].progress)

    rig.store.set_step = watch  # type: ignore[method-assign]
    await drive(rig)
    assert seen == sorted(seen), "never goes down"
    assert seen[-1] == pytest.approx(1.0)
    weights = rig.store.progress_weights["case_analysis"]
    assert weights["prescription_evidence"] == 0 and weights["interim_assessment"] == 0


async def test_each_specialist_that_finishes_moves_the_bar_during_the_wait_and_never_to_the_end() -> None:
    rig = await make_rig(enabled=("general_medicine", "medication_safety", "cardiology"))
    await advance_to_fanout(rig)
    run_id, store = rig.run_id, rig.store
    before = store.runs[run_id].progress
    plan = await rig.service.fanout_plan(run_id, "specialist_fanout")
    assert len(plan.items) >= 3
    steps: list[float] = []
    for item in plan.items:
        await rig.service.run_item(run_id, "specialist_fanout", item.id)
        steps.append(store.runs[run_id].progress)
    assert steps == sorted(steps) and len(set(steps)) == len(steps), "each specialist moves it"
    assert steps[0] > before
    assert steps[-1] < 0.99, "only finishing the stages closes the bar"
    weights = store.progress_weights["case_analysis"]
    wait_share = weights["specialist_collect"] / sum(weights.values())
    assert steps[-1] - before == pytest.approx(wait_share, abs=0.01), (
        "the whole wait was credited, item by item"
    )
    await rig.service.run_stage(run_id, "specialist_collect")
    assert store.runs[run_id].progress >= steps[-1]


async def test_the_bar_never_goes_down_and_a_finished_run_is_left_alone() -> None:
    rig = await make_rig()
    await rig.service.begin(rig.run_id)
    store, run_id = rig.store, rig.run_id
    await store.raise_progress(run_id, 0.5)
    await store.raise_progress(run_id, 0.2)
    assert store.runs[run_id].progress == 0.5
    await store.raise_progress(run_id, 3)
    assert store.runs[run_id].progress == 0.99
    store.runs[run_id].progress = 0.4
    store.runs[run_id].record = dataclasses.replace(store.runs[run_id].record, status="complete")
    await store.raise_progress(run_id, 0.9)
    assert store.runs[run_id].progress == 0.4


async def test_a_failing_progress_write_never_fails_a_specialist() -> None:
    rig = await make_rig(enabled=("general_medicine", "medication_safety"))
    await advance_to_fanout(rig)

    async def boom(run_id: Any, progress: float) -> None:
        raise RuntimeError("database hiccup")

    rig.store.raise_progress = boom  # type: ignore[method-assign]
    plan = await rig.service.fanout_plan(rig.run_id, "specialist_fanout")
    for item in plan.items:
        result = await rig.service.run_item(rig.run_id, "specialist_fanout", item.id)
        assert result.status in {"ok", "unavailable", "skipped"}
    stage = await rig.service.run_stage(rig.run_id, "specialist_collect")
    assert stage.status in {"ok", "warning", "unavailable"}
