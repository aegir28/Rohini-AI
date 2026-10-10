"""GPT-6 Luna's recorded Standard prices (registry/models.yaml, supplied 2026-10-10): short- and long-context
tiers, the 272,000-token boundary, cached-token accounting, budget caps, and the refusal of real-data mode.

The numbers asserted here are the ones in the shipped registry. If the registry's prices change, these tests must
change with them, on purpose. No test calls OpenAI: the provider is a scripted fake."""

import copy
from decimal import Decimal
from typing import Any

import pytest
import yaml

from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.registry import ModelRegistry, ModelSpec
from app.ai.types import AIConfigError, CallContext, GatewayError, Usage
from app.ai.usage import InMemoryUsageSink
from tests.ai_support import GOOD, REGISTRY_FILE, request

pytestmark = pytest.mark.anyio
M = 1_000_000
LONG = 272_000  # "above 272K input tokens" is read as MORE than 272,000


def luna() -> ModelSpec:
    spec = ModelRegistry.from_file(REGISTRY_FILE).get("gpt-6-luna")
    assert spec is not None
    return spec


def shipped_raw() -> dict[str, Any]:
    return copy.deepcopy(yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8")))


# ── what the registry records ─────────────────────────────────────────────────────────────────────────────────
def test_the_recorded_standard_prices_source_and_date() -> None:
    m = luna()
    assert (m.input_per_mtok_usd, m.cached_input_per_mtok_usd) == (Decimal("0.10"), Decimal("0.01"))
    assert (m.cache_write_per_mtok_usd, m.output_per_mtok_usd) == (Decimal("0.125"), Decimal("0.50"))
    tier = m.long_context
    assert tier is not None and tier.above_input_tokens == LONG
    assert (tier.input_per_mtok_usd, tier.cached_input_per_mtok_usd) == (Decimal("0.20"), Decimal("0.02"))
    assert (tier.cache_write_per_mtok_usd, tier.output_per_mtok_usd) == (Decimal("0.25"), Decimal("0.75"))
    assert m.currency == "USD" and m.pricing_verified_at == "2026-10-10"
    assert m.pricing_source == "https://developers.openai.com/api/docs/pricing"
    assert m.priced and m.enabled and m.provider == "openai"


# ── short context ─────────────────────────────────────────────────────────────────────────────────────────────
def test_a_short_request_is_charged_the_ordinary_rates() -> None:
    # 100k in * $0.10/M = 10,000 micro-USD; 10k out * $0.50/M = 5,000
    assert luna().cost_micro_usd(Usage(100_000, 10_000)) == 15_000


def test_cached_and_cache_write_tokens_in_a_short_request() -> None:
    # 30k plain * 0.10 = 3,000; 150k cached * 0.01 = 1,500; 20k written * 0.125 = 2,500
    assert luna().cost_micro_usd(Usage(200_000, 0, 150_000, 20_000)) == 7_000


# ── the 272,000-token boundary ────────────────────────────────────────────────────────────────────────────────
def test_exactly_272k_input_tokens_is_still_the_short_context_tier() -> None:
    assert luna().cost_micro_usd(Usage(LONG, 0)) == 27_200  # 272,000 * $0.10/M


def test_one_token_over_272k_moves_the_whole_request_to_the_long_context_tier() -> None:
    assert luna().cost_micro_usd(Usage(LONG + 1, 0)) == 54_400  # 272,001 * $0.20/M = 54,400.2, rounded
    assert luna().cost_micro_usd(Usage(LONG + 1, 0)) > luna().cost_micro_usd(Usage(LONG, 0))  # type: ignore[operator]


def test_the_long_context_tier_covers_output_too_and_never_mixes_with_the_short_one() -> None:
    short = luna().cost_micro_usd(Usage(LONG, M))
    long = luna().cost_micro_usd(Usage(LONG + 1, M))
    assert short == 27_200 + 500_000  # output at $0.50/M
    assert long == 54_400 + 750_000  # the SAME output tokens at $0.75/M


def test_cached_and_cache_write_tokens_in_a_long_request_use_the_long_rates() -> None:
    # 50k plain * 0.20 = 10,000; 200k cached * 0.02 = 4,000; 50k written * 0.25 = 12,500; 1k out * 0.75 = 750
    assert luna().cost_micro_usd(Usage(300_000, 1_000, 200_000, 50_000)) == 27_250


def test_the_tier_follows_the_total_input_not_the_uncached_part() -> None:
    # 300k input tokens, 290k of them cached: still a long-context request. 10k * 0.20 + 290k * 0.02
    assert luna().cost_micro_usd(Usage(300_000, 0, 290_000, 0)) == 2_000 + 5_800
    # The same cached share on a short request is charged the short cached rate.
    assert luna().cost_micro_usd(Usage(200_000, 0, 190_000, 0)) == 1_000 + 1_900


def test_the_worst_case_estimate_never_undercuts_any_actual_cost() -> None:
    m = luna()
    for usage in (
        Usage(1_000, 1_000),
        Usage(LONG, 500, 100_000, 100_000),
        Usage(LONG + 1, 500, 100_000, 100_000),
        Usage(900_000, 8_192, 0, 900_000),
    ):
        actual, bound = m.cost_micro_usd(usage), m.worst_case_cost_micro_usd(usage)
        assert actual is not None and bound is not None and bound >= actual, usage
    # input at the dearest rate in any tier ($0.25 cache write, long) and output at the dearest ($0.75)
    assert m.worst_case_cost_micro_usd(Usage(1_000, 1_000)) == 250 + 750


# ── the registry refuses a malformed long-context tier ────────────────────────────────────────────────────────
def with_long(**changes: Any) -> dict[str, Any]:
    raw = shipped_raw()
    raw["models"]["gpt-6-luna"]["long_context"].update(changes)
    return raw


@pytest.mark.parametrize(
    "changes",
    [
        {"above_input_tokens": 0},
        {"above_input_tokens": -5},
        {"above_input_tokens": True},
        {"above_input_tokens": "272000"},
        {"above_input_tokens": 272000.5},
        {"input_per_mtok_usd": 0},
        {"output_per_mtok_usd": -1},
        {"input_per_mtok_usd": 0.05},  # cheaper than the ordinary tier would under-count large requests
        {"output_per_mtok_usd": 0.4},
        {"cached_input_per_mtok_usd": 0.001},
        {"cache_write_per_mtok_usd": 0.1},
        {"cached_input_per_mtok_usd": None},  # the ordinary tier has one, so the long tier must too
        {"input_per_mtok_usd": "free"},
    ],
)
def test_the_registry_refuses_a_malformed_or_cheaper_long_context_tier(changes: dict[str, Any]) -> None:
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(with_long(**changes))


@pytest.mark.parametrize("missing", ["above_input_tokens", "input_per_mtok_usd", "output_per_mtok_usd"])
def test_a_long_context_tier_needs_its_threshold_and_its_input_and_output_prices(missing: str) -> None:
    raw = shipped_raw()
    del raw["models"]["gpt-6-luna"]["long_context"][missing]
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw)


def test_a_long_context_tier_must_be_a_mapping_and_needs_a_priced_model() -> None:
    raw = shipped_raw()
    raw["models"]["gpt-6-luna"]["long_context"] = "272000"
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw)
    raw = shipped_raw()
    luna_raw = raw["models"]["gpt-6-luna"]
    luna_raw.update(priced=False, input_per_mtok_usd=0, output_per_mtok_usd=0, enabled=False)
    for key in ("cached_input_per_mtok_usd", "cache_write_per_mtok_usd"):
        luna_raw.pop(key)
    luna_raw["long_context"].pop("cached_input_per_mtok_usd")
    luna_raw["long_context"].pop("cache_write_per_mtok_usd")
    luna_raw["pricing"] = {"currency": None, "pricing_source": None, "verified_at": None}
    with pytest.raises(AIConfigError):  # an unpriced model carries no tier
        ModelRegistry.from_dict(raw)


def test_a_model_without_a_long_context_tier_is_charged_one_rate_at_any_size() -> None:
    gemini = ModelRegistry.from_file(REGISTRY_FILE).get("gemini-3.1-flash-lite")
    assert gemini is not None and gemini.long_context is None
    assert gemini.cost_micro_usd(Usage(LONG + 1, 0)) == round((LONG + 1) * 0.25)
    assert gemini.worst_case_cost_micro_usd(Usage(LONG + 1, 10)) == gemini.cost_micro_usd(Usage(LONG + 1, 10))


# ── budget enforcement through the gateway, with the shipped prices ───────────────────────────────────────────
def gateway(steps: list[FakeStep], **config: Any) -> tuple[AIGateway, FakeProvider, InMemoryUsageSink]:
    provider = FakeProvider(steps, name="openai")
    sink = InMemoryUsageSink()
    gw = AIGateway(
        provider,
        ModelRegistry.from_file(REGISTRY_FILE),
        default_provider="openai",
        config=GatewayConfig(
            backoff_base_s=0.0, data_mode="synthetic_only", synthetic_test_opt_in=True, **config
        ),
        sink=sink,
    )
    return gw, provider, sink


def ctx(n: int) -> CallContext:
    return CallContext(run_id=f"{n:08d}-0000-4000-8000-000000000000", purpose="test.step")


async def test_the_recorded_cost_of_a_call_uses_the_tier_for_its_size() -> None:
    gw, _, sink = gateway(
        [FakeStep(text=GOOD, usage=Usage(LONG, 0)), FakeStep(text=GOOD, usage=Usage(LONG + 1, 0))]
    )
    await gw.invoke(request())
    await gw.invoke(request())
    assert [r.cost_micro_usd for r in sink.records] == [27_200, 54_400]


async def test_a_run_budget_between_the_two_tiers_stops_only_the_long_request() -> None:
    cap = 50_000  # above the 27,200 a 272,000-token request costs, below the 54,400 one more token costs
    short_gw, short_provider, _ = gateway(
        [FakeStep(text=GOOD, usage=Usage(LONG, 0)), FakeStep(text=GOOD)], run_budget_micro_usd=cap
    )
    await short_gw.invoke(request(context=ctx(1)))
    await short_gw.invoke(request(context=ctx(1)))  # still inside the budget
    assert len(short_provider.requests) == 2

    long_gw, long_provider, _ = gateway(
        [FakeStep(text=GOOD, usage=Usage(LONG + 1, 0)), FakeStep(text=GOOD)], run_budget_micro_usd=cap
    )
    await long_gw.invoke(request(context=ctx(2)))
    with pytest.raises(GatewayError) as caught:
        await long_gw.invoke(request(context=ctx(2)))
    assert caught.value.code == "budget_exceeded" and len(long_provider.requests) == 1


async def test_the_per_call_cap_is_judged_on_the_dearest_tier() -> None:
    gw, provider, _ = gateway([FakeStep(text=GOOD)])
    capped = request()
    capped.max_call_cost_micro_usd = 1  # any positive worst-case estimate is over this
    with pytest.raises(GatewayError) as caught:
        await gw.invoke(capped)
    assert caught.value.code == "call_cost_cap_exceeded" and provider.requests == []


# ── real data is refused whatever the flags say ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize("opt_in", [True, False])
async def test_the_gateway_sends_nothing_for_luna_in_real_data_mode(opt_in: bool) -> None:
    provider = FakeProvider([FakeStep(text=GOOD)], name="openai")
    gw = AIGateway(
        provider,
        ModelRegistry.from_file(REGISTRY_FILE),
        default_provider="openai",
        config=GatewayConfig(backoff_base_s=0.0, data_mode="real_data", synthetic_test_opt_in=opt_in),
    )
    with pytest.raises(GatewayError) as caught:
        await gw.invoke(request())
    assert caught.value.code == "privacy_policy_blocked" and provider.requests == []


async def test_the_gateway_sends_nothing_for_luna_in_synthetic_mode_without_the_opt_in() -> None:
    provider = FakeProvider([FakeStep(text=GOOD)], name="openai")
    gw = AIGateway(
        provider,
        ModelRegistry.from_file(REGISTRY_FILE),
        default_provider="openai",
        config=GatewayConfig(backoff_base_s=0.0, data_mode="synthetic_only", synthetic_test_opt_in=False),
    )
    with pytest.raises(GatewayError) as caught:
        await gw.invoke(request())
    assert caught.value.code == "privacy_policy_blocked" and provider.requests == []
