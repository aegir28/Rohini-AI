"""GET /admin/metrics: operational counters for the named administrators only.

Who is an administrator is configuration (`ADVISORAI_ADMIN_USER_IDS`, user ids, not secrets); with none
configured nobody can read it. Anyone else gets the same 404 as for a route that does not exist. The numbers
are aggregate counters: never a person's data, never any medical text."""

import uuid
from typing import Annotated, Any, cast

from fastapi import APIRouter, Query, Request

from app.auth.dependencies import CurrentUserDep
from app.core.config import Settings
from app.core.errors import AppError
from app.metrics.admin import AdminMetrics, read_run_diagnostics
from app.schemas.errors import ErrorCode

router = APIRouter(prefix="/admin", tags=["admin"])


def _hidden() -> AppError:
    return AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


@router.get(
    "/metrics",
    response_model=AdminMetrics,
    response_model_exclude_none=True,
    operation_id="getAdminMetrics",
    summary="Operational metrics (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_metrics(
    request: Request,
    user: CurrentUserDep,
    days: Annotated[int, Query(ge=1, le=366)] = 30,
) -> AdminMetrics:
    settings = cast(Settings, request.app.state.settings)
    if user.user_id not in settings.admin_user_ids:
        raise _hidden()
    reader = request.app.state.metrics_reader
    if reader is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return cast(AdminMetrics, await reader.read(days))


@router.get(
    "/runs/{run_id}/diagnostics",
    response_model=dict[str, Any],
    operation_id="getAdminRunDiagnostics",
    summary="Steps, specialist outcomes, retries and cost of one run (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_run_diagnostics(run_id: uuid.UUID, request: Request, user: CurrentUserDep) -> dict[str, Any]:
    settings = cast(Settings, request.app.state.settings)
    if user.user_id not in settings.admin_user_ids:
        raise _hidden()
    database = request.app.state.database
    if database is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return await read_run_diagnostics(database, run_id)
