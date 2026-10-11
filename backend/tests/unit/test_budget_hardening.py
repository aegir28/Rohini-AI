"""Budget hardening for real providers: prices must be explicit and sourced, a reservation covers every paid call
a candidate may make, an ambiguous call is paid for at its worst case, and the cumulative budget cannot be
overshot by failures, retries, fallbacks or concurrency. (Offline: fake providers and the local wire server.)"""

import asyncio
import copy
from typing import Any

import pytest

from app.ai.budget import InMemoryReservationStore, InMemorySpendReader, LedgerBudgetGuard
from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.registry import ModelRegistry
from app.ai.types import AIConfigError, GatewayError, ProviderRateLimitedError, Usage
from app.ai.usage import AIMetrics, InMemoryUsageSink
from tests.ai_support import GOOD, Sleeper, request, verified_registry_raw
from tests.unit.test_ai_routing_budget import registry as routing_registry

pytestmark = pytest.mark.anyio


# ── prices must be explicit, sourced and non-zero ───────────────────────────────────────────────────
def with_model(**changes: Any) -> dict[str, Any]:
    raw = copy.deepcopy(verified_registry_raw())
    raw["models"]["test-fixture-model-1"].update(changes)
    return raw


@pytest.mark.parametrize(
    "changes",
    [
        {"input_per_mtok_usd": 0},  # zero price on a priced model
        {"output_per_mtok_usd": 0},
        {"input_per_mtok_usd": -1},
        {"pricing": {}},  # no source, no date, no currency
        {"pricing": {"currency": "USD", "pricing_source": None, "verified_at": "2026-01-01"}},
        {"pricing": {"currency": "USD", "pricing_source": "https://example.invalid/p", "verified_at": None}},
        {
            "pricing": {
                "currency": "USD",
                "pricing_source": "http://example.invalid/p",
                "verified_at": "2026-01-01",
            }
        },
        {
            "pricing": {
                "currency": "INR",
                "pricing_source": "https://example.invalid/p",
                "verified_at": "2026-01-01",
            }
        },
        {"priced": False, "input_per_mtok_usd": 1.0},  # an unpriced model carries no guessed number
    ],
)
def test_a_real_providers_price_without_its_evidence_does_not_load(changes: dict[str, Any]) -> None:
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(with_model(**changes))


def test_a_missing_price_field_does_not_load() -> None:
    raw = verified_registry_raw()
    del raw["models"]["test-fixture-model-1"]["output_per_mtok_usd"]
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw)


def test_an_unpriced_model_has_unknown_cost_not_zero_cost() -> None:
    raw = with_model(priced=False, input_per_mtok_usd=0, output_per_mtok_usd=0, pricing={})
    spec = ModelRegistry.from_dict(raw).resolve("openai", 1)
    assert spec.cost_micro_usd(Usage(1000, 1000)) is None


async def test_a_zero_priced_model_can_never_reach_the_guard_as_a_free_call() -> None:
    """Zero is refused at load; if one were ever built by hand the guard still reserves at least one micro-USD."""
    sink = InMemoryUsageSink()
    guard = LedgerBudgetGuard(10, InMemorySpendReader(sink), reserve_fraction=0.0)
    token = await guard.reserve(0)
    assert token
    with pytest.raises(GatewayError):
        await guard.reserve(20)


# ── a reservation covers every paid call the candidate may make ─────────────────────────────────────
def gateway(
    provider: FakeProvider, cap: int, *, schema_retries: int, registry: ModelRegistry | None = None
) -> tuple[AIGateway, LedgerBudgetGuard, InMemoryUsageSink]:
    sink = InMemoryUsageSink()
    guard = LedgerBudgetGuard(cap, InMemorySpendReader(sink), reserve_fraction=0.0, metrics=AIMetrics())
    gw = AIGateway(
        {provider.name: provider},
        registry or routing_registry(),
        default_provider=provider.name,
        config=GatewayConfig(schema_retries=schema_retries, backoff_base_s=0.0),
        sink=sink,
        guard=guard,
        sleep=Sleeper(),
    )
    return gw, guard, sink


def one_call_worst_case() -> int:
    """The worst case of ONE alpha-big call as the gateway estimates it for the standard test request."""
    spec = routing_registry().resolve("alpha", 2)
    from app.ai.budget import estimate_input_tokens

    sent = "".join(["Return the requested JSON.", "synthetic text"])
    # 1,024 requested output tokens, doubled by the medium-effort headroom every call now carries
    est = spec.cost_micro_usd(Usage(estimate_input_tokens(sent), 2048))
    assert est is not None
    return est


async def test_a_reservation_covers_the_schema_re_ask_so_two_paid_calls_cannot_exceed_the_budget() -> None:
    cap = one_call_worst_case() + 10  # room for ONE paid call, not two
    alpha = FakeProvider([FakeStep(text=GOOD)], name="alpha")
    gw, _, _ = gateway(alpha, cap, schema_retries=1)
    request_ = request(tier=2)
    request_.segments = [
        __import__("app.ai.gateway", fromlist=["x"]).PromptSegment("synthetic text", "free_text")
    ]
    request_.task = "extraction"
    with pytest.raises(GatewayError) as refused:
        await gw.invoke(request_)  # one re-ask is allowed, so TWO calls' worth must be reservable
    assert refused.value.code == "total_budget_exceeded" and alpha.requests == []
    gw0, _, _ = gateway(FakeProvider([FakeStep(text=GOOD)], name="alpha"), cap, schema_retries=0)
    assert (await gw0.invoke(request_)).provider == "alpha"


# ── an ambiguous call is paid for, so failures cannot overshoot the cap ─────────────────────────────
async def test_repeated_ambiguous_failures_stop_at_the_budget_and_never_pass_it() -> None:
    from app.ai.types import ProviderTimeoutError

    cap = one_call_worst_case() * 3 + 5
    alpha = FakeProvider([FakeStep(error=ProviderTimeoutError()) for _ in range(50)], name="alpha")
    gw, guard, sink = gateway(alpha, cap, schema_retries=0)
    request_ = request(tier=2)
    request_.task = "extraction"
    codes: list[str] = []
    for _ in range(10):
        with pytest.raises(GatewayError) as failed:
            await gw.invoke(request_)
        codes.append(failed.value.code)
    assert codes[:3] == ["provider_timeout"] * 3, "each ambiguous call is paid for at its worst case"
    assert set(codes[3:]) == {"total_budget_exceeded"}
    assert sink.total_cost_micro_usd() <= cap and len(alpha.requests) == 3
    assert (await guard.status()).in_flight_micro_usd == 0


async def test_concurrent_ambiguous_failures_cannot_overshoot_the_budget() -> None:
    from app.ai.types import ProviderTimeoutError

    cap = one_call_worst_case() * 2 + 5
    alpha = FakeProvider(
        [FakeStep(error=ProviderTimeoutError(), delay_s=0.02) for _ in range(40)], name="alpha"
    )
    gw, guard, sink = gateway(alpha, cap, schema_retries=0)
    request_ = request(tier=2)
    request_.task = "extraction"
    results = await asyncio.gather(*(gw.invoke(request_) for _ in range(12)), return_exceptions=True)
    reached = [r for r in results if isinstance(r, GatewayError) and r.code == "provider_timeout"]
    refused = [r for r in results if isinstance(r, GatewayError) and r.code == "total_budget_exceeded"]
    assert len(reached) == 2 and len(refused) == 10 and len(alpha.requests) == 2
    assert sink.total_cost_micro_usd() <= cap and (await guard.status()).in_flight_micro_usd == 0


# ── provider failure that costs nothing releases everything ─────────────────────────────────────────
async def test_a_certainly_unprocessed_failure_costs_nothing_and_releases_its_reservation() -> None:
    alpha = FakeProvider([FakeStep(error=ProviderRateLimitedError(0.0)) for _ in range(10)], name="alpha")
    gw, guard, sink = gateway(alpha, 10_000_000, schema_retries=1)
    request_ = request(tier=2)
    request_.task = "specialist"
    with pytest.raises(GatewayError) as failed:
        await gw.invoke(request_)
    assert failed.value.code == "retries_exhausted" and sink.total_cost_micro_usd() == 0
    assert (await guard.status()).in_flight_micro_usd == 0


# ── fallback: its OWN reservation, never smuggled under the primary's ───────────────────────────────
async def test_a_fallback_candidate_reserves_and_records_on_its_own() -> None:
    alpha = FakeProvider([FakeStep(error=ProviderRateLimitedError(0.0)) for _ in range(3)], name="alpha")
    beta = FakeProvider([FakeStep(text=GOOD, usage=Usage(100, 50))], name="beta")
    sink = InMemoryUsageSink()
    store = InMemoryReservationStore(InMemorySpendReader(sink))
    guard = LedgerBudgetGuard(10_000_000, store=store, reserve_fraction=0.0)
    gw = AIGateway(
        {"alpha": alpha, "beta": beta},
        routing_registry(),
        default_provider="alpha",
        config=GatewayConfig(backoff_base_s=0.0),
        sink=sink,
        guard=guard,
        sleep=Sleeper(),
    )
    request_ = request(tier=2)
    request_.task = "specialist"  # chain: alpha tier 2, then beta tier 2 (both verified in this fixture)
    result = await gw.invoke(request_)
    assert result.provider == "beta"
    assert [(r.provider, r.outcome) for r in sink.records] == [
        ("alpha", "retries_exhausted"),
        ("beta", "success"),
    ]
    assert sink.records[0].cost_micro_usd in (0, None) and sink.records[1].cost_micro_usd
    assert (await store.totals())[1] == 0, "both reservations were released, each after its own ledger row"


async def test_a_fallback_is_refused_when_the_primary_already_used_the_budget() -> None:
    from app.ai.gateway import PromptSegment

    one = one_call_worst_case()
    alpha = FakeProvider([FakeStep(text="not json", usage=Usage(500, 400)) for _ in range(2)], name="alpha")
    beta = FakeProvider([FakeStep(text=GOOD)], name="beta")
    sink = InMemoryUsageSink()
    store = InMemoryReservationStore(InMemorySpendReader(sink))
    guard = LedgerBudgetGuard(one * 2 + one // 2, store=store, reserve_fraction=0.0)
    gw = AIGateway(
        {"alpha": alpha, "beta": beta},
        routing_registry(),
        default_provider="alpha",
        config=GatewayConfig(backoff_base_s=0.0),
        sink=sink,
        guard=guard,
        sleep=Sleeper(),
    )
    request_ = request(PromptSegment("synthetic text", "free_text"), tier=2)
    request_.task = "specialist"
    with pytest.raises(GatewayError) as failed:
        await gw.invoke(request_)
    assert failed.value.code == "total_budget_exceeded", (
        "the fallback could not be reserved, so it was not called"
    )
    assert beta.requests == [] and sink.total_cost_micro_usd() <= one * 2 + one // 2
