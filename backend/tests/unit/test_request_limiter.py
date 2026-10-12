"""The provider request limiter: configurable requests-per-minute and in-flight caps, never a provider constant in
code. Every provider attempt (retries included) takes a slot; callers wait, nothing is dropped, so all 51 specialists
still run, only in more waves. Time is virtual: no test sleeps."""

import asyncio

import pytest
from pydantic import ValidationError

from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.ratelimit import WINDOW_S, RequestLimiter
from app.ai.registry import ModelRegistry
from app.ai.types import ProviderRateLimitedError, Usage
from app.ai.usage import AIMetrics, InMemoryUsageSink
from app.core.config import Settings
from tests.ai_support import GOOD, REGISTRY_FILE, request

pytestmark = pytest.mark.anyio


class VirtualTime:
    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def limiter(rpm: int, concurrent: int = 0) -> tuple[RequestLimiter, VirtualTime]:
    vt = VirtualTime()
    return RequestLimiter(rpm, concurrent, clock=vt.clock, sleep=vt.sleep), vt


async def test_a_disabled_limiter_never_waits() -> None:
    lim, vt = limiter(0)
    assert not lim.enabled
    for _ in range(200):
        async with lim.slot():
            pass
    assert vt.slept == []


async def test_requests_over_the_per_minute_limit_wait_for_the_window() -> None:
    lim, vt = limiter(3)
    starts = []
    for _ in range(5):
        async with lim.slot():
            starts.append(vt.now)
    assert starts[:3] == [0.0, 0.0, 0.0], "the first three go at once"
    assert starts[3] == WINDOW_S and starts[4] == WINDOW_S, (
        "the next two wait for the oldest to leave the window"
    )


async def test_no_sliding_window_ever_holds_more_than_the_limit() -> None:
    lim, vt = limiter(12)
    starts = []
    for _ in range(51):
        async with lim.slot():
            starts.append(vt.now)
            vt.now += 7.0  # a request takes about 7 s
    for i, t in enumerate(starts):
        in_window = [s for s in starts if t <= s < t + WINDOW_S]
        assert len(in_window) <= 12, (i, len(in_window))
    assert len(starts) == 51, "everything still runs"
    assert starts[-1] >= (51 / 12 - 1) * WINDOW_S, "in more waves, not faster"


async def test_the_in_flight_cap_is_respected() -> None:
    lim = RequestLimiter(0, 2)
    running = peak = 0

    async def one() -> None:
        nonlocal running, peak
        async with lim.slot():
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.01)
            running -= 1

    await asyncio.gather(*(one() for _ in range(10)))
    assert peak == 2


async def test_the_slot_is_released_when_the_request_fails() -> None:
    lim = RequestLimiter(0, 1)
    with pytest.raises(RuntimeError):
        async with lim.slot():
            raise RuntimeError("boom")
    async with lim.slot():  # would hang forever if the slot leaked
        pass


def test_negative_limits_are_refused() -> None:
    with pytest.raises(ValueError):
        RequestLimiter(-1)


async def test_retries_take_slots_too_and_a_burst_of_51_calls_all_succeed() -> None:
    lim, vt = limiter(12)
    script = [FakeStep(error=ProviderRateLimitedError(retry_after_s=None))]
    script += [FakeStep(text=GOOD, usage=Usage(10, 5)) for _ in range(60)]
    provider = FakeProvider(script)
    gateway = AIGateway(
        provider,
        ModelRegistry.from_file(REGISTRY_FILE),
        config=GatewayConfig(requests_per_minute=12),
        sink=InMemoryUsageSink(),
        metrics=AIMetrics(),
        sleep=vt.sleep,
        limiter=lim,
    )
    for _ in range(51):
        await gateway.invoke(request())
    assert len(provider.requests) == 52, "one 429 attempt plus 51 successes, every one through the limiter"
    assert vt.now >= (52 / 12 - 1) * WINDOW_S


def test_the_limits_are_settings_with_safe_defaults_and_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    base = Settings(_env_file=None)
    assert (base.ai_provider_requests_per_minute, base.ai_max_concurrent_requests) == (0, 0)
    monkeypatch.setenv("ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE", "12")
    monkeypatch.setenv("ADVISORAI_AI_MAX_CONCURRENT_REQUESTS", "2")
    configured = Settings(_env_file=None)
    assert (configured.ai_provider_requests_per_minute, configured.ai_max_concurrent_requests) == (12, 2)
    monkeypatch.setenv("ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE", "-1")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_the_factory_passes_the_limits_to_the_gateway_config() -> None:
    from app.ai.factory import build_gateway

    gateway = build_gateway(
        Settings(_env_file=None, ai_provider_requests_per_minute=9, ai_max_concurrent_requests=3)
    )
    assert gateway._config.requests_per_minute == 9 and gateway._config.max_concurrent_requests == 3
    assert gateway._limiter.enabled


async def test_a_provider_slow_down_pauses_every_new_request_for_its_own_wait() -> None:
    lim, vt = limiter(0, 4)
    lim.cool_down(7.0)
    lim.cool_down(2.0)  # a shorter hold never shortens an earlier one
    async with lim.slot():
        assert vt.now == 7.0, "the new request waited out the provider's hint"
    async with lim.slot():
        assert vt.now == 7.0, "the hold is over: nothing waits any more"
