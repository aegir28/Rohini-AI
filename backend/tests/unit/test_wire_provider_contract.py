"""The REAL OpenAI adapter and the REAL gateway against a LOCAL wire-compatible server.

REAL here: the adapter's HTTP request/response handling over a TCP connection, the gateway, schema validation,
the usage ledger and the budget guard. FAKE: the model provider (tests/wire_provider.py: scripted, no network,
no key). Nothing in this file is a real-provider test."""

from collections.abc import Iterator

import pytest

from app.ai.budget import InMemoryReservationStore, InMemorySpendReader, LedgerBudgetGuard
from app.ai.probe import SyntheticProbeOutput, run_probe
from app.ai.registry import ModelRegistry
from app.ai.usage import InMemoryUsageSink
from tests.ai_support import WIRE_KEY, verified_registry_raw, wire_gateway
from tests.wire_provider import PROBE_ANSWER, WireServer

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def server() -> Iterator[WireServer]:
    s = WireServer(port=18211, expected_key=WIRE_KEY)
    s.start()
    yield s
    s.stop()


@pytest.fixture(autouse=True)
def _reset(server: WireServer) -> Iterator[None]:
    server.calls.clear()
    server._script.clear()
    yield


async def test_the_request_has_the_wire_shape_the_provider_expects(server: WireServer) -> None:
    gateway, _ = wire_gateway(server)
    await run_probe(gateway)
    (call,) = server.calls
    assert call.path == "/v1/responses" and call.content_type.startswith("application/json")
    assert call.had_authorization and call.authorization_ok, "the key travels in the Authorization header"
    body = call.body
    assert body["store"] is False, "sent, but this is a request parameter, not proof of zero retention"
    assert (
        body["model"] == "test-fixture-model-1" and body["max_output_tokens"] == 400
    )  # 200 requested, doubled by the medium-effort headroom
    assert [m["role"] for m in body["input"]] == ["system", "user"]
    fmt = body["text"]["format"]
    assert fmt["type"] == "json_schema" and fmt["name"] == "SyntheticProbeOutput" and fmt["strict"] is False
    assert fmt["schema"]["properties"].keys() == {"status", "summary", "facts"}
    assert "SYN-0001" in body["input"][1]["content"], "only the fixed synthetic sentence is ever sent"


async def test_the_synthetic_probe_goes_adapter_to_validation_to_usage_to_ledger_to_budget(
    server: WireServer,
) -> None:
    sink = InMemoryUsageSink()
    store = InMemoryReservationStore(InMemorySpendReader(sink))
    guard = LedgerBudgetGuard(10_000_000, store=store, reserve_fraction=0.0)
    gateway, _ = wire_gateway(server, sink=sink, guard=guard)
    result = await run_probe(gateway)
    assert isinstance(result.output, SyntheticProbeOutput)
    assert result.output.model_dump() == PROBE_ANSWER
    assert result.provider == "openai" and result.model == "test-fixture-model-1"
    # Usage is the server's authoritative `usage`, cost is the registry's (test-fixture) price: 1.0 / 2.0 USD per Mtok.
    (row,) = sink.records
    assert (row.provider, row.model, row.outcome) == ("openai", "test-fixture-model-1", "success")
    assert (
        row.input_tokens == result.usage.input_tokens > 0
        and row.output_tokens == result.usage.output_tokens > 0
    )
    expected = round(row.input_tokens * 1.0 + row.output_tokens * 2.0)  # micro-USD at $/Mtok
    assert row.cost_micro_usd == expected
    assert row.entry_key and row.entry_key.endswith(":0") and row.request_id
    assert (await store.totals()) == (expected, 0), "recorded, then the reservation was released"


async def test_an_unknown_model_price_is_refused_before_any_request_is_sent(server: WireServer) -> None:
    from app.ai.types import GatewayError

    raw = verified_registry_raw()
    raw["models"]["test-fixture-model-1"].update(
        {"priced": False, "input_per_mtok_usd": 0, "output_per_mtok_usd": 0, "pricing": {}}
    )
    guard = LedgerBudgetGuard(10_000_000, InMemorySpendReader(InMemoryUsageSink()), reserve_fraction=0.0)
    gateway, _ = wire_gateway(server, guard=guard, registry_raw=raw)
    with pytest.raises(GatewayError) as refused:
        await run_probe(gateway)
    assert refused.value.code == "budget_unpriced_model" and server.calls == []


def test_the_registry_object_is_what_the_adapter_priced_with() -> None:
    reg = ModelRegistry.from_dict(verified_registry_raw())
    spec = reg.resolve("openai", 1)
    assert spec.currency == "USD" and spec.pricing_source and spec.pricing_verified_at
