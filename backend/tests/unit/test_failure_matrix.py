"""Failure matrix (A-K): the REAL adapter and gateway against the LOCAL wire server (NOT a real provider).

Every row asserts the same four things, so the behaviour is deterministic and fail-closed:
  * the gateway error code,
  * how many requests actually reached the provider (retries only for what is certainly unprocessed),
  * what the ledger recorded (authoritative usage, or the worst-case estimate for an AMBIGUOUS call, never a
    fabricated token count),
  * that no unapproved provider or model was ever substituted."""

from collections.abc import Iterator
from typing import Any

import pytest

from app.ai.budget import InMemoryReservationStore, InMemorySpendReader, LedgerBudgetGuard
from app.ai.gateway import GatewayConfig
from app.ai.probe import run_probe
from app.ai.types import GatewayError
from app.ai.usage import InMemoryUsageSink, LedgerWriteError, UsageRecord
from tests.ai_support import VERIFIED_FIXTURE, WIRE_KEY, verified_registry_raw, wire_gateway
from tests.wire_provider import WireServer

pytestmark = pytest.mark.anyio
CAP = 50_000_000


@pytest.fixture(scope="module")
def server() -> Iterator[WireServer]:
    s = WireServer(port=18212, expected_key=WIRE_KEY)
    s.start()
    yield s
    s.stop()


class Rig:
    def __init__(self, server: WireServer, **kw: Any) -> None:
        server.calls.clear()
        server._script.clear()
        self.server = server
        self.sink = kw.pop("sink", None) or InMemoryUsageSink()
        self.store = InMemoryReservationStore(InMemorySpendReader(self.sink))
        self.guard = LedgerBudgetGuard(kw.pop("cap", CAP), store=self.store, reserve_fraction=0.0)
        self.gateway, _ = wire_gateway(server, sink=self.sink, guard=self.guard, **kw)

    async def failing(self) -> GatewayError:
        with pytest.raises(GatewayError) as failed:
            await run_probe(self.gateway)
        return failed.value

    @property
    def spent(self) -> int:
        return self.sink.total_cost_micro_usd()


# ── A. provider unavailable ─────────────────────────────────────────────────────────────────────────
async def test_a_unavailable_503_is_retried_then_exhausted_and_costs_nothing(server: WireServer) -> None:
    rig = Rig(server)
    server.behave("unavailable", times=5)
    error = await rig.failing()
    assert error.code == "retries_exhausted" and len(server.calls) == 3 and rig.spent == 0
    assert (await rig.store.totals())[1] == 0


async def test_a_nothing_listening_is_retried_then_exhausted_and_costs_nothing(server: WireServer) -> None:
    dead = WireServer(port=18299)  # never started: a refused connection, certainly not processed
    gateway, sink = wire_gateway(dead)
    with pytest.raises(GatewayError) as failed:
        await run_probe(gateway)
    assert failed.value.code == "retries_exhausted"
    assert gateway.metrics.snapshot()["retries"] == 2 and sink.total_cost_micro_usd() == 0


# ── B. invalid credentials ──────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("behavior", ["unauthorized", "forbidden"])
async def test_b_bad_credentials_fail_at_once_without_retry_or_cost(
    server: WireServer, behavior: str
) -> None:
    rig = Rig(server)
    server.behave(behavior, times=5)
    error = await rig.failing()
    assert error.code == "provider_auth_failed" and len(server.calls) == 1 and rig.spent == 0


async def test_b_a_wrong_key_is_refused_by_the_server_and_never_retried(server: WireServer) -> None:
    rig = Rig(server, key="sk-not-the-right-key-" + "z" * 20)
    error = await rig.failing()
    assert error.code == "provider_auth_failed" and len(server.calls) == 1
    assert server.calls[0].had_authorization and not server.calls[0].authorization_ok


# ── C. timeout (ambiguous) ──────────────────────────────────────────────────────────────────────────
async def test_c_a_timeout_is_ambiguous_never_retried_and_recorded_at_the_worst_case_estimate(
    server: WireServer,
) -> None:
    rig = Rig(server, config=GatewayConfig(backoff_base_s=0.0, request_timeout_s=0.3))
    server.behave("timeout", times=5)
    error = await rig.failing()
    assert error.code == "provider_timeout" and error.ambiguous and len(server.calls) == 1
    (row,) = rig.sink.records
    assert row.outcome == "ambiguous_provider_timeout" and (row.input_tokens, row.output_tokens) == (0, 0)
    assert row.cost_micro_usd and row.cost_micro_usd > 0
    assert (await rig.store.totals())[1] == 0, "released only AFTER the (estimated) cost was recorded"
    assert rig.spent == row.cost_micro_usd


# ── D. rate limit ───────────────────────────────────────────────────────────────────────────────────
async def test_d_a_rate_limit_is_retried_and_the_retry_succeeds(server: WireServer) -> None:
    rig = Rig(server)
    server.behave("rate_limit", times=1)
    result = await run_probe(rig.gateway)
    assert result.attempts == 2 and len(server.calls) == 2
    assert len(rig.sink.records) == 1 and rig.sink.records[0].outcome == "success"


async def test_d_a_persistent_rate_limit_is_exhausted_without_cost(server: WireServer) -> None:
    rig = Rig(server)
    server.behave("rate_limit", times=9)
    error = await rig.failing()
    assert error.code == "retries_exhausted" and len(server.calls) == 3 and rig.spent == 0


# ── E. malformed JSON (a 2xx we cannot read may still have been billed) ─────────────────────────────
@pytest.mark.parametrize(
    "behavior", ["malformed", "no_usage", "bad_usage", "failed", "server_error", "bad_gateway"]
)
async def test_e_unreadable_or_unmeasurable_answers_are_ambiguous_and_priced_at_the_estimate(
    server: WireServer, behavior: str
) -> None:
    rig = Rig(server)
    server.behave(behavior, times=5)
    error = await rig.failing()
    assert error.ambiguous and len(server.calls) == 1, "never retried"
    (row,) = rig.sink.records
    assert row.outcome.startswith("ambiguous_") and (row.input_tokens, row.output_tokens) == (0, 0)
    assert row.cost_micro_usd and row.cost_micro_usd > 0


async def test_e_a_redirect_is_a_refusal_not_followed_and_costs_nothing(server: WireServer) -> None:
    rig = Rig(server)
    server.behave("redirect", times=3)
    error = await rig.failing()
    assert error.code == "provider_unexpected_redirect" and len(server.calls) == 1 and rig.spent == 0


# ── F. schema validation failure ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("behavior", ["bad_schema", "not_json_text", "incomplete"])
async def test_f_invalid_structured_output_is_re_asked_once_then_fails_and_both_calls_are_paid(
    server: WireServer, behavior: str
) -> None:
    rig = Rig(server)
    server.behave(behavior, times=5)
    error = await rig.failing()
    assert error.code == "schema_validation_failed" and not error.ambiguous
    assert len(server.calls) == 2, "one re-ask (schema_retries=1), no more"
    (row,) = rig.sink.records
    assert row.input_tokens > 0 and row.output_tokens > 0, (
        "authoritative usage of BOTH calls is on the ledger"
    )
    assert row.cost_micro_usd and row.cost_micro_usd > 0


async def test_f_a_refusal_is_final_never_re_asked_and_its_usage_is_counted(server: WireServer) -> None:
    rig = Rig(server)
    server.behave("refusal", times=5)
    error = await rig.failing()
    assert error.code == "provider_refused" and len(server.calls) == 1
    assert rig.sink.records[0].input_tokens > 0


# ── G. budget exhausted ─────────────────────────────────────────────────────────────────────────────
async def test_g_an_exhausted_budget_refuses_before_any_request_is_sent(server: WireServer) -> None:
    rig = Rig(server, cap=10)  # smaller than one call's worst case
    error = await rig.failing()
    assert error.code == "total_budget_exceeded" and server.calls == []


# ── H. ledger unavailable ───────────────────────────────────────────────────────────────────────────
class BrokenLedger(InMemoryUsageSink):
    async def record(self, record: UsageRecord) -> None:
        raise LedgerWriteError("write_failed")


async def test_h_a_ledger_failure_fails_the_call_and_holds_the_reservation(server: WireServer) -> None:
    rig = Rig(server, sink=BrokenLedger())
    error = await rig.failing()
    assert error.code == "ledger_unavailable" and len(server.calls) == 1
    assert (await rig.store.totals())[1] > 0, "the paid call's worst case is still counted"


# ── I. privacy verification missing ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("state", ["requestable", "unverified", "unsuitable"])
async def test_i_an_unverified_provider_is_refused_before_any_request_is_sent(
    server: WireServer, state: str
) -> None:
    from unittest.mock import patch

    raw = verified_registry_raw()
    raw["providers"]["openai"] = {"data_handling": {**VERIFIED_FIXTURE, "zero_retention": state}}
    with patch("app.ai.registry._check_models_against_providers"):  # a hand-built, inconsistent registry
        rig = Rig(server, registry_raw=raw)
    error = await rig.failing()
    assert error.code == "privacy_policy_blocked" and server.calls == []


# ── J. unpriced model ───────────────────────────────────────────────────────────────────────────────
async def test_j_an_unpriced_model_is_refused_before_any_request_is_sent(server: WireServer) -> None:
    raw = verified_registry_raw()
    raw["models"]["test-fixture-model-1"].update(
        {"priced": False, "input_per_mtok_usd": 0, "output_per_mtok_usd": 0, "pricing": {}}
    )
    rig = Rig(server, registry_raw=raw)
    error = await rig.failing()
    assert error.code == "budget_unpriced_model" and server.calls == []


# ── K. fallback unavailable ─────────────────────────────────────────────────────────────────────────
def chain_registry(second: dict[str, Any] | None) -> dict[str, Any]:
    """synthetic_probe: openai first, then a second provider (or none)."""
    raw = verified_registry_raw()
    if second is not None:
        raw["providers"]["second"] = {"data_handling": second}
        raw["routes"]["second"] = {1: "second-model"}
        raw["models"]["second-model"] = {
            **raw["models"]["test-fixture-model-1"],
            "provider": "second",
            "enabled": second.get("zero_retention") == "verified",
        }
        raw["tasks"]["synthetic_probe"] = [
            {"provider": "openai", "tier": 1},
            {"provider": "second", "tier": 1},
        ]
    return raw


@pytest.mark.parametrize("second", [{"zero_retention": "requestable"}, None])
async def test_k_with_no_approved_fallback_the_primary_failure_is_the_answer(
    server: WireServer, second: dict[str, Any] | None
) -> None:
    rig = Rig(server, registry_raw=chain_registry(second))
    server.behave("unavailable", times=9)
    error = await rig.failing()
    assert error.code == "retries_exhausted" and len(server.calls) == 3
    assert {r.provider for r in rig.sink.records} == {"openai"}, "no other provider was ever used"


async def test_k_a_verified_fallback_that_is_not_configured_in_the_gateway_is_skipped_not_guessed(
    server: WireServer,
) -> None:
    rig = Rig(
        server, registry_raw=chain_registry(dict(VERIFIED_FIXTURE))
    )  # verified, but no adapter was given
    server.behave("unavailable", times=9)
    error = await rig.failing()
    assert error.code == "retries_exhausted" and {r.provider for r in rig.sink.records} == {"openai"}
