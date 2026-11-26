"""Launch safety gate for the routes that start new work (new case, new upload).

Two switches, both read from settings on every call, so a restart with a new environment is enough:

* ADVISORAI_NEW_CASES_ENABLED (default on): off answers 423 (paused). Reading stays open.
* ADVISORAI_INVITE_ONLY (default off): on lets only the allowlisted user ids or emails through (403).

The friendly texts carry no personal data. Nothing here logs an id or an email.
"""

from typing import Annotated, cast

from fastapi import Depends, Request

from app.auth.dependencies import CurrentUser, CurrentUserDep
from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.errors import ErrorCode

PAUSED_MESSAGE = "New cases and uploads are temporarily paused. Your saved records are still available."
NOT_INVITED_MESSAGE = "This test version is invite-only for now. Please check back later."


def check_new_work_allowed(settings: Settings, user: CurrentUser) -> None:
    if not settings.new_cases_enabled:
        raise AppError(
            ErrorCode.NEW_CASES_PAUSED, PAUSED_MESSAGE, status_code=423, headers={"Retry-After": "3600"}
        )
    if settings.invite_only:
        email = (user.email or "").strip().lower()
        if user.user_id not in settings.invite_user_ids and not (email and email in settings.invite_emails):
            raise AppError(ErrorCode.NOT_INVITED, NOT_INVITED_MESSAGE, status_code=403)


def chat_paused(request: Request) -> AppError | None:
    """The kill-switch error for a chat message, or None when sending is open. Only the kill switch
    applies here: the invite-only list never blocks a person's own existing case."""
    settings = cast(Settings, request.app.state.settings)
    if settings.new_cases_enabled:
        return None
    return AppError(
        ErrorCode.NEW_CASES_PAUSED, PAUSED_MESSAGE, status_code=423, headers={"Retry-After": "3600"}
    )


async def require_new_work_allowed(request: Request, user: CurrentUserDep) -> None:
    check_new_work_allowed(cast(Settings, request.app.state.settings), user)


NewWorkGateDep = Annotated[None, Depends(require_new_work_allowed)]
