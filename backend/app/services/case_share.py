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

from app.audit.writer import AuditAction, AuditRecorder
from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.schemas.errors import ErrorCode
from app.services.case_facts import derive_facts

_RATINGS = {"accurate", "needs_correction", "not_useful"}
_FACT_STATES = {"confirmed", "corrected", "not_sure"}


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
    def __init__(
        self, database: Database, audit: AuditRecorder | None = None, *, facts_enabled: bool = False
    ) -> None:
        self._db = database
        self._audit = audit
        self._facts_enabled = facts_enabled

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

    # ── Confirmed Case File v0 (flag ADVISORAI_CONFIRMED_CASE_FILE_ENABLED, off by default) ──────
    def _require_facts(self) -> None:
        if not self._facts_enabled:
            raise AppError(ErrorCode.NOT_FOUND, "This is not available.", status_code=404)

    async def _peek(self, token: str) -> tuple[uuid.UUID, list[dict[str, str]]]:
        """The link id and the facts of the frozen report, without counting a view."""
        async with self._db.system_session(SystemOperation.CASE_SHARE) as conn:
            row = (
                (await conn.execute(text("select * from public.case_share_peek(:t)"), {"t": token}))
                .mappings()
                .first()
            )
        if row is None:
            raise _not_found()
        payload = row["case_report"]
        report = payload if isinstance(payload, dict) else json.loads(payload)
        return row["link_id"], derive_facts(report)

    async def _audit_fact(self, action: AuditAction, link_id: uuid.UUID, **metadata: str | int) -> None:
        if self._audit is not None:
            await self._audit.record_completed(
                action, actor=None, target_type="case_share_link", target_id=str(link_id), metadata=metadata
            )

    async def facts(self, token: str) -> tuple[list[dict[str, Any]], bool]:
        """The facts to show a doctor with answers so far, and whether "looks right overall" was said."""
        self._require_facts()
        _, facts = await self._peek(token)
        async with self._db.system_session(SystemOperation.CASE_SHARE) as conn:
            rows = (
                (await conn.execute(text("select * from public.case_share_fact_list(:t)"), {"t": token}))
                .mappings()
                .all()
            )
        answers = {r["fact_key"]: r for r in rows}
        overall = any(r["overall_at"] is not None for r in rows)
        out: list[dict[str, Any]] = []
        for fact in facts:
            item: dict[str, Any] = dict(fact)
            if (a := answers.get(fact["key"])) is not None:
                item["state"] = a["state"]
                if a["correction"]:
                    item["correction"] = a["correction"]
            out.append(item)
        return out, overall

    async def answer_fact(self, token: str, key: str, state: str, correction: str | None) -> None:
        self._require_facts()
        if state not in _FACT_STATES:
            raise AppError(ErrorCode.BAD_REQUEST, "Unrecognised answer.", status_code=400)
        correction = (correction or "").strip() or None
        if (state == "corrected") != (correction is not None):
            raise AppError(
                ErrorCode.BAD_REQUEST,
                "A correction is needed when a fact is marked corrected, and only then.",
                status_code=400,
            )
        link_id, facts = await self._peek(token)
        fact = next((f for f in facts if f["key"] == key), None)
        if fact is None:
            # The key must be one the report produced; the label comes from the report, not the client.
            raise _not_found()
        async with self._db.system_session(SystemOperation.CASE_SHARE) as conn:
            accepted = bool(
                (
                    await conn.execute(
                        text("select public.case_share_fact_set(:t, :k, :f, :l, :s, :c)"),
                        {
                            "t": token,
                            "k": key,
                            "f": fact["kind"],
                            "l": fact["label"],
                            "s": state,
                            "c": correction,
                        },
                    )
                ).scalar_one()
            )
        if not accepted:
            raise _not_found()
        await self._audit_fact(AuditAction.SHARE_FACT_CHECK, link_id, status=state)

    async def confirm_overall(self, token: str) -> int:
        """ "Looks right overall": every fact not yet answered is confirmed. Returns how many were added."""
        self._require_facts()
        link_id, facts = await self._peek(token)
        async with self._db.system_session(SystemOperation.CASE_SHARE) as conn:
            added = int(
                (
                    await conn.execute(
                        text("select public.case_share_fact_overall(:t, cast(:f as jsonb))"),
                        {"t": token, "f": json.dumps(facts)},
                    )
                ).scalar_one()
            )
        if added < 0:
            raise _not_found()
        await self._audit_fact(AuditAction.SHARE_FACT_OVERALL, link_id, count=added)
        return added

    async def owner_review(self, user: CurrentUser, case_id: uuid.UUID) -> dict[str, Any] | None:
        """The patient's own view of the doctor's review of this case, or None when there is none."""
        self._require_facts()
        async with self._db.user_session(user) as conn:
            rows = (
                (
                    await conn.execute(
                        text("select * from public.case_fact_review_for_case(:c)"), {"c": case_id}
                    )
                )
                .mappings()
                .all()
            )
        if not rows:
            return None
        counts = {"confirmed": 0, "corrected": 0, "not_sure": 0}
        corrected: list[dict[str, Any]] = []
        for r in rows:
            counts[r["state"]] += 1
            if r["state"] == "corrected" and r["correction"]:
                corrected.append(
                    {
                        "key": r["fact_key"],
                        "kind": r["fact_kind"],
                        "label": r["label"],
                        "correction": r["correction"],
                    }
                )
        reviewed_at = max(r["updated_at"] for r in rows)
        return {"reviewed_at": reviewed_at, **counts, "corrected_facts": corrected}

    async def corrections_for_admin(self, limit: int) -> list[dict[str, Any]]:
        """The internal list of reading mistakes (shown vs typed by a doctor). No identities."""
        self._require_facts()
        async with self._db.system_session(SystemOperation.CASE_SHARE) as conn:
            raw: Any = (
                await conn.execute(text("select public.admin_list_fact_corrections(:n)"), {"n": limit})
            ).scalar_one()
        return [dict(x) for x in (raw if isinstance(raw, list) else json.loads(raw))]

    # `list` is defined LAST: Python evaluates a method's return annotation (`list[LinkRow]`, using the
    # builtin) at `def` time, in the class body's own namespace; a method of this same name defined any
    # earlier would rebind `list` there for every method textually after it (see `feedback`'s
    # `list[FeedbackRow]`, above).
    async def list(self, user: CurrentUser) -> list[LinkRow]:
        async with self._db.user_session(user) as conn:
            rows = (await conn.execute(text("select * from public.case_share_list()"))).mappings().all()
        return [LinkRow(**dict(r)) for r in rows]
