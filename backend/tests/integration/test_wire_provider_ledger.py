"""The REAL adapter + REAL gateway + REAL Postgres ledger and budget reservation, against the LOCAL wire server.

REAL: adapter HTTP contract, gateway, PostgresUsageSink, PostgresReservationStore, app_system role.
FAKE: the model provider (tests/wire_provider.py). Nothing here is a real-provider test."""

import asyncio
import contextlib
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from typing import Any

import pytest
from pydantic import SecretStr

from app.ai import reasoning
from app.ai.budget import LedgerBudgetGuard
from app.ai.gateway import GatewayConfig
from app.ai.probe import run_probe
from app.ai.types import CallContext, GatewayError
from app.ai.usage import (
    LedgerWriteError,
    PostgresReservationStore,
    PostgresSpendReader,
    PostgresUsageSink,
    UsageRecord,
)
from app.auth.dependencies import CurrentUser
from app.db.database import Database, create_engine
from tests.ai_support import WIRE_KEY, wire_gateway
from tests.integration.conftest import Admin, insert_case
from tests.wire_provider import WireServer

pytestmark = pytest.mark.anyio
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


@pytest.fixture(scope="module")
def server() -> Iterator[WireServer]:
    s = WireServer(port=18213, expected_key=WIRE_KEY)
    s.start()
    yield s
    s.stop()


@pytest.fixture(autouse=True)
async def _clean(server: WireServer, admin: Admin) -> None:
    server.calls.clear()
    server._script.clear()
    await admin("delete from public.ai_budget_reservations")


@pytest.fixture
async def processes(
    app_database_url: SecretStr, system_database_url: SecretStr
) -> AsyncIterator[list[Database]]:
    dbs = [Database(create_engine(app_database_url), create_engine(system_database_url)) for _ in range(4)]
    yield dbs
    for db in dbs:
        await db.dispose()


async def ctx(database: Database, make_user: MakeUser, node: str = "synthetic_probe") -> CallContext:
    user = await make_user()
    case = (await insert_case(database, user))["case"]
    return CallContext(
        request_id="req_wire_contract_0001",
        case_id=str(case),
        owner_user_id=str(user.user_id),
        node_id=node,
        purpose="synthetic.probe",
    )


async def guard_for(database: Database, headroom: int) -> LedgerBudgetGuard:
    spent = await PostgresSpendReader(database).total_micro_usd()
    return LedgerBudgetGuard(spent + headroom, store=PostgresReservationStore(database), reserve_fraction=0.0)


async def test_the_synthetic_probe_leaves_one_complete_ledger_row_and_releases_its_reservation(
    server: WireServer, database: Database, make_user: MakeUser, admin: Admin
) -> None:
    context = await ctx(database, make_user)
    gateway, _ = wire_gateway(
        server, sink=PostgresUsageSink(database), guard=await guard_for(database, 100_000_000)
    )
    result = await run_probe(gateway, context)
    assert result.output.status == "ok"
    (row,) = await admin(
        "select provider, model, node, purpose, tier, input_tokens, output_tokens, cost_micro_usd, attempts,"
        " outcome, request_id, entry_key, created_at from public.model_usage where case_id = :c",
        {"c": context.case_id},
    )
    assert (row["provider"], row["model"], row["node"], row["purpose"]) == (
        "openai",
        "test-fixture-model-1",
        "synthetic_probe",
        "synthetic.probe",
    )
    assert row["input_tokens"] == result.usage.input_tokens > 0 and row["output_tokens"] > 0
    assert row["cost_micro_usd"] == round(row["input_tokens"] * 1.0 + row["output_tokens"] * 2.0)
    assert (row["attempts"], row["outcome"], row["request_id"]) == (1, "success", "req_wire_contract_0001")
    assert row["entry_key"].endswith(":0") and row["created_at"] is not None
    assert (await admin("select count(*)::int as n from public.ai_budget_reservations"))[0]["n"] == 0


async def test_an_ambiguous_timeout_is_recorded_at_its_worst_case_in_the_database(
    server: WireServer, database: Database, make_user: MakeUser, admin: Admin
) -> None:
    context = await ctx(database, make_user)
    gateway, _ = wire_gateway(
        server,
        sink=PostgresUsageSink(database),
        guard=await guard_for(database, 100_000_000),
        config=GatewayConfig(backoff_base_s=0.0, request_timeout_s=0.3),
    )
    server.behave("timeout")
    with pytest.raises(GatewayError) as failed:
        await run_probe(gateway, context)
    assert failed.value.code == "provider_timeout" and len(server.calls) == 1
    (row,) = await admin(
        "select outcome, input_tokens, output_tokens, cost_micro_usd from public.model_usage where case_id = :c",
        {"c": context.case_id},
    )
    assert row["outcome"] == "ambiguous_provider_timeout" and (row["input_tokens"], row["output_tokens"]) == (
        0,
        0,
    )
    assert row["cost_micro_usd"] > 0
    assert (await admin("select count(*)::int as n from public.ai_budget_reservations"))[0]["n"] == 0


class BrokenSink(PostgresUsageSink):
    async def record(self, record: UsageRecord) -> None:
        raise LedgerWriteError("write_failed")


async def test_a_ledger_failure_with_the_real_adapter_holds_the_reservation_in_postgres(
    server: WireServer, database: Database, make_user: MakeUser, admin: Admin
) -> None:
    context = await ctx(database, make_user)
    gateway, _ = wire_gateway(server, sink=BrokenSink(database), guard=await guard_for(database, 100_000_000))
    with pytest.raises(GatewayError) as failed:
        await run_probe(gateway, context)
    assert failed.value.code == "ledger_unavailable" and len(server.calls) == 1
    (held,) = await admin(
        "select held, expires_at = 'infinity' as forever from public.ai_budget_reservations"
    )
    assert held["held"] and held["forever"]


async def test_concurrent_calls_from_four_processes_never_exceed_the_budget(
    server: WireServer, processes: list[Database], make_user: MakeUser, admin: Admin
) -> None:
    """Room for N probe calls; many more are attempted at once from four independent connection pools."""
    from app.ai.budget import estimate_input_tokens
    from app.ai.probe import PROBE_SYSTEM, PROBE_USER

    # The worst case the gateway reserves for one call (test-fixture prices): the input estimate plus the output
    # budget it will actually send, which carries the reasoning headroom of the main medium effort (2 x 200).
    effort = reasoning.effective_effort("synthetic_probe", "synthetic.probe", None)
    output_budget = reasoning.output_budget(200, effort, 2048)
    assert effort == "medium" and output_budget == 400
    spec_cost = round(estimate_input_tokens(PROBE_SYSTEM + PROBE_USER) * 1.0 + output_budget * 2.0)
    per_call = spec_cost * 2  # the reservation covers the schema re-ask too
    contexts = [await ctx(processes[0], make_user) for _ in range(4)]
    spent = await PostgresSpendReader(processes[0]).total_micro_usd()
    headroom = per_call * 3 + per_call // 2  # exactly three calls fit

    def gateway_for(i: int) -> Any:
        guard = LedgerBudgetGuard(
            spent + headroom, store=PostgresReservationStore(processes[i]), reserve_fraction=0.0
        )
        return wire_gateway(server, sink=PostgresUsageSink(processes[i]), guard=guard)[0]

    gateways = [gateway_for(i) for i in range(4)]
    server.behave("hang_then_ok", times=40)  # keep every call in flight long enough to overlap
    results = await asyncio.gather(
        *(run_probe(gateways[i % 4], contexts[i % 4]) for i in range(24)), return_exceptions=True
    )
    ok = [r for r in results if not isinstance(r, BaseException)]
    refused = [r for r in results if isinstance(r, GatewayError) and r.code == "total_budget_exceeded"]
    assert len(ok) == 3 and len(refused) == 21 and len(server.calls) == 3
    after = await PostgresSpendReader(processes[0]).total_micro_usd()
    assert after - spent <= headroom
    assert (await admin("select count(*)::int as n from public.ai_budget_reservations"))[0]["n"] == 0


async def test_the_canary_key_is_in_no_database_row_after_success_and_every_failure_path(
    server: WireServer, database: Database, make_user: MakeUser, admin: Admin
) -> None:
    for behavior in ("ok", "unauthorized", "malformed", "timeout", "rate_limit", "bad_schema", "refusal"):
        server.behave(behavior, times=5)
        context = await ctx(database, make_user)
        gateway, _ = wire_gateway(
            server,
            sink=PostgresUsageSink(database),
            guard=await guard_for(database, 100_000_000),
            config=GatewayConfig(backoff_base_s=0.0, request_timeout_s=0.3),
        )
        with contextlib.suppress(GatewayError):
            await run_probe(gateway, context)
        server._script.clear()
    tables = [
        r["tablename"] for r in await admin("select tablename from pg_tables where schemaname = 'public'")
    ]
    assert "model_usage" in tables and "analysis_artifacts" in tables
    for table in tables:
        rows = await admin(
            f'select count(*)::int as n from public."{table}" t where t::text like :pattern',
            {"pattern": f"%{WIRE_KEY[:20]}%"},
        )
        assert rows[0]["n"] == 0, f"the key (or a prefix of it) is in public.{table}"
