"""A model call whose cost cannot be durably recorded is NOT a success (accounting invariant, ADR 0012).

The gateway then discards the output, HOLDS the call's budget reservation (it keeps counting and never expires on
its own), refuses new reservations for a cooldown, and never shops the call around to another model."""

import json

import pytest

from app.ai.budget import InMemoryReservationStore, InMemorySpendReader, LedgerBudgetGuard
from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.registry import ModelRegistry
from app.ai.types import CallContext, GatewayError
from app.ai.usage import AIMetrics, InMemoryUsageSink, LedgerWriteError, UsageRecord
from tests.ai_support import GOOD, REGISTRY_FILE, Sleeper, Summary

pytestmark = pytest.mark.anyio


class FailingSink(InMemoryUsageSink):
    """A ledger that cannot be written (or, with `fail_times`, only for the first N writes)."""

    def __init__(self, fail_times: int | None = None) -> None:
        super().__init__()
        self.fail_times, self.attempts = fail_times, 0

    async def record(self, record: UsageRecord) -> None:
        self.attempts += 1
        if self.fail_times is None or self.attempts <= self.fail_times:
            raise LedgerWriteError("write_failed")
        await super().record(record)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class Rig:
    def __init__(self, sink: InMemoryUsageSink, provider: FakeProvider | list[FakeProvider]) -> None:
        self.clock = Clock()
        self.sink = sink
        self.metrics = AIMetrics()
        self.store = InMemoryReservationStore(InMemorySpendReader(sink))
        self.guard = LedgerBudgetGuard(
            100_000_000, store=self.store, reserve_fraction=0.0, metrics=self.metrics, clock=self.clock
        )
        providers = provider if isinstance(provider, list) else [provider]
        self.providers = providers
        self.gateway = AIGateway(
            {p.name: p for p in providers},
            ModelRegistry.from_file(REGISTRY_FILE),
            config=GatewayConfig(max_attempts=1, schema_retries=0),
            sink=sink,
            guard=self.guard,
            metrics=self.metrics,
            sleep=Sleeper(),
        )

    async def invoke(self, **kw: object) -> object:
        return await self.gateway.invoke(
            GatewayRequest(
                schema=Summary,
                system="s",
                segments=[PromptSegment("hello", "free_text")],
                context=CallContext(run_id="r1", case_id="c1", owner_user_id="o1"),
                **kw,  # type: ignore[arg-type]
            )
        )


async def test_a_call_that_cannot_be_recorded_is_not_a_success_and_its_reservation_is_held() -> None:
    rig = Rig(FailingSink(), FakeProvider([FakeStep(text=GOOD)]))
    with pytest.raises(GatewayError) as failed:
        await rig.invoke()
    assert failed.value.code == "ledger_unavailable"
    assert len(rig.providers[0].requests) == 1, "the call really happened (and cost something)"
    _, in_flight = await rig.store.totals()
    assert in_flight > 0, "its worst-case cost is STILL counted: held, not released"
    assert rig.metrics.snapshot()["ledger_write_failed"] == 1
    assert rig.metrics.snapshot()["budget_reservation_held"] == 1


async def test_after_a_ledger_failure_no_new_reservation_is_made_until_the_cooldown_ends() -> None:
    rig = Rig(FailingSink(fail_times=1), FakeProvider([FakeStep(text=GOOD), FakeStep(text=GOOD)]))
    with pytest.raises(GatewayError):
        await rig.invoke()
    with pytest.raises(GatewayError) as blocked:
        await rig.invoke()
    assert blocked.value.code == "ledger_unavailable"
    assert len(rig.providers[0].requests) == 1, "the second call never reached the provider"
    rig.clock.now += 31  # cooldown over, and the ledger works again
    result = await rig.invoke()
    assert result.output.headline == "ok"  # type: ignore[attr-defined]
    paid = [r for r in rig.sink.records if r.input_tokens or r.output_tokens]
    assert len(paid) == 1, "the failed call was never written; only the later, recorded call is a paid row"


async def test_a_failed_model_call_that_cost_tokens_also_fails_closed_with_the_ledger_error() -> None:
    rig = Rig(FailingSink(), FakeProvider([FakeStep(text="not json"), FakeStep(text="still not json")]))
    with pytest.raises(GatewayError) as failed:
        await rig.invoke()
    assert failed.value.code == "ledger_unavailable", "the cost of the bad answer is what must not go missing"
    _, in_flight = await rig.store.totals()
    assert in_flight > 0


async def test_a_ledger_failure_never_sends_the_call_to_another_model() -> None:
    first, second = (
        FakeProvider([FakeStep(text=GOOD)], name="alpha"),
        FakeProvider([FakeStep(text=GOOD)], name="beta"),
    )
    registry = ModelRegistry.from_dict(_two_provider_registry())
    sink = FailingSink()
    guard = LedgerBudgetGuard(
        100_000_000, InMemorySpendReader(sink), reserve_fraction=0.0, metrics=AIMetrics()
    )
    gateway = AIGateway(
        {"alpha": first, "beta": second},
        registry,
        default_provider="alpha",
        config=GatewayConfig(max_attempts=1, schema_retries=0),
        sink=sink,
        guard=guard,
        sleep=Sleeper(),
    )
    with pytest.raises(GatewayError) as failed:
        await gateway.invoke(
            GatewayRequest(
                schema=Summary, system="s", segments=[PromptSegment("x", "free_text")], task="chained"
            )
        )
    assert failed.value.code == "ledger_unavailable"
    assert len(first.requests) == 1 and len(second.requests) == 0, "no second paid call to 'recover'"


async def test_a_call_that_cost_nothing_keeps_its_original_error_when_the_ledger_is_down() -> None:
    rig = Rig(FailingSink(), FakeProvider([FakeStep(text=GOOD)]))
    with pytest.raises(GatewayError) as blocked:
        await rig.gateway.invoke(
            GatewayRequest(
                schema=Summary,
                system="s",
                segments=[PromptSegment("write to jane.doe@example.com now", "template")],
            )
        )
    assert blocked.value.code == "pii_blocked", "nothing was spent, so there is nothing to hold"
    assert len(rig.providers[0].requests) == 0
    assert (await rig.store.totals())[1] == 0


async def test_the_sink_contract_is_idempotent_per_entry_key() -> None:
    sink = InMemoryUsageSink()
    rec = UsageRecord("p", "fake", "m", 1, 1, 1, 5, 1, 1, "success", entry_key="abc:0")
    await sink.record(rec)
    await sink.record(rec)
    assert len(sink.records) == 1 and sink.total_cost_micro_usd() == 5


async def test_every_gateway_attempt_has_its_own_entry_key_and_a_call_never_reuses_one() -> None:
    sink = InMemoryUsageSink()
    gateway = AIGateway(
        FakeProvider([FakeStep(text=GOOD), FakeStep(text=GOOD)]),
        ModelRegistry.from_file(REGISTRY_FILE),
        config=GatewayConfig(max_attempts=1, schema_retries=0),
        sink=sink,
        sleep=Sleeper(),
    )
    for _ in range(2):
        await gateway.invoke(
            GatewayRequest(schema=Summary, system="s", segments=[PromptSegment("x", "free_text")])
        )
    keys = [r.entry_key for r in sink.records]
    assert len(keys) == 2 and len(set(keys)) == 2 and all(k and k.endswith(":0") for k in keys)


def _two_provider_registry() -> dict[str, object]:
    import yaml

    raw = yaml.safe_load(REGISTRY_FILE.read_text())
    raw["models"]["beta-model"] = {**raw["models"]["fake-medium"], "provider": "beta"}
    raw["routes"]["beta"] = {2: "beta-model"}
    raw["providers"]["beta"] = {"data_handling": {"zero_retention": "not_applicable"}}
    raw["providers"]["alpha"] = {"data_handling": {"zero_retention": "not_applicable"}}
    raw["models"]["alpha-model"] = {**raw["models"]["fake-medium"], "provider": "alpha"}
    raw["routes"]["alpha"] = {2: "alpha-model"}
    raw["tasks"]["chained"] = [{"provider": "alpha", "tier": 2}, {"provider": "beta", "tier": 2}]
    plain: dict[str, object] = json.loads(json.dumps(raw))
    return plain
