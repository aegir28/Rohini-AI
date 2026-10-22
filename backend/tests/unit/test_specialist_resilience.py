"""One specialist work item under transient failure, slowness and lateness.

A transient provider failure (429, unavailable, timeout) is retried for the same specialist, inside its time, and is
never stored as a result before the retries are used up. Content failures are not transient: a validation failure gets
its one re-ask, a safety-lint failure gets none. The backend always answers before n8n would give up, the collect stage
waits for items still running, and a result that arrives after the roster is closed is discarded visibly: a late
success is never silently replaced by `not_run`."""

import asyncio
import logging
from typing import Any

import pytest

from app.ai.types import (
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.orchestration import service as service_module
from app.orchestration.policy import Specialists
from tests.orch_support import Rig, drive, specialist_json
from tests.unit.test_all_specialists import (
    EXPECTED,
    IDS,
    Behaviour,
    Rigged,
    artifacts,
    bad_refs_json,
    build,
)

pytestmark = pytest.mark.anyio

TARGET = "hepatology"


def raising(error: Exception, times: int) -> Behaviour:
    """Fail the first `times` provider calls with `error`, then answer validly."""

    def respond(n: int) -> str:
        if n <= times:
            raise error
        return specialist_json()

    return respond


class Pauses:
    def __init__(self) -> None:
        self.seconds: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)


async def with_pauses(behaviour: dict[str, Behaviour], **policy: Any) -> tuple[Rigged, Pauses]:
    state = await build(behaviour)
    if policy:
        svc = state.rig.service
        svc._policy = svc._policy.model_copy(
            update={"specialists": Specialists.model_validate(svc._policy.specialists.model_dump() | policy)}
        )
    pauses = Pauses()
    state.rig.service._sleep = pauses
    return state, pauses


# ── transient failures: retried, never cached as a result ─────────────────────────────────────────────
@pytest.mark.parametrize(
    ("error", "gateway_attempts"),
    [
        (
            ProviderRateLimitedError(retry_after_s=None),
            3,
        ),  # 429: the gateway's 3 attempts, then one more round
        (ProviderUnavailableError(), 3),  # 502/503: the same
        (
            ProviderTimeoutError(),
            1,
        ),  # a timeout is ambiguous: the gateway makes one attempt, then one more round
    ],
)
async def test_a_transient_failure_is_retried_for_the_same_specialist_and_then_succeeds(
    error: Exception, gateway_attempts: int
) -> None:
    state, pauses = await with_pauses({TARGET: raising(error, gateway_attempts)})
    await drive(state.rig)
    art = (await artifacts(state))[TARGET]
    assert art.status == "ok" and art.report is not None and art.report.specialist == TARGET
    assert state.calls[TARGET] == gateway_attempts + 1
    assert pauses.seconds == [8], "one pause (transient_backoff_seconds) before the second round"
    assert len(await artifacts(state)) == 51 and all(
        a.status == "ok" for a in (await artifacts(state)).values()
    )


async def test_a_repeated_transient_failure_ends_in_one_bounded_unavailable_result() -> None:
    state, pauses = await with_pauses(
        {TARGET: raising(ProviderRateLimitedError(retry_after_s=None), 10_000)}, item_timeout_seconds=300
    )
    result = await drive(state.rig)
    art = (await artifacts(state))[TARGET]
    assert art.status == "unavailable" and art.report is None and art.reason_code == "retries_exhausted"
    assert state.calls[TARGET] == 3 * 3, "1 + max_transient_retries(2) rounds of 3 gateway attempts: bounded"
    assert pauses.seconds == [8, 16], "growing pauses, two of them"
    assert sum(1 for a in (await artifacts(state)).values() if a.status == "ok") == 50
    assert result["finish"] == "partial"


async def test_the_retry_count_is_a_policy_setting_and_zero_turns_it_off() -> None:
    state, pauses = await with_pauses(
        {TARGET: raising(ProviderUnavailableError(), 10_000)}, max_transient_retries=0
    )
    await drive(state.rig)
    assert state.calls[TARGET] == 3 and pauses.seconds == []
    assert (await artifacts(state))[TARGET].status == "unavailable"


async def test_no_retry_starts_when_a_whole_attempt_no_longer_fits_in_the_items_time() -> None:
    state, pauses = await with_pauses(
        {TARGET: raising(ProviderUnavailableError(), 10_000)},
        item_timeout_seconds=40,  # 40 - 10 margin = 30 s of work; pause 8 + a 25 s attempt window does not fit
    )
    await drive(state.rig)
    assert state.calls[TARGET] == 3 and pauses.seconds == []
    assert (await artifacts(state))[TARGET].reason_code == "retries_exhausted"


async def test_a_transient_failure_is_logged_with_its_cause_and_no_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    state, _ = await with_pauses({TARGET: raising(ProviderRateLimitedError(retry_after_s=None), 3)})
    with caplog.at_level(logging.WARNING, logger="advisorai.orchestration"):
        await drive(state.rig)
    lines = [r.getMessage() for r in caplog.records if "transient failure" in r.getMessage()]
    assert lines == [
        f"specialist transient failure, trying again agent={TARGET} attempt=1 "
        "code=retries_exhausted:provider_rate_limited pause_s=8"
    ]


# ── content failures are not transient ────────────────────────────────────────────────────────────────
async def test_a_validation_invalid_answer_still_gets_exactly_its_existing_re_ask_and_no_pause() -> None:
    state, pauses = await with_pauses({TARGET: lambda n: bad_refs_json() if n == 1 else specialist_json()})
    await drive(state.rig)
    assert (await artifacts(state))[TARGET].status == "ok"
    assert state.calls[TARGET] == 2 and pauses.seconds == []


async def test_a_safety_lint_failure_gets_one_bounded_reask_then_is_final_with_no_pause() -> None:
    """Changed on purpose: a lint rejection used to end the specialist at once (that is how Anesthesiology was lost in
    the live run). It now gets the same single re-ask as every other validation failure; the lint is unchanged, a
    rewrite that still trips it is `unsafe_output`, and nothing is retried beyond that or paused for."""
    unsafe = specialist_json(statement="You should stop taking Metformin.")
    state, pauses = await with_pauses({TARGET: lambda n: unsafe})
    await drive(state.rig)
    art = (await artifacts(state))[TARGET]
    assert art.status == "unavailable" and art.reason_code == "unsafe_output" and art.report is None
    assert state.calls[TARGET] == 2 and pauses.seconds == [], "one re-ask, then final"


# ── time: the backend answers before n8n would give up ────────────────────────────────────────────────
async def test_the_backend_budget_is_shorter_than_the_item_timeout_n8n_waits_for() -> None:
    state, _ = await with_pauses({}, item_timeout_seconds=300)
    await drive(state.rig)
    plan = await state.rig.service.fanout_plan(state.rig.run_id, "specialist_fanout")
    assert {i.timeout_s for i in plan.items} == {300} and len(plan.items) == 51
    margin = state.rig.service._policy.specialists.item_deadline_margin_seconds
    assert all(state.rig.service._item_budget(i) == 300 - margin for i in IDS)


def test_a_policy_with_no_room_for_one_attempt_is_refused() -> None:
    with pytest.raises(ValueError):
        Specialists(item_timeout_seconds=60, item_deadline_margin_seconds=20, min_attempt_window_seconds=45)
    Specialists(item_timeout_seconds=300)  # fine


async def test_an_item_that_runs_past_its_deadline_ends_unavailable_with_a_fixed_code() -> None:
    import time

    state, _ = await with_pauses({})
    svc = state.rig.service
    await advance_to_fanout(state.rig)

    async def hang(request: Any) -> Any:
        await asyncio.sleep(30)

    svc._gw.invoke = hang  # type: ignore[method-assign]
    outcome = await svc._execute_agent(
        await _run(state.rig), TARGET, "optional", "x", deadline=time.monotonic() + 0.05
    )
    assert outcome.status == "unavailable" and outcome.reason_code == "item_deadline_exceeded"


async def _run(rig: Rig) -> Any:
    run = await rig.store.get_run(rig.run_id)
    assert run is not None
    return run


async def test_the_stage_time_budget_stops_new_items_without_a_model_call_and_keeps_finished_ones() -> None:
    state, _ = await with_pauses({}, stage_time_budget_seconds=100)
    rig = state.rig
    await advance_to_fanout(rig)
    plan = await rig.service.fanout_plan(rig.run_id, "specialist_fanout")
    first, rest = plan.items[:5], plan.items[5:]
    for item in first:
        await rig.service.run_item(rig.run_id, "specialist_fanout", item.id)
    rig.service._fanout_started[(rig.run_id, "specialist_fanout")] -= 1_000  # the budget is now used up
    for item in rest:
        await rig.service.run_item(rig.run_id, "specialist_fanout", item.id)
    found = await artifacts(state)
    assert all(found[i.id].status == "ok" for i in first)
    assert all(
        found[i.id].status == "unavailable" and found[i.id].reason_code == "stage_time_budget_exceeded"
        for i in rest
    )
    assert set(state.calls) == {i.id for i in first}, "no model call after the budget ran out"
    assert len(found) == 51


# ── lateness: the race that used to lose a real result ────────────────────────────────────────────────
async def advance_to_fanout(rig: Rig) -> None:
    svc, run_id = rig.service, rig.run_id
    begin = await svc.begin(run_id)
    flags = dict(begin.flags)
    for stage in begin.stages:
        if stage.id == "specialist_fanout":
            await svc.run_stage(run_id, stage.id)
            return
        if stage.when is not None and not flags.get(stage.when, False):
            result = await svc.skip_stage(run_id, stage.id, "condition_not_met")
        else:
            result = await svc.run_stage(run_id, stage.id)
        flags.update(result.flags)


async def start_all_but(rig: Rig, slow: str) -> None:
    plan = await rig.service.fanout_plan(rig.run_id, "specialist_fanout")
    for item in plan.items:
        if item.id != slow:
            await rig.service.run_item(rig.run_id, "specialist_fanout", item.id)


def slow_down(rig: Rig, agent: str, gate: asyncio.Event) -> None:
    original = rig.service._execute_agent

    async def slow(run: Any, agent_id: str, *args: Any, **kwargs: Any) -> Any:
        if agent_id == agent:
            await gate.wait()
        return await original(run, agent_id, *args, **kwargs)

    rig.service._execute_agent = slow  # type: ignore[method-assign]


async def test_a_slow_item_that_finishes_while_collect_waits_is_used_and_never_replaced_by_not_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service_module, "COLLECT_POLL_SECONDS", 0.01)
    state = await build()
    rig, gate = state.rig, asyncio.Event()
    slow_down(rig, TARGET, gate)
    await advance_to_fanout(rig)
    late = asyncio.create_task(rig.service.run_item(rig.run_id, "specialist_fanout", TARGET))
    await start_all_but(rig, TARGET)
    while (rig.run_id, TARGET) not in rig.service._inflight:
        await asyncio.sleep(0.005)
    collect = asyncio.create_task(rig.service.run_stage(rig.run_id, "specialist_collect"))
    await asyncio.sleep(0.1)
    assert not collect.done(), "collect waits for the item that is still running"
    gate.set()
    item_result, stage_result = await late, await collect
    assert item_result.status == "ok" and stage_result.status == "ok" and stage_result.code is None
    assert stage_result.counts == {"ok": 51, "unavailable": 0, "skipped": 0}
    assert stage_result.counts["skipped"] == 0  # nothing was skipped for lack of signal in this scenario
    art = (await artifacts(state))[TARGET]
    assert art.status == "ok" and art.reason_code is None and art.report is not None
    assert art.report.specialist == TARGET and art.report.name == dict(EXPECTED)[TARGET]


async def test_an_item_that_misses_even_the_grace_is_not_run_and_its_late_result_is_discarded_visibly(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(service_module, "COLLECT_POLL_SECONDS", 0.01)
    state, _ = await with_pauses({}, collect_grace_seconds=0)
    rig, gate = state.rig, asyncio.Event()
    slow_down(rig, TARGET, gate)
    await advance_to_fanout(rig)
    late = asyncio.create_task(rig.service.run_item(rig.run_id, "specialist_fanout", TARGET))
    await start_all_but(rig, TARGET)
    while (rig.run_id, TARGET) not in rig.service._inflight:
        await asyncio.sleep(0.005)
    stage = await rig.service.run_stage(rig.run_id, "specialist_collect")
    assert stage.status == "unavailable" and stage.code == "some_specialists_unavailable"
    with caplog.at_level(logging.WARNING, logger="advisorai.orchestration"):
        gate.set()
        await late
    art = (await artifacts(state))[TARGET]
    assert art.status == "unavailable" and art.reason_code == "not_run", (
        "the roster is closed: honest, consistent"
    )
    assert any("late specialist result discarded" in r.getMessage() for r in caplog.records)


async def test_a_repeated_call_for_an_item_that_is_still_running_waits_instead_of_billing_twice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service_module, "COLLECT_POLL_SECONDS", 0.01)
    state = await build()
    rig, gate = state.rig, asyncio.Event()
    slow_down(rig, TARGET, gate)
    await advance_to_fanout(rig)
    first = asyncio.create_task(rig.service.run_item(rig.run_id, "specialist_fanout", TARGET))
    while (rig.run_id, TARGET) not in rig.service._inflight:
        await asyncio.sleep(0.005)
    again = asyncio.create_task(rig.service.run_item(rig.run_id, "specialist_fanout", TARGET))
    await asyncio.sleep(0.05)
    assert not again.done()
    gate.set()
    a, b = await first, await again
    assert (a.status, a.cached) == ("ok", False) and (b.status, b.cached) == ("ok", True)
    assert state.calls[TARGET] == 1, "one model call, not two"
