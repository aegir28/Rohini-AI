"""Deadline consistency of one specialist item, and the request rate of the whole fan-out.

The 390 s worst case of one gateway call is only reachable if nothing cuts it off. The cut-off is the outer
`asyncio.timeout(remaining)` in `_invoke_with_transient_retries`, which wraps the WHOLE gateway call (limiter wait,
every provider attempt, every `retry-after` backoff, every schema re-ask), so the configured 390 s never matters: the item
ends at `started + (item timeout - margin)` whatever the provider does. These tests run the real gateway with
real waiting (no virtual time) against a provider that hangs or keeps asking to wait."""

import asyncio
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.ai.ratelimit import WINDOW_S, RequestLimiter
from app.ai.types import ModelRequest, ModelResponse, ProviderRateLimitedError
from app.orchestration.policy import OrchestrationPolicy
from tests.orch_support import Rig
from tests.unit.test_all_specialists import IDS, artifacts, build
from tests.unit.test_request_limiter import VirtualTime
from tests.unit.test_specialist_resilience import TARGET, _run, advance_to_fanout

pytestmark = pytest.mark.anyio

_BLUEPRINT_ENV = {
    e["key"]: e.get("value")
    for e in yaml.safe_load((Path(__file__).resolve().parents[3] / "render.yaml").read_text())["services"][0][
        "envVars"
    ]
}
SHIPPED_RPM = int(_BLUEPRINT_ENV["ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE"])
SHIPPED_CONCURRENT = int(_BLUEPRINT_ENV["ADVISORAI_AI_MAX_CONCURRENT_REQUESTS"])


class Hangs:
    name = "fake"

    async def complete(self, request: ModelRequest) -> ModelResponse:
        await asyncio.sleep(1000)
        raise AssertionError("unreachable")


class AsksToWait:
    """Every call is a 429 that asks to wait 30 s (the longest `retry-after` the gateway honours)."""

    name = "fake"

    async def complete(self, request: ModelRequest) -> ModelResponse:
        raise ProviderRateLimitedError(retry_after_s=30.0)


async def real_gateway_item(provider: Any, deadline_s: float) -> tuple[Any, float]:
    state = await build()
    rig = state.rig
    await advance_to_fanout(rig)
    gw = rig.service._gw
    gw._providers = {"fake": provider}
    gw._sleep = (
        asyncio.sleep
    )  # real backoff: the 30 s retry-after really would be waited without the deadline
    started = time.monotonic()
    outcome = await rig.service._execute_agent(
        await _run(rig), TARGET, "optional", "x", deadline=started + deadline_s
    )
    return outcome, time.monotonic() - started


async def test_a_hanging_provider_cannot_hold_an_item_past_its_deadline() -> None:
    outcome, elapsed = await real_gateway_item(Hangs(), 0.4)
    assert outcome.status == "unavailable" and outcome.reason_code == "item_deadline_exceeded"
    assert elapsed < 2.0, f"{elapsed:.2f}s: the 45 s attempt timeout (and 2 x 3 attempts) never gets to run"


async def test_a_retry_after_backoff_cannot_hold_an_item_past_its_deadline() -> None:
    outcome, elapsed = await real_gateway_item(AsksToWait(), 0.4)
    assert outcome.status == "unavailable" and outcome.reason_code == "item_deadline_exceeded"
    assert elapsed < 2.0, f"{elapsed:.2f}s: the 30 s backoff is cut by the item deadline"


def test_the_deadline_arithmetic_for_every_specialist_in_the_shipped_configuration() -> None:
    from app.agents.registry import SpecialtyRegistry
    from app.orchestration.policy import OrchestrationPolicy

    sp = OrchestrationPolicy.from_file().specialists
    n8n_item_timeout = sp.item_timeout_seconds  # FanoutItem.timeout_s: the HTTP timeout of the n8n item call
    assert n8n_item_timeout == 60 and sp.item_deadline_margin_seconds == 10
    backend_budget = n8n_item_timeout - sp.item_deadline_margin_seconds
    # the backend's own work after the deadline is a few database calls (build the unavailable result, read the roster,
    # insert one row); the margin has to cover them and the request's travel time, with a large factor of safety
    assert backend_budget == 50 and n8n_item_timeout - backend_budget == 10
    assert len(SpecialtyRegistry.from_file().specs()) == 51


# ── the save phase: an item is "in flight" until its result is stored ─────────────────────────────────
async def test_collect_cannot_declare_an_item_not_run_while_its_result_is_being_saved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.orchestration import service as service_module

    monkeypatch.setattr(service_module, "COLLECT_POLL_SECONDS", 0.01)
    state = await build()
    rig: Rig = state.rig
    reached, release = asyncio.Event(), asyncio.Event()
    original_save = rig.service._save

    async def slow_save(run: Any, kind: str, model: Any, version: str, **kw: Any) -> None:
        if kind == "specialist" and kw.get("key") == TARGET:
            reached.set()
            await release.wait()
        await original_save(run, kind, model, version, **kw)

    rig.service._save = slow_save  # type: ignore[method-assign]
    await advance_to_fanout(rig)
    item = asyncio.create_task(rig.service.run_item(rig.run_id, "specialist_fanout", TARGET))
    await reached.wait()  # the model answered; the result is computed but NOT yet stored
    plan = await rig.service.fanout_plan(rig.run_id, "specialist_fanout")
    for i in plan.items:
        if i.id != TARGET:
            await rig.service.run_item(rig.run_id, "specialist_fanout", i.id)
    assert (rig.run_id, TARGET) in rig.service._inflight, "still in flight while its save is pending"
    collect = asyncio.create_task(rig.service.run_stage(rig.run_id, "specialist_collect"))
    await asyncio.sleep(0.1)
    assert not collect.done(), "collect waits instead of writing `not_run`"
    release.set()
    await item
    stage = await collect
    assert stage.status == "ok" and stage.counts == {"ok": 51, "unavailable": 0, "skipped": 0}
    art = (await artifacts(state))[TARGET]
    assert art.status == "ok" and art.reason_code is None, "the real result, never `not_run`"


# ── the request rate of the 51-specialist fan-out under the canary configuration ──────────────────────
async def test_the_fan_out_never_exceeds_the_configured_rate_or_in_flight_bound() -> None:
    state = await build()
    rig = state.rig
    vt = VirtualTime()
    granted: list[float] = []

    class Recording(RequestLimiter):
        async def _take_rate_slot(self) -> None:
            await super()._take_rate_slot()
            granted.append(vt.now)

    rpm = SHIPPED_RPM
    cap = SHIPPED_CONCURRENT
    rig.service._gw._limiter = Recording(rpm, cap, clock=vt.clock, sleep=vt.sleep)
    in_flight = peak = 0
    provider = rig.provider
    original = provider.complete

    async def counted(request: ModelRequest) -> ModelResponse:
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        try:
            await asyncio.sleep(0)
            return await original(request)
        finally:
            in_flight -= 1

    provider.complete = counted  # type: ignore[method-assign]
    await advance_to_fanout(rig)
    plan = await rig.service.fanout_plan(rig.run_id, "specialist_fanout")
    max_parallel = plan.max_parallel
    assert max_parallel == cap == OrchestrationPolicy.from_file().limits.max_parallel_agents
    ids = [i.id for i in plan.items]
    for start in range(0, len(ids), max_parallel):  # n8n's batches of max_parallel items
        await asyncio.gather(
            *(
                rig.service.run_item(rig.run_id, "specialist_fanout", i)
                for i in ids[start : start + max_parallel]
            )
        )
    assert len(await artifacts(state)) == 51 and all(
        a.status == "ok" for a in (await artifacts(state)).values()
    )
    assert len(granted) >= 51
    for t in granted:
        assert len([g for g in granted if t <= g < t + WINDOW_S]) <= rpm, (
            "more requests in a 60 s window than the configured rate"
        )
    assert peak <= cap
    assert vt.now >= (len(granted) / rpm - 1) * WINDOW_S, "the rate limit, not speed, set the pace"
    assert set(state.calls) == set(IDS)
