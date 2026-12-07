"""Operator-only routes: the views that show how an analysis was made (specialist perspectives, cross
review, the combined review, evidence checks, traces, the long 12-section report, run steps).

These are NOT part of the patient surface (docs/v2/api-contract.md, section 8). A signed-in account
without an admin role gets the same 404 as for a route that does not exist.
`ADVISORAI_PATIENT_INTERNAL_VIEWS=true` re-opens them to everyone (a staged roll-out switch for the old
clients; off by default).

Every such operation also carries `x-audience: operator` in the OpenAPI document, which is how the
confidentiality contract test tells the two surfaces apart."""

from typing import Any, cast

from fastapi import Depends, Request

from app.auth.dependencies import CurrentUserDep
from app.auth.roles import allowed
from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.errors import ErrorCode


async def require_operator(request: Request, user: CurrentUserDep) -> None:
    settings = cast(Settings, request.app.state.settings)
    if settings.patient_internal_views:
        return
    if not allowed(settings.admin_user_ids, settings.admin_roles, user.user_id, "viewer"):
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


# Spread into a route decorator: `@router.get(..., **OPERATOR_ONLY)`.
OPERATOR_ONLY: dict[str, Any] = {
    "dependencies": [Depends(require_operator)],
    "openapi_extra": {"x-audience": "operator"},
}
