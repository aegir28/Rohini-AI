"""Usage, cost and budget tracking. One `UsageRecord` per gateway call, never any content.

Cost is integer micro-USD, or None when the model has no price entered yet (unknown, not invented).
"""

import asyncio
import logging
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError

from app.db.database import Database, SystemOperation

logger = logging.getLogger("advisorai.ai")


class LedgerWriteError(Exception):
    """A usage row could not be durably recorded. The message is a fixed code, never content. The gateway
    treats this as a failed call (fail closed): see docs/adr/0012 (accounting invariant)."""


@dataclass(frozen=True, slots=True)
class UsageRecord:
    purpose: str
    provider: str
    model: str
    tier: int
    input_tokens: int
    output_tokens: int
    cost_micro_usd: int | None
    latency_ms: int
    attempts: int
    outcome: str  # "success" or a short failure code
    request_id: str | None = None
    run_id: str | None = None
    case_id: str | None = None
    owner_user_id: str | None = None
    node_id: str | None = None
    # One per gateway candidate attempt (unique per call, stable across the sink's own write retries): the
    # ledger keeps at most one row per key, so retrying an uncertain write can never double-count.
    entry_key: str | None = None


class UsageSink(Protocol):
    async def record(self, record: UsageRecord) -> None:
        """Durably record one call, idempotently by `entry_key`. Raises `LedgerWriteError` if it cannot."""
        ...


class InMemoryUsageSink:
    """For tests and the fake-provider demo."""

    def __init__(self) -> None:
        self.records: list[UsageRecord] = []

    async def record(self, record: UsageRecord) -> None:
        if record.entry_key is not None and any(r.entry_key == record.entry_key for r in self.records):
            return
        self.records.append(record)

    def total_cost_micro_usd(self) -> int:
        return sum(r.cost_micro_usd or 0 for r in self.records)


_INSERT = text(
    "insert into public.model_usage (owner_user_id, case_id, run_id, node, purpose, provider, model, tier,"
    " input_tokens, output_tokens, cost_micro_usd, latency_ms, attempts, outcome, request_id, entry_key)"
    " values (:owner, :case, :run, :node, :purpose, :provider, :model, :tier,"
    " :input_tokens, :output_tokens, :cost, :latency_ms, :attempts, :outcome, :request_id,"
    " :entry_key)"
    # The same entry_key written again (a retry after an uncertain failure) is a no-op, never a second row.
    " on conflict do nothing"
)
_WRITE_TRIES = 3


def _transient(exc: Exception) -> bool:
    """Worth retrying: the connection or the server was unavailable, not the row being wrong."""
    if isinstance(exc, OperationalError | InterfaceError | OSError | TimeoutError):
        return True
    return isinstance(exc, DBAPIError) and exc.connection_invalidated


class PostgresUsageSink:
    """Writes `public.model_usage` on the SYSTEM path (INSERT only), FAIL CLOSED.

    A usage row is what makes a call count against the budget, so a row that cannot be written is never
    swallowed: transient failures are retried (idempotent by `entry_key`), then `LedgerWriteError` is raised
    and the gateway fails the call and holds its budget reservation. A call with no case context has no row to
    belong to; with `require_context` (the default) that is also an error, not silent un-metered spend."""

    def __init__(self, database: Database, *, require_context: bool = True) -> None:
        self._database = database
        self._require_context = require_context

    async def record(self, record: UsageRecord) -> None:
        if record.case_id is None or record.owner_user_id is None:
            if self._require_context:
                raise LedgerWriteError("no_case_context")
            return
        params = {
            "owner": uuid.UUID(record.owner_user_id),
            "case": uuid.UUID(record.case_id),
            "run": uuid.UUID(record.run_id) if record.run_id else None,
            "node": record.node_id,
            "purpose": record.purpose,
            "provider": record.provider,
            "model": record.model,
            "tier": record.tier,
            "input_tokens": record.input_tokens,
            "output_tokens": record.output_tokens,
            "cost": record.cost_micro_usd,
            "latency_ms": record.latency_ms,
            "attempts": record.attempts,
            "outcome": record.outcome,
            "request_id": record.request_id,
            "entry_key": record.entry_key,
        }
        for attempt in range(1, _WRITE_TRIES + 1):
            try:
                async with self._database.system_session(SystemOperation.AI_USAGE_RECORD) as connection:
                    await connection.execute(_INSERT, params)
                return
            # broad on purpose: retry only a transient write error; anything else is re-raised below
            except Exception as exc:
                if attempt < _WRITE_TRIES and _transient(exc):
                    await asyncio.sleep(0.05 * 2**attempt)
                    continue
                logger.error(
                    "model_usage write failed (request %s, %s)", record.request_id, type(exc).__name__
                )
                raise LedgerWriteError("write_failed") from None


class RunBudget:
    """Per-run spend cap in micro-USD. Checked before every call; charged after. 0 disables the cap."""

    def __init__(self, cap_micro_usd: int) -> None:
        self._cap = cap_micro_usd
        self._spent: Counter[str] = Counter()

    def exceeded(self, run_id: str | None) -> bool:
        return bool(self._cap) and run_id is not None and self._spent[run_id] >= self._cap

    def charge(self, run_id: str | None, micro_usd: int | None) -> None:
        if run_id is not None and micro_usd:
            self._spent[run_id] += micro_usd

    def spent(self, run_id: str) -> int:
        return self._spent[run_id]


class AIMetrics:
    """Process-local counters for observability (docs/observability.md). Counts and sums only."""

    def __init__(self) -> None:
        self.counters: Counter[str] = Counter()

    def incr(self, name: str, by: int = 1) -> None:
        self.counters[name] += by

    def snapshot(self) -> dict[str, int]:
        return dict(sorted(self.counters.items()))


class PostgresSpendReader:
    """Cumulative spend from the ledger on the SYSTEM path (SELECT of two aggregates, nothing else)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def total_micro_usd(self) -> int:
        async with self._database.system_session(SystemOperation.AI_USAGE_READ) as connection:
            total = (
                await connection.execute(
                    text("select coalesce(sum(cost_micro_usd), 0)::bigint from public.model_usage")
                )
            ).scalar_one()
        return int(total)


class PostgresDailySpendReader:
    """Today's recorded spend (UTC day) through one SECURITY DEFINER function that returns a single number."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def spent_today_micro_usd(self) -> int:
        start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        async with self._database.system_session(SystemOperation.ADMIN_METRICS) as connection:
            total = (
                await connection.execute(
                    text("select public.ai_spend_since(cast(:since as timestamptz))"), {"since": start}
                )
            ).scalar_one()
        return int(total)


@dataclass(frozen=True, slots=True)
class Reservation:
    """The outcome of one reservation attempt. `token` is None when the budget refused it. The two totals are
    what the reserver saw atomically (spent so far, reserved in flight INCLUDING this one when granted)."""

    token: str | None
    spent_micro_usd: int
    in_flight_micro_usd: int


class PostgresReservationStore:
    """Budget reservations in Postgres (migration 20261009000001): `ai_budget_reserve` takes a global advisory
    lock, so "spent + in flight + this call <= usable budget" and the insert are one indivisible step for
    EVERY backend process. The system role can only EXECUTE the two functions; it cannot read or edit the
    reservation table."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def reserve(self, micro_usd: int, usable_micro_usd: int, ttl_seconds: int) -> Reservation:
        async with self._database.system_session(SystemOperation.AI_BUDGET_RESERVE) as connection:
            row = (
                await connection.execute(
                    text(
                        "select token, spent_micro_usd, in_flight_micro_usd"
                        " from public.ai_budget_reserve(:m, :u, :t)"
                    ),
                    {"m": micro_usd, "u": usable_micro_usd, "t": ttl_seconds},
                )
            ).one()
        token = str(row.token) if row.token is not None else None
        return Reservation(token, int(row.spent_micro_usd), int(row.in_flight_micro_usd))

    async def release(self, token: str) -> None:
        async with self._database.system_session(SystemOperation.AI_BUDGET_RESERVE) as connection:
            await connection.execute(text("select public.ai_budget_release(:t)"), {"t": uuid.UUID(token)})

    async def hold(self, token: str) -> None:
        async with self._database.system_session(SystemOperation.AI_BUDGET_RESERVE) as connection:
            await connection.execute(text("select public.ai_budget_hold(:t)"), {"t": uuid.UUID(token)})

    async def totals(self) -> tuple[int, int]:
        spent = await PostgresSpendReader(self._database).total_micro_usd()
        # In-flight is not readable on the system path (no table privilege) and is not needed for status.
        return spent, 0
