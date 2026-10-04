"""Ledger integrity against real Postgres and the real `app_system` role (migration 20261010000001)."""

import asyncio
from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError

from app.ai.budget import LedgerBudgetGuard
from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.registry import ModelRegistry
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
from tests.ai_support import GOOD, REGISTRY_FILE, Sleeper, Summary
from tests.integration.conftest import Admin, insert_case

pytestmark = pytest.mark.anyio
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]
UNIT = 10_000


def rec(
    case: Any, owner: Any, key: str | None, node: str = "agent.general_medicine", cost: int = 7
) -> UsageRecord:
    return UsageRecord(
        purpose="specialist.general_medicine",
        provider="fake",
        model="fake-medium",
        tier=2,
        input_tokens=10,
        output_tokens=5,
        cost_micro_usd=cost,
        latency_ms=1,
        attempts=1,
        outcome="success",
        case_id=str(case),
        owner_user_id=str(owner),
        node_id=node,
        entry_key=key,
    )


@pytest.fixture
async def clean(admin: Admin) -> None:
    await admin("delete from public.ai_budget_reservations")


@pytest.fixture
async def processes(
    app_database_url: SecretStr, system_database_url: SecretStr
) -> AsyncIterator[list[Database]]:
    dbs = [Database(create_engine(app_database_url), create_engine(system_database_url)) for _ in range(4)]
    yield dbs
    for db in dbs:
        await db.dispose()


# ── the sink ────────────────────────────────────────────────────────────────────────────────────────
async def test_writing_the_same_entry_key_twice_leaves_one_row_and_one_cost(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    case = (await insert_case(database, user))["case"]
    sink = PostgresUsageSink(database)
    await sink.record(rec(case, user.user_id, "call-1:0"))
    await sink.record(rec(case, user.user_id, "call-1:0"))  # an uncertain write, retried
    rows = await admin("select cost_micro_usd from public.model_usage where case_id = :c", {"c": case})
    assert [r["cost_micro_usd"] for r in rows] == [7]


async def test_concurrent_retries_of_one_entry_key_still_leave_one_row(
    processes: list[Database], make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    case = (await insert_case(processes[0], user))["case"]
    await asyncio.gather(
        *(PostgresUsageSink(processes[i % 4]).record(rec(case, user.user_id, "race:0")) for i in range(12))
    )
    rows = await admin("select count(*)::int as n from public.model_usage where case_id = :c", {"c": case})
    assert rows[0]["n"] == 1


async def test_a_transient_database_failure_is_retried_and_then_recorded_once(
    database: Database, make_user: MakeUser, admin: Admin, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user()
    case = (await insert_case(database, user))["case"]
    real, calls = database.system_session, {"n": 0}

    def flaky(operation: Any) -> Any:
        calls["n"] += 1
        if calls["n"] <= 2:
            raise OperationalError("insert", {}, ConnectionError("connection lost"))
        return real(operation)

    monkeypatch.setattr(database, "system_session", flaky)
    await PostgresUsageSink(database).record(rec(case, user.user_id, "flaky:0"))
    assert calls["n"] == 3
    rows = await admin("select count(*)::int as n from public.model_usage where case_id = :c", {"c": case})
    assert rows[0]["n"] == 1


async def test_a_permanent_failure_raises_and_is_not_retried(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    case = (await insert_case(database, user))["case"]
    with pytest.raises(LedgerWriteError):
        await PostgresUsageSink(database).record(
            rec(case, user.user_id, "bad:0", node="agent:colon-is-rejected")
        )
    rows = await admin("select count(*)::int as n from public.model_usage where case_id = :c", {"c": case})
    assert rows[0]["n"] == 0


async def test_a_call_with_no_case_context_cannot_be_ledgered_so_it_is_refused_not_dropped(
    database: Database,
) -> None:
    no_context = UsageRecord("p", "fake", "m", 1, 1, 1, 5, 1, 1, "success")
    with pytest.raises(LedgerWriteError):
        await PostgresUsageSink(database).record(no_context)
    await PostgresUsageSink(database, require_context=False).record(no_context)  # explicit opt-out only


# ── holds, across processes ─────────────────────────────────────────────────────────────────────────
async def test_held_reservations_keep_counting_across_processes_until_reconciled(
    processes: list[Database], clean: None, admin: Admin
) -> None:
    spent = await PostgresSpendReader(processes[0]).total_micro_usd()
    guards = [
        LedgerBudgetGuard(spent + 10 * UNIT, store=PostgresReservationStore(db), reserve_fraction=0.0)
        for db in processes
    ]

    async def one(guard: LedgerBudgetGuard) -> str | None:
        try:
            return await guard.reserve(UNIT)
        except GatewayError:
            return None

    granted = [t for t in await asyncio.gather(*(one(guards[i % 4]) for i in range(40))) if t is not None]
    assert len(granted) == 10
    # Every one of those calls "succeeded at the provider" but its ledger write failed: all are held.
    await asyncio.gather(*(guards[i % 4].hold(t) for i, t in enumerate(granted)))
    rows = await admin("select count(*)::int as n from public.ai_budget_reservations where held")
    assert rows[0]["n"] == 10
    with pytest.raises(GatewayError) as full:
        await one_raise(guards[0])
    assert full.value.code in {"total_budget_exceeded", "ledger_unavailable"}
    # Even a long time later, with the reservations "expired" by the clock, nothing was forgotten.
    await admin("update public.ai_budget_reservations set created_at = now() - interval '1 year'")
    other = LedgerBudgetGuard(
        spent + 10 * UNIT, store=PostgresReservationStore(processes[1]), reserve_fraction=0.0
    )
    with pytest.raises(GatewayError) as still_full:
        await other.reserve(UNIT)
    assert still_full.value.code == "total_budget_exceeded"
    # A person reconciles one (the missing ledger row is inserted by hand, then the hold is released).
    await other.release(granted[0])
    assert await other.reserve(UNIT)


async def one_raise(guard: LedgerBudgetGuard) -> str:
    return await guard.reserve(UNIT)


# ── the whole path: gateway + real ledger + real reservation store ──────────────────────────────────
class BrokenSink(PostgresUsageSink):
    async def record(self, record: UsageRecord) -> None:
        raise LedgerWriteError("write_failed")


async def test_gateway_with_a_broken_ledger_fails_the_call_and_holds_its_reservation_in_postgres(
    database: Database, make_user: MakeUser, clean: None, admin: Admin
) -> None:
    user = await make_user()
    case = (await insert_case(database, user))["case"]
    spent = await PostgresSpendReader(database).total_micro_usd()
    guard = LedgerBudgetGuard(
        spent + 100_000_000, store=PostgresReservationStore(database), reserve_fraction=0.0
    )
    provider = FakeProvider([FakeStep(text=GOOD)])
    gateway = AIGateway(
        provider,
        ModelRegistry.from_file(REGISTRY_FILE),
        config=GatewayConfig(max_attempts=1, schema_retries=0),
        sink=BrokenSink(database),
        guard=guard,
        sleep=Sleeper(),
    )
    with pytest.raises(GatewayError) as failed:
        await gateway.invoke(
            GatewayRequest(
                schema=Summary,
                system="s",
                segments=[PromptSegment("hello", "free_text")],
                context=CallContext(run_id=None, case_id=str(case), owner_user_id=str(user.user_id)),
            )
        )
    assert failed.value.code == "ledger_unavailable"
    rows = await admin(
        "select held, micro_usd, expires_at = 'infinity' as forever from public.ai_budget_reservations"
    )
    assert len(rows) == 1 and rows[0]["held"] and rows[0]["forever"] and rows[0]["micro_usd"] > 0
    usage = await admin("select count(*)::int as n from public.model_usage where case_id = :c", {"c": case})
    assert usage[0]["n"] == 0, "the cost is in the held reservation, not (yet) in the ledger"


async def test_gateway_with_a_working_ledger_writes_one_row_with_the_entry_key_and_releases_after(
    database: Database, make_user: MakeUser, clean: None, admin: Admin
) -> None:
    user = await make_user()
    case = (await insert_case(database, user))["case"]
    spent = await PostgresSpendReader(database).total_micro_usd()
    guard = LedgerBudgetGuard(
        spent + 100_000_000, store=PostgresReservationStore(database), reserve_fraction=0.0
    )
    gateway = AIGateway(
        FakeProvider([FakeStep(text=GOOD)]),
        ModelRegistry.from_file(REGISTRY_FILE),
        config=GatewayConfig(max_attempts=1, schema_retries=0),
        sink=PostgresUsageSink(database),
        guard=guard,
        sleep=Sleeper(),
    )
    await gateway.invoke(
        GatewayRequest(
            schema=Summary,
            system="s",
            segments=[PromptSegment("hello", "free_text")],
            context=CallContext(
                run_id=None, case_id=str(case), owner_user_id=str(user.user_id), node_id="n1"
            ),
        )
    )
    usage = await admin(
        "select entry_key, cost_micro_usd from public.model_usage where case_id = :c", {"c": case}
    )
    assert len(usage) == 1 and usage[0]["entry_key"].endswith(":0") and usage[0]["cost_micro_usd"] > 0
    assert (await admin("select count(*)::int as n from public.ai_budget_reservations"))[0]["n"] == 0
