"""Cross-process budget reservation against the real `app_system` role (migration 20261009000001).

"Process" here is a separate `Database` with its own engine and connection pool and its own `LedgerBudgetGuard`:
nothing is shared between them in memory, so the only thing that can stop them overspending is the database."""

import asyncio
from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.ai.budget import LedgerBudgetGuard
from app.ai.types import GatewayError
from app.ai.usage import AIMetrics, PostgresReservationStore, PostgresSpendReader
from app.auth.dependencies import CurrentUser
from app.db.database import Database, SystemOperation, create_engine
from tests.integration.conftest import Admin, insert_case

pytestmark = pytest.mark.anyio
UNIT = 10_000  # micro-USD per call in these tests
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


@pytest.fixture
async def clean_reservations(admin: Admin) -> None:
    await admin("delete from public.ai_budget_reservations")


@pytest.fixture
async def processes(
    app_database_url: SecretStr, system_database_url: SecretStr
) -> AsyncIterator[list[Database]]:
    dbs = [Database(create_engine(app_database_url), create_engine(system_database_url)) for _ in range(4)]
    yield dbs
    for db in dbs:
        await db.dispose()


async def _guard(
    db: Database, spent_now: int, units: int, metrics: AIMetrics | None = None
) -> LedgerBudgetGuard:
    """A guard whose usable budget leaves room for exactly `units` more calls of UNIT."""
    return LedgerBudgetGuard(
        spent_now + units * UNIT,
        store=PostgresReservationStore(db),
        reserve_fraction=0.0,
        metrics=metrics,
    )


async def _spent(db: Database) -> int:
    return await PostgresSpendReader(db).total_micro_usd()


async def test_concurrent_reservations_from_many_processes_never_exceed_the_budget(
    processes: list[Database], clean_reservations: None
) -> None:
    spent = await _spent(processes[0])
    guards = [await _guard(db, spent, 10) for db in processes]  # budget for exactly 10 calls

    async def one(guard: LedgerBudgetGuard) -> str | None:
        try:
            return await guard.reserve(UNIT)
        except GatewayError as exc:
            assert exc.code == "total_budget_exceeded"
            return None

    results = await asyncio.gather(*(one(guards[i % len(guards)]) for i in range(60)))
    granted = [r for r in results if r is not None]
    assert len(granted) == 10, (
        "exactly the budget's worth of calls may hold a reservation, across all processes"
    )
    assert len(set(granted)) == 10


async def test_a_release_frees_budget_for_another_process(
    processes: list[Database], clean_reservations: None
) -> None:
    spent = await _spent(processes[0])
    a, b = await _guard(processes[0], spent, 1), await _guard(processes[1], spent, 1)
    token = await a.reserve(UNIT)
    with pytest.raises(GatewayError) as full:
        await b.reserve(UNIT)
    assert full.value.code == "total_budget_exceeded"
    await a.release(token)
    assert await b.reserve(UNIT)  # the freed worst case is available again


async def test_recorded_spend_counts_against_the_budget_too(
    processes: list[Database], clean_reservations: None, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    case_id = (await insert_case(processes[0], user))["case"]
    before = await _spent(processes[0])
    guard = await _guard(processes[1], before, 2)
    await admin(
        "insert into public.model_usage (owner_user_id, case_id, purpose, provider, model, tier, input_tokens,"
        " output_tokens, cost_micro_usd, latency_ms, attempts, outcome) values (:o, :c, 'test.spend', 'fake',"
        " 'fake-small', 1, 1, 1, :cost, 1, 1, 'success')",
        {"o": user.user_id, "c": case_id, "cost": 2 * UNIT},
    )
    with pytest.raises(GatewayError) as stop:
        await guard.reserve(UNIT)
    assert stop.value.code == "total_budget_exceeded"


async def test_an_expired_reservation_does_not_lock_the_budget(
    processes: list[Database], clean_reservations: None, admin: Admin
) -> None:
    spent = await _spent(processes[0])
    guard = await _guard(processes[0], spent, 1)
    await guard.reserve(UNIT)
    with pytest.raises(GatewayError):
        await guard.reserve(UNIT)
    # The worker that held it died: its reservation passes its expiry.
    await admin(
        "update public.ai_budget_reservations set created_at = now() - interval '2 hours', expires_at = now() - interval '1 second'"
    )
    assert await guard.reserve(UNIT)
    rows = await admin("select count(*)::int as n from public.ai_budget_reservations")
    assert rows[0]["n"] == 1  # the expired one was cleaned up by the reserve


async def test_unpriced_models_are_still_refused_and_reserve_nothing(
    processes: list[Database], clean_reservations: None, admin: Admin
) -> None:
    spent = await _spent(processes[0])
    metrics = AIMetrics()
    guard = await _guard(processes[0], spent, 5, metrics)
    with pytest.raises(GatewayError) as unpriced:
        await guard.reserve(None)
    assert unpriced.value.code == "budget_unpriced_model"
    assert metrics.snapshot().get("budget_unpriced_refused") == 1
    assert (await admin("select count(*)::int as n from public.ai_budget_reservations"))[0]["n"] == 0


async def test_alerts_still_fire_at_50_80_and_95_percent(
    processes: list[Database], clean_reservations: None, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    case_id = (await insert_case(processes[0], user))["case"]
    base = await _spent(processes[0])
    metrics = AIMetrics()
    guard = LedgerBudgetGuard(
        base + 1_000_000, store=PostgresReservationStore(processes[0]), reserve_fraction=0.0, metrics=metrics
    )
    for spend in (500_000, 300_000, 150_000):  # cumulative 50 %, 80 %, 95 % of the usable budget
        await admin(
            "insert into public.model_usage (owner_user_id, case_id, purpose, provider, model, tier,"
            " input_tokens, output_tokens, cost_micro_usd, latency_ms, attempts, outcome) values (:o, :c,"
            " 'test.alert', 'fake', 'fake-small', 1, 1, 1, :cost, 1, 1, 'success')",
            {"o": user.user_id, "c": case_id, "cost": spend},
        )
        token = await guard.reserve(1)
        await guard.release(token)
    counters = metrics.snapshot()
    assert [counters.get(f"budget_alert_{n}") for n in (50, 80, 95)] == [1, 1, 1]


async def test_the_system_role_can_execute_the_functions_but_touch_no_table(
    database: Database, clean_reservations: None
) -> None:
    async with database.system_session(SystemOperation.AI_BUDGET_RESERVE) as connection:
        token = (
            await connection.execute(
                text("select token from public.ai_budget_reserve(1, 1000000000000, 3600)")
            )
        ).scalar_one()
        assert token is not None
        await connection.execute(text("select public.ai_budget_release(:t)"), {"t": token})
    for statement in (
        "select * from public.ai_budget_reservations",
        "insert into public.ai_budget_reservations (micro_usd, expires_at) values (1, now() + interval '1 hour')",
        "delete from public.ai_budget_reservations",
    ):
        with pytest.raises(DBAPIError):
            async with database.system_session(SystemOperation.AI_BUDGET_RESERVE) as connection:
                await connection.execute(text(statement))


async def test_a_user_session_cannot_reserve_budget(database: Database, make_user: MakeUser) -> None:
    user = await make_user()
    with pytest.raises(DBAPIError):
        async with database.user_session(user) as connection:
            await connection.execute(text("select * from public.ai_budget_reserve(1, 1000000, 3600)"))


async def test_nonsense_requests_are_refused_by_the_database(database: Database) -> None:
    for args in ("0, 100, 3600", "1, 0, 3600", "1, 100, 5", "-1, 100, 3600"):
        with pytest.raises(DBAPIError):
            async with database.system_session(SystemOperation.AI_BUDGET_RESERVE) as connection:
                await connection.execute(text(f"select * from public.ai_budget_reserve({args})"))
