"""One versioned consent per account (Rohini AI 2.0) and the once-per-account tutorial flag.

Everything runs in the caller's user session, so row-level security is the access control. The server
decides which version is current (settings); a client only ever sends the version it was shown. A
consent is "current" when the newest, not-withdrawn record for the scope carries BOTH the current
consent version and the current policy version."""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.consent")

SCOPE = "account"


@dataclass(frozen=True, slots=True)
class ConsentState:
    current_version: str
    current_policy_version: str
    accepted: bool
    accepted_version: str | None
    accepted_policy_version: str | None
    accepted_at: datetime | None


async def consent_state(conn: AsyncConnection, owner: uuid.UUID, settings: Settings) -> ConsentState:
    row = (
        (
            await conn.execute(
                text(
                    "select version, policy_version, accepted_at from public.consent_records"
                    " where account_id = :o and scope = :s and withdrawn_at is null"
                    " order by accepted_at desc, id limit 1"
                ),
                {"o": owner, "s": SCOPE},
            )
        )
        .mappings()
        .first()
    )
    current = (settings.consent_version, settings.consent_policy_version)
    if row is None:
        return ConsentState(*current, False, None, None, None)
    accepted = (row["version"], row["policy_version"]) == current
    return ConsentState(*current, accepted, row["version"], row["policy_version"], row["accepted_at"])


def consent_required_error(settings: Settings) -> AppError:
    return AppError(
        ErrorCode.CONSENT_REQUIRED,
        "Please review and accept the current terms to continue.",
        status_code=403,
        details={
            "required_version": settings.consent_version,
            "required_policy_version": settings.consent_policy_version,
        },
    )


async def require_current_consent(conn: AsyncConnection, owner: uuid.UUID, settings: Settings) -> None:
    """Case creation needs the account's consent at the current version (not a consent for this one case)."""
    if not settings.consent_required:
        return
    if not (await consent_state(conn, owner, settings)).accepted:
        raise consent_required_error(settings)


async def accept_consent(
    conn: AsyncConnection, owner: uuid.UUID, settings: Settings, version: str, policy_version: str
) -> ConsentState:
    if (version, policy_version) != (settings.consent_version, settings.consent_policy_version):
        raise AppError(
            ErrorCode.CONSENT_VERSION_MISMATCH,
            "These terms have been updated. Please review the current version.",
            status_code=409,
            details={
                "current_version": settings.consent_version,
                "current_policy_version": settings.consent_policy_version,
            },
        )
    # Idempotent: one live record per (account, scope, version, policy version). A withdrawn record stays as
    # history;
    # accepting again makes a fresh, current one.
    live = (
        await conn.execute(
            text(
                "select 1 from public.consent_records where account_id = :o and scope = :s and version = :v"
                " and policy_version = :p and withdrawn_at is null"
            ),
            {"o": owner, "s": SCOPE, "v": version, "p": policy_version},
        )
    ).first()
    if live is None:
        await conn.execute(
            text(
                "insert into public.consent_records (account_id, version, policy_version, scope)"
                " values (:o, :v, :p, :s) on conflict (account_id, scope, version, policy_version)"
                " where withdrawn_at is null do nothing"
            ),
            {"o": owner, "s": SCOPE, "v": version, "p": policy_version},
        )
    logger.info("consent_accepted scope=%s", SCOPE)
    return await consent_state(conn, owner, settings)


# ── tutorial ───────────────────────────────────────────────────────────────────────────────────────
async def tutorial_completed_at(conn: AsyncConnection, owner: uuid.UUID) -> datetime | None:
    value = (
        await conn.execute(
            text("select tutorial_completed_at from public.profiles where user_id = :o"), {"o": owner}
        )
    ).first()
    if value is None:
        raise AppError(ErrorCode.PROFILE_NOT_FOUND, "Your profile could not be found.", status_code=404)
    return value[0]  # type: ignore[no-any-return]


async def set_tutorial(conn: AsyncConnection, owner: uuid.UUID, complete: bool) -> datetime | None:
    """`complete` keeps the first completion time when repeated; `reset` clears it (a replay)."""
    await tutorial_completed_at(conn, owner)  # 404 when there is no profile
    await conn.execute(
        text(
            "update public.profiles set tutorial_completed_at ="
            " case when :c then coalesce(tutorial_completed_at, now())"
            " else null end where user_id = :o"
        ),
        {"o": owner, "c": complete},
    )
    return await tutorial_completed_at(conn, owner)
