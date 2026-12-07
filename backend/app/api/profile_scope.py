"""Server-enforced active-profile scoping (Rohini AI 2.0, docs/v2/api-contract.md section 3a).

The client sends `X-Profile-Id: <person id>` on every patient call. The server never trusts it blindly:

* `active_profile` resolves the header to a LIVE profile (person) of the authenticated account. A missing or
  malformed header is `400 PROFILE_REQUIRED`; a profile that is not the caller's (another account's, removed,
  or never existed) is one and the same `403 PROFILE_NOT_ALLOWED`, so no id of another account is confirmed.
* `scoped_case` (a route dependency for every patient-facing `/cases/{case_id}/...` route) makes a case that
  belongs to a different profile of the same account the SAME `404 CASE_NOT_FOUND` as a missing case.
* `scoped_run` does the same for run-scoped patient routes (`/analysis/{run_id}/...`, `/runs/{run_id}/...`).

Account-level routes (consent, tutorial, credits, profile management, data export, data rights, billing) and
operator routes do not use these dependencies.

Bridge: while `ADVISORAI_PATIENT_INTERNAL_VIEWS=true` (the staged cut-over switch), an ABSENT header means "no
scoping" (the pre-2.0 behaviour) so old clients keep working. A header that IS sent is always validated."""

import uuid
from typing import Annotated, cast

from fastapi import Depends, Header, Request
from sqlalchemy import text

from app.api.dependencies import DatabaseDep
from app.auth.dependencies import CurrentUser, CurrentUserDep
from app.core.config import Settings
from app.core.errors import AppError
from app.db.database import Database
from app.schemas.errors import ErrorCode
from app.services.cases import case_not_found

PROFILE_HEADER = "X-Profile-Id"


def _required() -> AppError:
    return AppError(
        ErrorCode.PROFILE_REQUIRED,
        "Choose which profile you are using and try again.",
        status_code=400,
    )


def _not_allowed() -> AppError:
    # One answer for "not yours", "removed" and "never existed".
    return AppError(ErrorCode.PROFILE_NOT_ALLOWED, "That profile cannot be used.", status_code=403)


async def resolve_active_profile(
    request: Request, user: CurrentUser, database: Database, raw: str | None
) -> uuid.UUID | None:
    """The validated active profile id, or None only in the bridge (header absent + internal views on)."""
    settings = cast(Settings, request.app.state.settings)
    if raw is None or not raw.strip():
        if settings.patient_internal_views:
            return None
        raise _required()
    try:
        profile = uuid.UUID(raw.strip())
    except ValueError:
        raise _required() from None
    async with database.user_session(user) as conn:
        row = (
            await conn.execute(
                text(
                    "select 1 from public.people where id = :p and owner_user_id = :o and deleted_at is null"
                ),
                {"p": profile, "o": user.user_id},
            )
        ).first()
    if row is None:
        raise _not_allowed()
    return profile


async def active_profile(
    request: Request,
    user: CurrentUserDep,
    database: DatabaseDep,
    x_profile_id: Annotated[
        str | None,
        Header(
            alias=PROFILE_HEADER,
            description="The profile (person) the account is acting as. Required on patient routes.",
        ),
    ] = None,
) -> uuid.UUID | None:
    return await resolve_active_profile(request, user, database, x_profile_id)


ActiveProfileDep = Annotated[uuid.UUID | None, Depends(active_profile)]


async def scoped_case(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, profile: ActiveProfileDep
) -> None:
    """Route dependency: the case (path `case_id`) must belong to the active profile. A case of another
    profile of the same account is the same 404 as a case that does not exist (and a missing case is that
    404 too, so the two cannot be told apart)."""
    if profile is None:
        return
    async with database.user_session(user) as conn:
        row = (
            await conn.execute(
                text("select person_id from public.cases where id = :c and owner_user_id = :o"),
                {"c": case_id, "o": user.user_id},
            )
        ).first()
    if row is None or row[0] != profile:
        raise case_not_found()


async def scoped_run(
    run_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, profile: ActiveProfileDep
) -> None:
    """Route dependency for run-scoped patient routes: the run's case must belong to the active profile."""
    if profile is None:
        return
    async with database.user_session(user) as conn:
        row = (
            await conn.execute(
                text(
                    "select c.person_id from public.workflow_runs r join public.cases c"
                    " on c.id = r.case_id and c.owner_user_id = r.owner_user_id"
                    " where r.id = :r and r.owner_user_id = :o"
                ),
                {"r": run_id, "o": user.user_id},
            )
        ).first()
    if row is None or row[0] != profile:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "Run could not be found.", status_code=404)


async def require_case_in_profile(
    database: Database, user: CurrentUser, case_id: uuid.UUID, profile: uuid.UUID | None
) -> None:
    """The same check for handlers that take the case id in a body (appointments, clinic send)."""
    if profile is None:
        return
    async with database.user_session(user) as conn:
        row = (
            await conn.execute(
                text("select person_id from public.cases where id = :c and owner_user_id = :o"),
                {"c": case_id, "o": user.user_id},
            )
        ).first()
    if row is None or row[0] != profile:
        raise case_not_found()


# Spread into a router or route: `dependencies=PROFILE_SCOPED_CASE`.
PROFILE_SCOPED_CASE = [Depends(scoped_case)]
PROFILE_SCOPED_RUN = [Depends(scoped_run)]
