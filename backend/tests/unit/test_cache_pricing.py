"""Prompt-cache pricing: optional cached-input and cache-write prices on a model, the cached / cache-write token
counts on `Usage`, their parsing from the OpenAI adapters, and the cost formula.

Every price below is a TEST FIXTURE chosen so the arithmetic is easy to check. None is a real price: the shipped
registry still holds no price for `gpt-6-luna` (disabled and unpriced) and no cache price for any model."""

import copy
from decimal import Decimal
from typing import Any

import httpx
import pytest
import yaml
from pydantic import SecretStr

from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.providers.openai import OpenAIChatProvider, OpenAIProvider
from app.ai.registry import ModelRegistry, ModelSpec
from app.ai.types import (
    AIConfigError,
    CallContext,
    ChatMessage,
    GatewayError,
    ModelRequest,
    ProviderAmbiguousError,
    Usage,
)
from app.ai.usage import InMemoryUsageSink
from tests.ai_support import GOOD, REGISTRY_FILE, request, verified_registry_raw

pytestmark = pytest.mark.anyio
M = 1_000_000


def spec(**kw: Any) -> ModelSpec:
    base: dict[str, Any] = {
        "id": "fixture",
        "provider": "openai",
        "tier": 1,
        "enabled": True,
        "priced": True,
        "input_per_mtok_usd": Decimal("1.0"),
        "output_per_mtok_usd": Decimal("4.0"),
        "max_output_tokens": 1000,
    }
    return ModelSpec(**{**base, **kw})


CACHE = {"cached_input_per_mtok_usd": Decimal("0.1"), "cache_write_per_mtok_usd": Decimal("1.25")}


# ── Usage ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_usage_keeps_its_old_shape_and_the_cache_parts_default_to_zero() -> None:
    u = Usage(10, 20)
    assert (u.input_tokens, u.output_tokens, u.cached_input_tokens, u.cache_write_tokens) == (10, 20, 0, 0)
    assert Usage() == Usage(0, 0, 0, 0)


def test_usage_adds_every_part() -> None:
    total = Usage(100, 10, 40, 5) + Usage(50, 5, 0, 20)
    assert total == Usage(150, 15, 40, 25)


@pytest.mark.parametrize(
    "args",
    [(-1, 0, 0, 0), (0, -1, 0, 0), (10, 0, -1, 0), (10, 0, 0, -1)],
)
def test_usage_refuses_a_negative_count(args: tuple[int, int, int, int]) -> None:
    with pytest.raises(ValueError, match="negative"):
        Usage(*args)


@pytest.mark.parametrize("args", [(10, 0, 11, 0), (10, 0, 0, 11), (10, 0, 6, 5), (0, 0, 1, 0)])
def test_usage_refuses_cache_parts_that_overlap_the_input(args: tuple[int, int, int, int]) -> None:
    with pytest.raises(ValueError, match="overlap"):
        Usage(*args)


def test_usage_accepts_the_parts_exactly_filling_the_input() -> None:
    assert Usage(10, 0, 6, 4).input_tokens == 10


# ── cost ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_model_without_cache_prices_costs_exactly_what_it_always_did() -> None:
    model = spec()
    plain = model.cost_micro_usd(Usage(1_000, 500))
    assert plain == 1_000 + 2_000  # 1000 in * $1/M + 500 out * $4/M, in micro-USD
    # Whatever the provider reported about caching, there is no cache price: every input token is plain input.
    assert model.cost_micro_usd(Usage(1_000, 500, 400, 100)) == plain
    assert model.worst_case_cost_micro_usd(Usage(1_000, 500, 400, 100)) == plain


def test_the_formula_prices_plain_cached_written_and_output_tokens_separately() -> None:
    model = spec(**CACHE)
    # 500k plain * $1 + 400k cached * $0.10 + 100k written * $1.25 + 500k output * $4 = 0.5 + 0.04 + 0.125 + 2.0
    assert model.cost_micro_usd(Usage(M, 500_000, 400_000, 100_000)) == 2_665_000


def test_a_missing_cache_price_falls_back_to_the_input_price_for_those_tokens() -> None:
    only_cached = spec(cached_input_per_mtok_usd=Decimal("0.1"))
    # written tokens have no price: plain input rate. 900k plain+written * $1 + 100k cached * $0.10 + 0 output
    assert only_cached.cost_micro_usd(Usage(M, 0, 100_000, 500_000)) == 900_000 + 10_000
    only_write = spec(cache_write_per_mtok_usd=Decimal("1.25"))
    # cached tokens have no price here: plain input rate. 500k plain+cached * $1 + 500k written * $1.25
    assert only_write.cost_micro_usd(Usage(M, 0, 100_000, 500_000)) == 500_000 + 625_000


def test_the_worst_case_estimate_never_undercuts_the_actual_cost() -> None:
    model = spec(**CACHE)  # a cache WRITE costs more than plain input
    usage = Usage(M, 500_000, 400_000, 100_000)
    actual, bound = model.cost_micro_usd(usage), model.worst_case_cost_micro_usd(usage)
    assert actual is not None and bound is not None and bound >= actual
    assert bound == int(M * Decimal("1.25") + 500_000 * Decimal("4.0"))  # all input at the dearest rate


def test_an_unpriced_model_has_no_cost_at_all() -> None:
    model = spec(priced=False, input_per_mtok_usd=Decimal(0), output_per_mtok_usd=Decimal(0))
    assert model.cost_micro_usd(Usage(M, M, 10, 10)) is None
    assert model.worst_case_cost_micro_usd(Usage(M, M, 10, 10)) is None


# ── the registry ──────────────────────────────────────────────────────────────────────────────────────────────
def raw_with(**fields: Any) -> dict[str, Any]:
    raw = copy.deepcopy(verified_registry_raw())
    raw["models"]["test-fixture-model-1"].update(fields)
    return raw


def test_the_registry_reads_optional_cache_prices() -> None:
    registry = ModelRegistry.from_dict(
        raw_with(cached_input_per_mtok_usd=0.25, cache_write_per_mtok_usd="1.5")
    )
    model = registry.resolve("openai", 1)
    assert model.cached_input_per_mtok_usd == Decimal("0.25") and model.cache_write_per_mtok_usd == Decimal(
        "1.5"
    )


def test_models_without_the_fields_or_with_null_have_no_cache_price() -> None:
    for raw in (raw_with(), raw_with(cached_input_per_mtok_usd=None, cache_write_per_mtok_usd=None)):
        model = ModelRegistry.from_dict(raw).resolve("openai", 1)
        assert model.cached_input_per_mtok_usd is None and model.cache_write_per_mtok_usd is None


@pytest.mark.parametrize("field", ["cached_input_per_mtok_usd", "cache_write_per_mtok_usd"])
@pytest.mark.parametrize("bad", [-0.1, 0, "free", "NaN", "Infinity", []])
def test_the_registry_refuses_an_invalid_cache_price(field: str, bad: Any) -> None:
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw_with(**{field: bad}))


def test_an_unpriced_model_may_not_carry_a_cache_price() -> None:
    raw = raw_with(
        priced=False, input_per_mtok_usd=0, output_per_mtok_usd=0, cached_input_per_mtok_usd=0.1, pricing={}
    )
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw)


def test_the_shipped_registry_loads_unchanged_with_no_cache_price_anywhere() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    shipped = yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8"))
    assert all(
        "cached_input_per_mtok_usd" not in m and "cache_write_per_mtok_usd" not in m
        for m in shipped["models"].values()
    )
    luna = shipped["models"]["gpt-6-luna"]
    assert luna["enabled"] is False and luna["priced"] is False
    assert luna["input_per_mtok_usd"] == 0 and luna["output_per_mtok_usd"] == 0
    assert registry.configured("openai") == [], "Luna is still off"
    assert {m.id for m in registry.configured("gemini")} == {"gemini-3.1-flash-lite"}, "Gemini is unchanged"


# ── the OpenAI adapters ───────────────────────────────────────────────────────────────────────────────────────
KEY = SecretStr("sk-test-" + "x" * 32)
REQ = ModelRequest(
    model="fixture",
    messages=(ChatMessage("user", "hello"),),
    response_schema={"type": "object"},
    schema_name="Out",
    max_output_tokens=100,
    timeout_s=5,
)


def responses_body(usage: Any) -> dict[str, Any]:
    return {
        "id": "r",
        "model": "m",
        "status": "completed",
        "output": [{"type": "message", "content": [{"type": "output_text", "text": "{}"}]}],
        "usage": usage,
    }


def chat_body(usage: Any) -> dict[str, Any]:
    return {
        "id": "c",
        "model": "m",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}],
        "usage": usage,
    }


async def parse_responses(usage: Any) -> Usage:
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json=responses_body(usage)))
    return (await OpenAIProvider(KEY, client=httpx.AsyncClient(transport=transport)).complete(REQ)).usage


async def parse_chat(usage: Any) -> Usage:
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json=chat_body(usage)))
    return (await OpenAIChatProvider(KEY, client=httpx.AsyncClient(transport=transport)).complete(REQ)).usage


async def test_the_responses_adapter_reads_cached_and_cache_write_tokens() -> None:
    usage = await parse_responses(
        {
            "input_tokens": 1000,
            "output_tokens": 50,
            "input_tokens_details": {"cached_tokens": 600, "cache_write_tokens": 100},
        }
    )
    assert usage == Usage(1000, 50, 600, 100)


async def test_the_chat_adapter_reads_cached_and_cache_write_tokens() -> None:
    usage = await parse_chat(
        {
            "prompt_tokens": 1000,
            "completion_tokens": 50,
            "prompt_tokens_details": {"cached_tokens": 600, "cache_write_tokens": 100, "audio_tokens": 0},
        }
    )
    assert usage == Usage(1000, 50, 600, 100)


async def test_without_a_breakdown_every_token_is_plain_input_in_both_modes() -> None:
    assert await parse_responses({"input_tokens": 11, "output_tokens": 7}) == Usage(11, 7)
    assert await parse_chat({"prompt_tokens": 11, "completion_tokens": 7}) == Usage(11, 7)
    assert await parse_chat(
        {"prompt_tokens": 11, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": None}}
    ) == Usage(11, 7)
    assert await parse_chat(
        {"prompt_tokens": 11, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": 0}}
    ) == Usage(11, 7)


@pytest.mark.parametrize(
    "details",
    [
        {"cached_tokens": 12},  # more cached than the whole prompt
        {"cached_tokens": 6, "cache_write_tokens": 6},  # the parts overlap the input
        {"cached_tokens": -1},
        {"cache_write_tokens": -3},
        {"cached_tokens": "5"},
        {"cached_tokens": True},
        {"cached_tokens": 1.5},
        "cached",
        ["cached_tokens"],
    ],
)
async def test_an_untrustworthy_breakdown_makes_the_call_ambiguous_in_both_modes(details: Any) -> None:
    with pytest.raises(ProviderAmbiguousError) as responses:
        await parse_responses({"input_tokens": 10, "output_tokens": 1, "input_tokens_details": details})
    with pytest.raises(ProviderAmbiguousError) as chat:
        await parse_chat({"prompt_tokens": 10, "completion_tokens": 1, "prompt_tokens_details": details})
    assert str(responses.value) == "provider_usage_inconsistent" == str(chat.value)
    assert "cached" not in str(responses.value).replace("provider_usage_inconsistent", "")


# ── budget enforcement through the gateway ────────────────────────────────────────────────────────────────────
def cache_registry() -> ModelRegistry:
    raw = copy.deepcopy(verified_registry_raw())
    for tier in (1, 2, 3):
        raw["models"][f"test-fixture-model-{tier}"].update(
            input_per_mtok_usd=1.0,
            output_per_mtok_usd=4.0,
            cached_input_per_mtok_usd=0.1,
            cache_write_per_mtok_usd=1.25,
        )
    return ModelRegistry.from_dict(raw)


def gateway(steps: list[FakeStep], **config: Any) -> tuple[AIGateway, InMemoryUsageSink]:
    sink = InMemoryUsageSink()
    gw = AIGateway(
        FakeProvider(steps, name="openai"),
        cache_registry(),
        default_provider="openai",
        config=GatewayConfig(backoff_base_s=0.0, **config),
        sink=sink,
    )
    return gw, sink


async def test_the_recorded_cost_uses_the_cache_formula() -> None:
    gw, sink = gateway([FakeStep(text=GOOD, usage=Usage(M, 500_000, 400_000, 100_000))])
    await gw.invoke(request())
    assert sink.records[-1].cost_micro_usd == 2_665_000


async def test_the_run_budget_counts_the_cache_discounted_cost() -> None:
    # 1M input tokens, 900k of them cached: $0.1 + $0.09... = 190,000 micro-USD, UNDER a 200,000 cap. Priced as
    # plain input it would be 1,000,000 and the second call would be refused.
    steps = [FakeStep(text=GOOD, usage=Usage(M, 0, 900_000, 0)), FakeStep(text=GOOD, usage=Usage(1, 0))]
    gw, _ = gateway(steps, run_budget_micro_usd=200_000)
    ctx = CallContext(run_id="11111111-1111-4111-8111-111111111111", purpose="test.step")
    await gw.invoke(request(context=ctx))
    await gw.invoke(request(context=ctx))  # still inside the budget


async def test_a_call_that_overspends_the_run_budget_stops_the_next_one() -> None:
    steps = [FakeStep(text=GOOD, usage=Usage(M, 0, 0, M)), FakeStep(text=GOOD)]  # all written: $1.25
    gw, _ = gateway(steps, run_budget_micro_usd=1_000_000)
    ctx = CallContext(run_id="22222222-2222-4222-8222-222222222222", purpose="test.step")
    await gw.invoke(request(context=ctx))
    with pytest.raises(GatewayError) as caught:
        await gw.invoke(request(context=ctx))
    assert caught.value.code == "budget_exceeded"


async def test_the_per_call_cap_uses_the_worst_case_so_dear_cache_writes_cannot_slip_under() -> None:
    raw = copy.deepcopy(verified_registry_raw())
    for tier in (1, 2, 3):
        raw["models"][f"test-fixture-model-{tier}"].update(
            input_per_mtok_usd=1.0,
            output_per_mtok_usd=0.000001,
            cached_input_per_mtok_usd=0.1,
            cache_write_per_mtok_usd=1000.0,  # an extreme fixture: a write costs 1000x plain input
        )
    gw = AIGateway(
        FakeProvider([FakeStep(text=GOOD)], name="openai"),
        ModelRegistry.from_dict(raw),
        default_provider="openai",
        config=GatewayConfig(backoff_base_s=0.0),
        sink=InMemoryUsageSink(),
    )
    # Priced as plain input the estimate is a few tens of micro-USD, far under 1,000; at the dearest input rate
    # it is tens of thousands. The cap must be judged against the bound.
    capped = request()
    capped.max_call_cost_micro_usd = 1_000
    with pytest.raises(GatewayError) as caught:
        await gw.invoke(capped)
    assert caught.value.code == "call_cost_cap_exceeded"


async def test_a_model_with_no_price_is_still_refused_by_the_budget_guard() -> None:
    from app.ai.budget import LedgerBudgetGuard

    class NoSpend:
        async def total_cost_micro_usd(self) -> int:
            return 0

    raw = copy.deepcopy(verified_registry_raw())
    for tier in (1, 2, 3):
        raw["models"][f"test-fixture-model-{tier}"].update(
            priced=False, input_per_mtok_usd=0, output_per_mtok_usd=0, pricing={}
        )
    gw = AIGateway(
        FakeProvider([FakeStep(text=GOOD)], name="openai"),
        ModelRegistry.from_dict(raw),
        default_provider="openai",
        config=GatewayConfig(backoff_base_s=0.0),
        guard=LedgerBudgetGuard(10_000_000, NoSpend()),  # type: ignore[arg-type]
        sink=InMemoryUsageSink(),
    )
    with pytest.raises(GatewayError) as caught:
        await gw.invoke(request())
    assert caught.value.code == "budget_unpriced_model"
