"""A person's data rights, in the app: export everything held about them, withdraw every consent, and write
to us (a privacy concern, a wrong report, a correction request) with a status they can see.

(`auth.uid()`), so another person's data cannot appear (migration 20261128000001). Audit rows say that it
happened, never what the data said: counts and codes only.
never what the data said: counts and codes only.
"""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.audit.writer import AuditAction, AuditRecorder
from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.schemas.errors import ErrorCode

TICKET_KINDS = ("privacy_concern", "report_error", "correction", "other")
TICKET_STATUSES = ("open", "in_review", "resolved", "closed")

# What stays after an account is deleted, and why. Shown on the deletion receipt. [LAWYER REVIEW] on each.
RETAINED: tuple[tuple[str, str], ...] = (
    (
        "paid_orders",
        "A money record of paid credit purchases (amount, date, payment id) without your name or account id, "
        "kept for accounting and refunds.",
    ),
    (
        "audit_log",
        "Earlier activity entries (what happened and when, with codes only: no names and no health details), "
        "kept so the activity record stays complete.",
    ),
    ("backups", "Database backups, which age out on the hosting provider's schedule."),
)

REMOVED_KEYS = (
    "people",
    "cases",
    "documents",
    "reports",
    "chat_messages",
    "share_links",
    "appointments",
    "notice_devices",
    "tickets",
    "credit_orders",
)


def _as_dict(value: Any) -> dict[str, Any]:
    """jsonb arrives as a dict or as a string depending on the driver."""
    if isinstance(value, str):
        value = json.loads(value)
    return dict(value) if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, str):
        value = json.loads(value)
    return [dict(x) for x in value] if isinstance(value, list) else []


def build_receipt(counts: dict[str, Any] | None, files: int) -> dict[str, Any]:
    """The deletion receipt: what was removed (counts, never content) and what is kept and why."""
    removed = {k: int(counts.get(k, 0)) for k in REMOVED_KEYS} if counts is not None else None
    return {
        "deleted_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "removed": removed,
        "files_removed": files,
        "also_removed": ["profile", "sign-in account", "credit balance history", "notices on this phone"],
        "retained": [{"item": item, "reason": reason} for item, reason in RETAINED],
    }


class DataRightsService:
    def __init__(self, database: Database, audit: AuditRecorder) -> None:
        self._db = database
        self._audit = audit

    # ── export ───────────────────────────────────────────────────────────────────────────────────
    async def export(self, user: CurrentUser, *, client_ip: str | None) -> bytes:
        async with self._db.user_session(user) as conn:
            raw: Any = (await conn.execute(text("select public.export_my_data()"))).scalar_one()
        document = _as_dict(raw)
        await self._audit.record_completed(
            AuditAction.DATA_EXPORT,
            actor=user.user_id,
            target_type="account",
            client_ip=client_ip,
            metadata={"scope": "account", "count": len(document)},
        )
        return json.dumps(document, ensure_ascii=False, indent=2, default=str).encode("utf-8")

    # ── withdraw every consent ───────────────────────────────────────────────────────────────────
    async def withdraw_all(self, user: CurrentUser, *, client_ip: str | None) -> dict[str, Any]:
        async with self._db.user_session(user) as conn:
            raw: Any = (await conn.execute(text("select public.consent_withdraw_all()"))).scalar_one()
        result = _as_dict(raw)
        await self._audit.record_completed(
            AuditAction.CONSENT_WITHDRAW,
            actor=user.user_id,
            target_type="account",
            client_ip=client_ip,
            metadata={"scope": "all", "count": int(result.get("share_links_revoked", 0))},
        )
        return result

    # ── tickets ──────────────────────────────────────────────────────────────────────────────────
    async def create_ticket(
        self,
        user: CurrentUser,
        *,
        kind: str,
        case_id: uuid.UUID | None,
        message: str,
        client_ip: str | None,
    ) -> uuid.UUID:
        try:
            async with self._db.user_session(user) as conn:
                new_id: Any = (
                    await conn.execute(
                        text("select public.support_ticket_create(:k, :c, :m)"),
                        {"k": kind, "c": case_id, "m": message},
                    )
                ).scalar_one()
        except DBAPIError as exc:
            detail = str(getattr(exc, "orig", exc))
            if "too many tickets" in detail:
                raise AppError(
                    ErrorCode.HTTP_ERROR,
                    "You have sent several requests already. Please wait for our answer before sending more.",
                    status_code=429,
                ) from None
            if "case not found" in detail:
                raise AppError(
                    ErrorCode.CASE_NOT_FOUND, "This case could not be found.", status_code=404
                ) from None
            raise
        ticket_id = uuid.UUID(str(new_id))
        await self._audit.record_completed(
            AuditAction.SUPPORT_TICKET_CREATE,
            actor=user.user_id,
            target_type="support_ticket",
            target_id=str(ticket_id),
            client_ip=client_ip,
            metadata={"scope": kind},
        )
        return ticket_id

    async def my_tickets(self, user: CurrentUser) -> list[dict[str, Any]]:
        async with self._db.user_session(user) as conn:
            rows = (
                (await conn.execute(text("select * from public.support_ticket_list_mine()"))).mappings().all()
            )
        # absent, never null, on the wire (WireModel)
        return [{k: v for k, v in dict(r).items() if v is not None} for r in rows]

    # ── the administrator's side ─────────────────────────────────────────────────────────────────
    async def admin_list(self, limit: int = 100) -> list[dict[str, Any]]:
        async with self._db.system_session(SystemOperation.ADMIN_METRICS) as conn:
            raw: Any = (
                await conn.execute(text("select public.admin_support_ticket_list(:n)"), {"n": limit})
            ).scalar_one()
        return _as_list(raw)

    async def admin_set(
        self,
        admin: uuid.UUID,
        ticket_id: uuid.UUID,
        status: str,
        resolution: str | None,
        *,
        client_ip: str | None,
    ) -> bool:
        async with self._db.system_session(SystemOperation.ADMIN_METRICS) as conn:
            found: Any = (
                await conn.execute(
                    text("select public.admin_support_ticket_set(:i, :s, :r)"),
                    {"i": ticket_id, "s": status, "r": resolution},
                )
            ).scalar_one()
        if found:
            await self._audit.record_completed(
                AuditAction.SUPPORT_TICKET_UPDATE,
                actor=admin,
                target_type="support_ticket",
                target_id=str(ticket_id),
                client_ip=client_ip,
                metadata={"status": status},
            )
        return bool(found)
