"""Doctor share links: create/list/revoke run on the owner's own RLS session; resolving a token and
recording a doctor's rating run on the system path (migration 20261112000001), since the person opening the
link has never signed in. See docs/adr/0005-database-user-context.md and SystemOperation.CASE_SHARE.
"""

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.schemas.errors import ErrorCode

_RATINGS = {"accurate", "needs_correction", "not_useful"}


def not_ready() -> AppError:
    return AppError(
        ErrorCode.SHARE_LINK_NOT_READY,
        "This case is not ready to share yet. Wait for the review to finish.",
        status_code=409,
    )


def _not_found() -> AppError:
    # The same answer whether a token never existed, expired, was revoked, or ran out of views: no oracle.
    return AppError(ErrorCode.NOT_FOUND, "This link is no longer available.", status_code=404)


@dataclass(frozen=True, slots=True)
class LinkRow:
    id: uuid.UUID
    case_id: uuid.UUID
    run_id: uuid.UUID
    note: str | None
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    max_views: int | None
    view_count: int
    last_viewed_at: datetime | None

    @property
    def status(self) -> str:
        if self.revoked_at is not None:
            return "revoked"
        if self.max_views is not None and self.view_count >= self.max_views:
            return "exhausted"
        from datetime import UTC

        now = datetime.now(UTC)
        expires = self.expires_at if self.expires_at.tzinfo else self.expires_at.replace(tzinfo=UTC)
        if expires <= now:
            return "expired"
        return "active"


@dataclass(frozen=True, slots=True)
class FeedbackRow:
    link_id: uuid.UUID
    case_id: uuid.UUID
    rating: str
    note: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Resolved:
    owner_user_id: uuid.UUID
    case_id: uuid.UUID
    run_id: uuid.UUID
    case_report: dict[str, Any]


class CaseShareService:
    def __init__(self, database: Database) -> None:
        self._db = database

    # ── the owner's own management, on the normal RLS path ────────────────────────────────────────
    async def create(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        run_id: uuid.UUID,
        hours: int,
        max_views: int | None,
        note: str | None,
    ) -> tuple[uuid.UUID, str, datetime]:
        try:
            async with self._db.user_session(user) as conn:
                row = (
                    await conn.execute(
                        text(
                            "select id, token, expires_at from public.case_share_create(:c, :r, :h, :m, :n)"
                        ),
                        {"c": case_id, "r": run_id, "h": hours, "m": max_views, "n": note},
                    )
                ).one()
        except DBAPIError as exc:
            if "run_not_shareable" in str(getattr(exc, "orig", exc)):
                raise not_ready() from None
            raise
        return row.id, row.token, row.expires_at

    async def revoke(self, user: CurrentUser, link_id: uuid.UUID) -> bool:
        async with self._db.user_session(user) as conn:
            result = await conn.execute(text("select public.case_share_revoke(:i)"), {"i": link_id})
            return bool(result.scalar_one())

    async def feedback(self, user: CurrentUser) -> list[FeedbackRow]:
        async with self._db.user_session(user) as conn:
            result = await conn.execute(text("select * from public.case_share_feedback_list()"))
            rows = result.mappings().all()
        return [FeedbackRow(**dict(r)) for r in rows]

    # ── the public, unauthenticated path: system role only ────────────────────────────────────────
    async def open(self, token: str) -> Resolved:
        async with self._db.system_session(SystemOperation.CASE_SHARE) as conn:
            row = (
                (await conn.execute(text("select * from public.case_share_resolve(:t)"), {"t": token}))
                .mappings()
                .first()
            )
        if row is None:
            raise _not_found()
        payload = row["case_report"]
        return Resolved(
            row["owner_user_id"],
            row["case_id"],
            row["run_id"],
            payload if isinstance(payload, dict) else json.loads(payload),
        )

    async def submit_feedback(self, token: str, rating: str, note: str | None) -> None:
        if rating not in _RATINGS:
            raise AppError(ErrorCode.BAD_REQUEST, "Unrecognised rating.", status_code=400)
        async with self._db.system_session(SystemOperation.CASE_SHARE) as conn:
            accepted = bool(
                (
                    await conn.execute(
                        text("select public.case_share_feedback_submit(:t, :r, :n)"),
                        {"t": token, "r": rating, "n": note},
                    )
                ).scalar_one()
            )
        if not accepted:
            raise _not_found()

    # `list` is defined LAST: Python evaluates a method's return annotation (`list[LinkRow]`, using the
    # builtin) at `def` time, in the class body's own namespace; a method of this same name defined any
    # earlier would rebind `list` there for every method textually after it (see `feedback`'s
    # `list[FeedbackRow]`, above).
    async def list(self, user: CurrentUser) -> list[LinkRow]:
        async with self._db.user_session(user) as conn:
            rows = (await conn.execute(text("select * from public.case_share_list()"))).mappings().all()
        return [LinkRow(**dict(r)) for r in rows]
