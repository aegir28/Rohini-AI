"""A run ends once, in a correct final state, whatever happened to the worker or the provider: a whole-provider outage
ends it (failed, one failure transition so one refund), a killed worker's run is resumed and finished by another
sweep, and a stalled worker finishing after the watchdog changes nothing."""

import uuid

import pytest

from app.ai.types import ModelRequest, ProviderUnavailableError
from app.orchestration.runner import LocalRunner, RunnerConfig
from app.orchestration.store import InMemoryOrchestrationStore
from tests.orch_support import Rig, make_rig

pytestmark = pytest.mark.anyio


class FailureCounter(InMemoryOrchestrationStore):
    """What the credit refund hangs on: counts how many times a run actually transitions to `failed`."""

    def __init__(self) -> None:
        super().__init__()
        self.failed_transitions: dict[uuid.UUID, int] = {}

    async def finish_run(
        self, run_id: uuid.UUID, status: str, failure: dict[str, str] | None, warnings: list[str]
    ) -> None:
        before = self.runs[run_id].record.status
        await super().finish_run(run_id, status, failure, warnings)
        if before in ("queued", "running") and status == "failed":
            self.failed_transitions[run_id] = self.failed_transitions.get(run_id, 0) + 1


async def _rig() -> Rig:
    rig = await make_rig()
    counter = FailureCounter()
    counter.inputs, counter.runs, counter.created, counter.touched = (
        rig.store.inputs,
        rig.store.runs,
        rig.store.created,
        rig.store.touched,
    )
    counter.artifacts = rig.store.artifacts
    rig.service._store = counter
    rig.store = counter  # type: ignore[assignment]
    return rig


async def test_a_total_provider_outage_ends_the_run_in_a_final_state_once() -> None:
    rig = await _rig()

    async def down(request: ModelRequest) -> object:
        raise ProviderUnavailableError()

    rig.provider.complete = down  # type: ignore[method-assign]
    runner = LocalRunner(rig.service, rig.store, RunnerConfig(hard_deadline_seconds=30.0))
    await runner.start(rig.run_id)
    await runner.wait(rig.run_id)
    run = await rig.store.get_run(rig.run_id)
    assert run is not None and run.status in ("failed", "partial")  # never queued/running, never complete
    steps = await rig.store.step_statuses(rig.run_id)
    assert not any(v[0] == "running" for v in steps.values())
    assert rig.store.failed_transitions.get(rig.run_id, 0) == (1 if run.status == "failed" else 0)  # type: ignore[attr-defined]


async def test_a_killed_worker_leaves_a_run_another_sweep_finishes_without_a_second_failure() -> None:
    rig = await _rig()
    await rig.service.begin(rig.run_id)
    await rig.service.run_stage(rig.run_id, "intake_safety")  # ...and the process dies here
    rig.store.touched[rig.run_id] -= 300
    runner = LocalRunner(
        rig.service, rig.store, RunnerConfig(hard_deadline_seconds=60.0, watchdog_stall_seconds=30.0)
    )
    assert await runner.sweep() == [(rig.run_id, "resumed")]
    await runner.wait(rig.run_id)
    run = await rig.store.get_run(rig.run_id)
    assert run is not None and run.status in ("complete", "partial")
    assert await runner.sweep() == []  # nothing left to act on
    assert rig.store.failed_transitions.get(rig.run_id, 0) == 0  # type: ignore[attr-defined]


async def test_a_stalled_worker_finishing_after_the_watchdog_changes_nothing() -> None:
    rig = await _rig()
    await rig.service.begin(rig.run_id)
    runner = LocalRunner(
        rig.service, rig.store, RunnerConfig(hard_deadline_seconds=60.0, watchdog_stall_seconds=30.0)
    )
    runner._resumed.add(rig.run_id)
    rig.store.touched[rig.run_id] -= 300
    await runner.sweep()  # the watchdog finalises the run
    ended = await rig.store.get_run(rig.run_id)
    assert ended is not None and ended.status in ("partial", "failed")
    await rig.service.finish(rig.run_id)  # the stalled worker wakes and finishes too
    await rig.store.finish_run(rig.run_id, "failed", {"code": "late", "title": "x", "body": "x"}, [])
    again = await rig.store.get_run(rig.run_id)
    assert again is not None and again.status == ended.status
    assert rig.store.failed_transitions.get(rig.run_id, 0) <= 1  # type: ignore[attr-defined]
