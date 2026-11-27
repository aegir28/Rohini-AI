"""Direct Postgres access with an explicit, request-scoped user context (ADR 0005).

Two completely separate paths, each with its OWN login role and connection pool:

* USER path, login `app_backend` (no privileges of its own, fail closed). `user_session(user)` opens one
  transaction, becomes `authenticated` and sets the claims that make `auth.uid()` return the VERIFIED
  user. RLS applies to everything run inside it. Every setting is `SET LOCAL`, so commit or rollback
  restores the unprivileged login role and nothing leaks to the next request on a pooled connection.
* SYSTEM path, login `app_system` (a narrow role: INSERT into `audit_logs`, and the workflow run/step tables).
  `system_session(operation)` connects as that role directly. There is NO `SET ROLE` between the two
  paths: `app_backend` is not a member of `app_system`, so nothing running on the user path can become
  it, whatever SQL it runs.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.auth.dependencies import CurrentUser

# Constants only: role names are never taken from input. User-derived values are bind parameters.
_SET_USER_CONTEXT = text(
    "select set_config('role', 'authenticated', true),"
    " set_config('request.jwt.claims', :claims, true),"
    " set_config('request.jwt.claim.sub', :sub, true),"
    " set_config('request.jwt.claim.role', 'authenticated', true)"
)

SYSTEM_ROLE = "app_system"


class SystemPathUnavailableError(Exception):
    """No system connection is configured, or it is not logged in as `app_system`."""


class SystemOperation(StrEnum):
    """The only system operations. A new one needs a grant on `app_system` and an update to ADR 0005."""

    AUDIT_APPEND = "audit.append"
    # Phase 2D: the job queue. `app_system` holds SELECT/INSERT/UPDATE(some columns) on workflow_runs and
    # workflow_steps (migration 20261005000001) and nothing else beyond the audit INSERT.
    WORKFLOW_ENQUEUE = "workflow.enqueue"
    WORKFLOW_RUN = "workflow.run"
    # AI usage ledger (migration 20261006000001): `app_system` gets INSERT on model_usage, nothing else new.
    AI_USAGE_RECORD = "ai.usage_record"
    # Read-only totals of the usage ledger (migration 20261007000001): the cumulative budget guard.
    AI_USAGE_READ = "ai.usage_read"
    # Atomic budget reservation across processes (migration 20261009000001): EXECUTE on two SECURITY DEFINER
    # functions, no table privilege.
    AI_BUDGET_RESERVE = "ai.budget_reserve"
    # n8n orchestration (migration 20261007000002): active-run case reads, artifact append, run extras.
    ORCHESTRATION = "orchestration.run"
    # Aggregate metrics and the daily spend (migration 20261012000001): EXECUTE on two SECURITY DEFINER
    # functions that return counters only, no table privilege.
    ADMIN_METRICS = "admin.metrics"
    # Curated reference evidence (migrations 20261013000001 and 20261124000001): SECURITY DEFINER functions to
    # search and load the library and to load it safely at start-up (count loaded, take a lock), no table
    # privilege.
    EVIDENCE_REFERENCE = "evidence.reference"
    # Usage credits (migration 20261030000001): EXECUTE on SECURITY DEFINER functions, no table privilege.
    CREDITS = "credits.ledger"
    # Account deletion (migration 20261102000001): EXECUTE on one SECURITY DEFINER function, no table access.
    ACCOUNT_ERASE = "account.erase"
    # Push notifications (migration 20261110000001): EXECUTE on two SECURITY DEFINER functions (read an
    # owner's phones, forget a dead one), no table privilege.
    PUSH = "push.notify"
    # Unfinished-upload clean-up (migration 20261111000001): EXECUTE on one SECURITY DEFINER function,
    # no table
    # privilege.
    UPLOAD_SWEEP = "upload.sweep"
    # Doctor share links (migration 20261112000001): the unauthenticated public route resolves a token
    # and records a doctor's rating. EXECUTE on two SECURITY DEFINER functions, no table privilege. The
    # owner's own create/list/revoke/read-feedback calls run on the normal user path (RLS), never here.
    CASE_SHARE = "case_share.public"
    # Partner/referral codes, nearby discovery, usage tracking, and flat-fee subscriptions (migrations
    # 20261117000001, 20261118000001, 20261119000001, 20261120000001 and 20261121000001): EXECUTE on fourteen
    # SECURITY DEFINER functions, no table privilege. Who may call the admin ones (create/set-active/
    # set-subscription/add-member/clear-reports/set-phone-verified/list/leads-summary) is gated in the API
    # layer, same as the existing credits admin endpoints.
    # A clinic's own workspace (clinic_* functions) is NOT on this path: it runs as the signed-in member.
    PARTNERS = "partners.codes"
    # Appointment notices and clinic applications (migration 20261122000001): EXECUTE on SECURITY DEFINER
    # functions that
    # look up who to notify (a clinic's members, an appointment's patient) and the administrator's
    # application list,
    # approve/reject and map-location calls. No table privilege. A patient's or clinic member's own calls
    # run as
    # themselves, never here.
    APPOINTMENTS = "appointments.notify"
    # Clinic subscription billing (migration 20261125000002): EXECUTE on SECURITY DEFINER functions (settings,
    # invoices, payment/refund apply, sweep, notice record), no table privilege. Who may call the admin
    # ones is
    # gated in the API layer; the webhook is gated by its signature.
    BILLING = "billing.clinic"

    # Reminder channel (migration 20261125000001): EXECUTE on SECURITY DEFINER functions that read a
    # patient's channel preference, claim a send exactly once under the clinic's daily cap, record the cost
    # ledger row, update delivery status and apply a STOP. No table privilege. Off unless flag is on.
    REMINDER_CHANNEL = "reminders.channel"
    # Visit Flow v2 (migrations 20261127000001 to 20261127000003): EXECUTE on SECURITY DEFINER functions that
    # list the notices
    # still to be pushed and mark them pushed, remove old notices, expire unanswered bookings, remove old
    # patient details and
    # count booking health per clinic. No table privilege. A patient's or clinic member's own calls run as
    # themselves.
    VISIT = "visit.flow"


def _unique_statement_name() -> str:
    """A prepared-statement name no other pooled server connection can already hold (see `connect_args`)."""
    return f"__asyncpg_{uuid4()}__"


def connect_args() -> dict[str, Any]:
    """asyncpg / SQLAlchemy settings that make the engine safe behind a transaction-mode pooler (Supabase's
    Supavisor on port 6543, or PgBouncer). There, consecutive statements of one client can run on different
    server connections, so nothing prepared may be cached or addressed by a reusable name:

    * `statement_cache_size=0`: asyncpg's own prepared-statement cache is off.
    * `prepared_statement_cache_size=0`: so is the cache of SQLAlchemy's asyncpg dialect (its default is 100).
    * `prepared_statement_name_func`: asyncpg otherwise numbers statements (`__asyncpg_stmt_1__`, ...),
      and two clients that land on one server connection then collide ("already exists"). Unique names
      cannot (the workaround SQLAlchemy documents for PgBouncer).

    Direct Postgres (local development, the test suite) is unaffected apart from losing statement caching."""
    return {
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
        "prepared_statement_name_func": _unique_statement_name,
        "server_settings": {"application_name": "advisorai-backend"},
    }


def create_engine(database_url: SecretStr) -> AsyncEngine:
    return create_async_engine(
        database_url.get_secret_value(),
        # 10 + 10: a stage reads its rows with four calls at once and stages run side by side, so 5 + 5 could
        # make a call wait for a connection. The pooler (transaction mode) shares the real server connections.
        pool_size=10,
        max_overflow=10,
        pool_pre_ping=True,
        connect_args=connect_args(),
    )


class Database:
    def __init__(self, engine: AsyncEngine, system_engine: AsyncEngine | None = None) -> None:
        self._engine = engine
        self._system_engine = system_engine
        self._system_role_ok = False

    @asynccontextmanager
    async def user_session(self, user: CurrentUser) -> AsyncIterator[AsyncConnection]:
        """One transaction acting as `user`. Anything run on the yielded connection is under RLS."""
        subject = str(user.user_id)
        claims = json.dumps({"sub": subject, "role": "authenticated"}, separators=(",", ":"))
        async with self._engine.connect() as connection, connection.begin():
            await connection.execute(_SET_USER_CONTEXT, {"claims": claims, "sub": subject})
            yield connection

    async def _check_system_role(self, connection: AsyncConnection) -> None:
        # Misconfiguration guard: the system URL must really log in as app_system, never as the
        # user-path role or a more powerful one.
        # The login is fixed by the configured URL, so one successful check holds for every later session
        # of this engine (a database round-trip saved per system call). A failed check is never cached.
        if not self._system_role_ok:
            current = (await connection.execute(text("select current_user"))).scalar()
            if current != SYSTEM_ROLE:
                raise SystemPathUnavailableError("the system connection is not logged in as app_system")
            self._system_role_ok = True

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> AsyncIterator[AsyncConnection]:
        """One transaction on the SYSTEM connection (login `app_system`), for an approved operation."""
        if not isinstance(operation, SystemOperation):
            raise TypeError("system_session requires a SystemOperation")
        if self._system_engine is None:
            raise SystemPathUnavailableError("the system database connection is not configured")
        async with self._system_engine.connect() as connection, connection.begin():
            await self._check_system_role(connection)
            yield connection

    @asynccontextmanager
    async def system_statement(self, operation: SystemOperation) -> AsyncIterator[AsyncConnection]:
        """ONE statement on the system connection, without a transaction around it (autocommit).

        A single statement is atomic by itself, so BEGIN and COMMIT add nothing but two round trips. From the
        Singapore backend to the Tokyo database every round trip costs about 90 ms, and these calls (reading a
        run, its steps, a stored result; marking a step) are made dozens of times in a run. Use it ONLY for a
        call that sends exactly one statement; anything that needs two statements to be atomic stays in
        `system_session`."""
        if not isinstance(operation, SystemOperation):
            raise TypeError("system_statement requires a SystemOperation")
        if self._system_engine is None:
            raise SystemPathUnavailableError("the system database connection is not configured")
        async with self._system_engine.connect() as connection:
            connection = await connection.execution_options(isolation_level="AUTOCOMMIT")
            await self._check_system_role(connection)
            yield connection

    async def ping(self) -> None:
        """Reachability only. Runs as the unprivileged login role: `select 1` needs no privileges."""
        async with self._engine.connect() as connection:
            await connection.execute(text("select 1"))

    async def dispose(self) -> None:
        await self._engine.dispose()
        if self._system_engine is not None:
            await self._system_engine.dispose()
