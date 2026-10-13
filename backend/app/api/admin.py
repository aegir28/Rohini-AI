"""GET /admin/metrics: operational counters for the named administrators only.

Who is an administrator is configuration (`ADVISORAI_ADMIN_USER_IDS`, user ids, not secrets); with none
configured nobody can read it. Anyone else gets the same 404 as for a route that does not exist. The numbers
are aggregate counters: never a person's data, never any medical text."""

import uuid
from typing import Annotated, Any, cast

from fastapi import APIRouter, Query, Request
from pydantic import Field

from app.auth.dependencies import CurrentUserDep
from app.core.config import Settings
from app.core.errors import AppError
from app.metrics.admin import (
    AdminMetrics,
    add_error_report,
    list_error_reports,
    list_report_downloads,
    read_error_stats,
    read_run_artifacts,
    read_run_diagnostics,
)
from app.schemas.common import WireModel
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


def _admin(request: Request, user: Any) -> Any:
    settings = cast(Settings, request.app.state.settings)
    if user.user_id not in settings.admin_user_ids:
        raise _hidden()
    database = request.app.state.database
    if database is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return database


# The kinds of mistake an administrator can report: the codes the quality checker uses, plus "other".
MISTAKE_CODES = (
    "false_impossible_value",
    "false_name_conflict",
    "unsupported_specialist_or_test",
    "false_missing_claim",
    "second_test_without_first",
    "duplicate",
    "empty_bullet",
    "unnamed_count",
    "asks_doctor_to_review_a_document",
    "internal_id_or_file_detail",
    "too_long",
    "long_list_in_one_question",
    "generic",
    "not_specific_to_this_case",
    "wrong_who_to_see",
    "wrong_classification",
    "prescription_not_read",
    "wrong_date_or_timeline",
    "report_too_long",
    "banned_label",
    "unsupported_frequency_word",
    "symptom_first_person",
    "inconsistent_duration",
    "wrong_attention_count",
    "medicine_count_mismatch",
    "title_not_matching",
    "other",
)


class ErrorReportIn(WireModel):
    case_id: uuid.UUID | None = None
    run_id: uuid.UUID | None = None
    section: str | None = Field(default=None, pattern=r"^[a-z_]{1,40}$")
    mistake: str = Field(pattern=r"^[a-z][a-z0-9_]{0,59}$")
    note: str | None = Field(default=None, max_length=2000)


@router.post(
    "/error-reports",
    status_code=201,
    response_model=dict[str, str],
    operation_id="reportAdminError",
    summary="Report a bad output so it becomes a regression case (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def report_error(body: ErrorReportIn, request: Request, user: CurrentUserDep) -> dict[str, str]:
    database = _admin(request, user)
    new_id = await add_error_report(
        database,
        user.user_id,
        case_id=body.case_id,
        run_id=body.run_id,
        section=body.section,
        mistake=body.mistake if body.mistake in MISTAKE_CODES else "other",
        note=body.note,
    )
    return {"id": str(new_id)}


@router.get(
    "/error-reports",
    response_model=list[dict[str, Any]],
    operation_id="listAdminErrorReports",
    summary="The reported errors, newest first (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_error_reports(
    request: Request, user: CurrentUserDep, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[dict[str, Any]]:
    return await list_error_reports(_admin(request, user), limit)


@router.get(
    "/error-stats",
    response_model=dict[str, Any],
    operation_id="getAdminErrorStats",
    summary="How often each kind of mistake was corrected or reported, per day (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_error_stats(
    request: Request, user: CurrentUserDep, days: Annotated[int, Query(ge=1, le=366)] = 30
) -> dict[str, Any]:
    out = await read_error_stats(_admin(request, user), days)
    out["mistake_codes"] = list(MISTAKE_CODES)
    return out


class AdminReanalysisIn(WireModel):
    case_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)
    mode: str = Field(default="quick", pattern=r"^(quick|full)$")


@router.post(
    "/reanalysis",
    response_model=dict[str, str],
    operation_id="adminReanalyze",
    summary="Start a re-analysis of one or many cases after a fix (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_reanalyze(body: AdminReanalysisIn, request: Request, user: CurrentUserDep) -> dict[str, str]:
    _admin(request, user)
    starter = request.app.state.analysis_starter
    if starter is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "Analysis is not available right now.", status_code=503)
    batch = uuid.uuid4().hex[:12]
    return {
        str(cid): await starter.admin_reanalyze(cid, body.mode, f"admin-{batch}-{cid.hex[:12]}")
        for cid in body.case_ids
    }


@router.get(
    "/me",
    response_model=dict[str, bool],
    operation_id="getAdminMe",
    summary="Whether the caller is an administrator (404 for everyone else)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_me(request: Request, user: CurrentUserDep) -> dict[str, bool]:
    settings = cast(Settings, request.app.state.settings)
    if user.user_id not in settings.admin_user_ids:
        raise _hidden()
    return {"admin": True}


@router.get(
    "/runs/{run_id}/full-analysis",
    response_model=dict[str, Any],
    operation_id="getAdminFullAnalysis",
    summary="Everything stored for one run, for the internal review PDF (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_full_analysis(run_id: uuid.UUID, request: Request, user: CurrentUserDep) -> dict[str, Any]:
    database = _admin(request, user)
    return {"run_id": str(run_id), "artifacts": await read_run_artifacts(database, run_id)}


@router.get(
    "/report-downloads",
    response_model=list[dict[str, Any]],
    operation_id="listAdminReportDownloads",
    summary="Who downloaded which report and when (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_report_downloads(
    request: Request, user: CurrentUserDep, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[dict[str, Any]]:
    return await list_report_downloads(_admin(request, user), limit)
