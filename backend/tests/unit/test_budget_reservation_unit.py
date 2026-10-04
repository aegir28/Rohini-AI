"""The budget guard over a pluggable reservation store (hardening gap 4, unit level).

The cross-PROCESS guarantee is tested against real Postgres in tests/integration/test_budget_reservation.py.
Here: the store contract, the in-process implementation, and how the gateway uses the guard (reserve before the
call; release only AFTER the usage row is written, on success and on failure)."""

import asyncio

import pytest

from app.ai.budget import (
    InMemoryReservationStore,
    InMemorySpendReader,
    LedgerBudgetGuard,
)
from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.registry import ModelRegistry
from app.ai.types import GatewayError, ProviderUnavailableError
from app.ai.usage import AIMetrics, InMemoryUsageSink, Reservation, UsageRecord
from tests.ai_support import GOOD, REGISTRY_FILE, Sleeper, Summary

pytestmark = pytest.mark.anyio


async def test_the_in_process_store_grants_exactly_the_budget_under_concurrency() -> None:
    sink = InMemoryUsageSink()
    guard = LedgerBudgetGuard(1_000_000, InMemorySpendReader(sink), reserve_fraction=0.0)

    async def one() -> bool:
        try:
            await guard.reserve(100_000)
            return True
        except GatewayError:
            return False

    granted = await asyncio.gather(*(one() for _ in range(40)))
    assert sum(granted) == 10


async def test_a_guard_needs_a_reader_or_a_store() -> None:
    with pytest.raises(ValueError):
        LedgerBudgetGuard(1_000)


async def test_unpriced_is_refused_and_a_zero_estimate_still_reserves_something() -> None:
    sink = InMemoryUsageSink()
    store = InMemoryReservationStore(InMemorySpendReader(sink))
    metrics = AIMetrics()
    guard = LedgerBudgetGuard(1_000, store=store, reserve_fraction=0.0, metrics=metrics)
    with pytest.raises(GatewayError) as unpriced:
        await guard.reserve(None)
    assert unpriced.value.code == "budget_unpriced_model"
    token = await guard.reserve(0)
    assert (await store.totals())[1] == 1
    await guard.release(token)
    assert (await store.totals())[1] == 0


class SpyStore:
    """Wraps the in-process store and records the order of reserve / release / ledger writes."""

    def __init__(
        self, events: list[str], inner: InMemoryReservationStore, *, fail_release: bool = False
    ) -> None:
        self.events, self.inner, self.fail_release = events, inner, fail_release

    async def reserve(self, micro_usd: int, usable_micro_usd: int, ttl_seconds: int) -> Reservation:
        self.events.append("reserve")
        return await self.inner.reserve(micro_usd, usable_micro_usd, ttl_seconds)

    async def release(self, token: str) -> None:
        self.events.append("release")
        if self.fail_release:
            raise RuntimeError("database unreachable")
        await self.inner.release(token)

    async def hold(self, token: str) -> None:
        self.events.append("hold")
        await self.inner.hold(token)

    async def totals(self) -> tuple[int, int]:
        return await self.inner.totals()


class OrderedSink(InMemoryUsageSink):
    def __init__(self, events: list[str]) -> None:
        super().__init__()
        self.events = events

    async def record(self, record: UsageRecord) -> None:
        self.events.append("record")
        await super().record(record)


def gateway_with(events: list[str], provider: FakeProvider, *, fail_release: bool = False) -> AIGateway:
    sink = OrderedSink(events)
    store = SpyStore(events, InMemoryReservationStore(InMemorySpendReader(sink)), fail_release=fail_release)
    guard = LedgerBudgetGuard(100_000_000, store=store, reserve_fraction=0.0)
    return AIGateway(
        provider,
        ModelRegistry.from_file(REGISTRY_FILE),
        config=GatewayConfig(max_attempts=1, schema_retries=0),
        sink=sink,
        guard=guard,
        sleep=Sleeper(),
    )


def req() -> GatewayRequest[Summary]:
    return GatewayRequest(schema=Summary, system="s", segments=[PromptSegment("hello", "free_text")])


async def test_the_reservation_is_released_only_after_the_usage_row_is_written() -> None:
    events: list[str] = []
    gateway = gateway_with(events, FakeProvider([FakeStep(text=GOOD)]))
    await gateway.invoke(req())
    assert events == ["reserve", "record", "release"]


async def test_a_failed_call_is_recorded_then_released() -> None:
    events: list[str] = []
    gateway = gateway_with(events, FakeProvider([FakeStep(error=ProviderUnavailableError())]))
    with pytest.raises(GatewayError):
        await gateway.invoke(req())
    assert events == ["reserve", "record", "release"]


async def test_a_failing_release_does_not_fail_a_finished_call() -> None:
    events: list[str] = []
    gateway = gateway_with(events, FakeProvider([FakeStep(text=GOOD)]), fail_release=True)
    result = await gateway.invoke(req())
    assert result.output.headline == "ok" and events[-1] == "release"


def test_the_reservation_ttl_must_outlast_the_worst_case_call() -> None:
    from app.core.config import Settings

    with pytest.raises(ValueError, match="worst-case"):
        Settings(
            _env_file=None,
            ai_request_timeout_seconds=300,
            ai_max_attempts=5,
            ai_schema_retries=3,
            ai_budget_reservation_ttl_seconds=1800,
        )
    assert Settings(_env_file=None).ai_budget_reservation_ttl_seconds == 1800
