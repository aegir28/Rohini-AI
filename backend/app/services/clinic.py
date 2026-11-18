"""A clinic's own workspace: who belongs to it, what patients sent it, and its numbers. Every call runs as
the signed-in person on the normal RLS path (migration 20261120000001): the database functions check
membership themselves and return nothing, never an error, to anyone who is not a member. See
docs/adr/0005-database-user-context.md."""

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.dependencies import CurrentUser
from app.db.database import Database
from app.services.case_share import not_ready


@dataclass(frozen=True, slots=True)
class ClinicRow:
    id: uuid.UUID
    code: str
    label: str
    kind: str
    subscription_tier: str | None
    subscription_status: str
    monthly_price_inr: int | None
    trial_ends_at: datetime | None
    accepting: bool

    @property
    def trial_days_left(self) -> int | None:
        if self.subscription_status != "trial" or self.trial_ends_at is None:
            return None
        ends = self.trial_ends_at if self.trial_ends_at.tzinfo else self.trial_ends_at.replace(tzinfo=UTC)
        seconds = (ends - datetime.now(UTC)).total_seconds()
        return max(0, int(-(-seconds // 86_400)))  # whole days, rounded up: "1 day left" until it is over


@dataclass(frozen=True, slots=True)
class LookupRow:
    label: str
    kind: str
    city: str | None


@dataclass(frozen=True, slots=True)
class StatsRow:
    received: int
    opened: int
    estimated_minutes_saved: int
    nearby_viewed: int
    nearby_called: int
    nearby_directions: int
    nearby_booked: int


@dataclass(frozen=True, slots=True)
class InboxRow:
    id: uuid.UUID
    received_at: datetime
    opened: bool
    last_opened_at: datetime | None
    patient_label: str | None


class ClinicService:
    def __init__(self, database: Database) -> None:
        self._db = database

    async def my(self, user: CurrentUser) -> list[ClinicRow]:
        async with self._db.user_session(user) as conn:
            rows = (await conn.execute(text("select * from public.clinic_my()"))).mappings().all()
        return [ClinicRow(**dict(r)) for r in rows]

    async def lookup(self, user: CurrentUser, code: str) -> LookupRow | None:
        async with self._db.user_session(user) as conn:
            row = (
                (await conn.execute(text("select * from public.clinic_lookup(:c)"), {"c": code}))
                .mappings()
                .first()
            )
        return None if row is None else LookupRow(**dict(row))

    async def send_case(
        self, user: CurrentUser, code: str, case_id: uuid.UUID, run_id: uuid.UUID, label: str | None = None
    ) -> bool:
        """False when the clinic is not taking cases (a stale QR code); never says why."""
        try:
            async with self._db.user_session(user) as conn:
                result = await conn.execute(
                    text("select public.clinic_send_case(:c, :k, :r, true, :l)"),
                    {"c": code, "k": case_id, "r": run_id, "l": label},
                )
                return bool(result.scalar_one())
        except DBAPIError as exc:
            if "run_not_shareable" in str(getattr(exc, "orig", exc)):
                raise not_ready() from None
            raise

    async def stats(self, user: CurrentUser, partner_id: uuid.UUID) -> StatsRow | None:
        async with self._db.user_session(user) as conn:
            row = (
                (await conn.execute(text("select * from public.clinic_stats(:p, 30)"), {"p": partner_id}))
                .mappings()
                .first()
            )
        return None if row is None else StatsRow(**{k: int(v) for k, v in dict(row).items()})

    async def inbox(self, user: CurrentUser, partner_id: uuid.UUID) -> list[InboxRow]:
        async with self._db.user_session(user) as conn:
            rows = (
                (await conn.execute(text("select * from public.clinic_inbox(:p)"), {"p": partner_id}))
                .mappings()
                .all()
            )
        return [InboxRow(**dict(r)) for r in rows]

    async def open_case(
        self, user: CurrentUser, partner_id: uuid.UUID, link_id: uuid.UUID
    ) -> dict[str, Any] | None:
        sql = text("select * from public.clinic_inbox_open(:p, :l)")
        async with self._db.user_session(user) as conn:
            row = (await conn.execute(sql, {"p": partner_id, "l": link_id})).mappings().first()
        if row is None:
            return None
        payload = row["case_report"]
        return payload if isinstance(payload, dict) else json.loads(payload)
