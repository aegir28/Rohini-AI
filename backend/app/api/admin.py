"""GET /admin/metrics: operational counters for the named administrators only.

Who is an administrator is configuration (`ADVISORAI_ADMIN_USER_IDS`, user ids, not secrets); with none
configured nobody can read it. Anyone else gets the same 404 as for a route that does not exist. The numbers
are aggregate counters: never a person's data, never any medical text."""

import uuid
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Path, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Field

from app.auth.dependencies import CurrentUserDep
from app.auth.roles import Role, allowed
from app.casemodel import registries
from app.core.config import Settings
from app.core.errors import AppError
from app.metrics.admin import (
    AdminMetrics,
    add_error_report,
    add_sample_rating,
    list_error_reports,
    list_registry_reviews,
    list_report_downloads,
    list_sample_ratings,
    mark_sample_rating,
    prometheus_text,
    read_accuracy_dashboard,
    read_error_stats,
    read_run_artifacts,
    read_run_cost_by_stage,
    read_run_costs,
    read_run_diagnostics,
    read_run_health,
    read_sample_queue,
    set_registry_review,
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
    _may(request, user, "viewer")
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
    _may(request, user, "viewer")
    database = request.app.state.database
    if database is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return await read_run_diagnostics(database, run_id)


def _may(request: Request, user: Any, need: Role) -> None:
    settings = cast(Settings, request.app.state.settings)
    if not allowed(settings.admin_user_ids, settings.admin_roles, user.user_id, need):
        raise _hidden()


def _admin(request: Request, user: Any, need: Role = "viewer") -> Any:
    _may(request, user, need)
    database = request.app.state.database
    if database is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return database


@router.get(
    "/costs/runs",
    response_model=list[dict[str, Any]],
    operation_id="listAdminRunCosts",
    summary="Cost, tokens and latency per run, newest first (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_run_costs(
    request: Request, user: CurrentUserDep, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[dict[str, Any]]:
    return await read_run_costs(_admin(request, user), limit)


@router.get(
    "/metrics/runs",
    operation_id="getAdminRunHealth",
    summary="Failed-run rate, p95 latency and cost per run (JSON, or Prometheus text with format=prometheus)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_run_health(
    request: Request,
    user: CurrentUserDep,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
    format: Annotated[Literal["json", "prometheus"], Query()] = "json",
) -> Response:
    health = await read_run_health(_admin(request, user), days)
    if format == "prometheus":
        return Response(prometheus_text(health), media_type="text/plain; version=0.0.4")
    return JSONResponse(health)


@router.get(
    "/runs/{run_id}/cost",
    response_model=list[dict[str, Any]],
    operation_id="getAdminRunCostByStage",
    summary="One run's cost, tokens and latency per stage (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_run_cost_by_stage(
    run_id: uuid.UUID, request: Request, user: CurrentUserDep
) -> list[dict[str, Any]]:
    return await read_run_cost_by_stage(_admin(request, user), run_id)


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
    database = _admin(request, user, "reviewer")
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
    _admin(request, user, "owner")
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
    _may(request, user, "viewer")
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


# ── accuracy dashboard and the clinicians' review area ──────────────────────────────────────────────────
@router.get(
    "/accuracy",
    response_model=dict[str, Any],
    operation_id="getAdminAccuracy",
    summary="Gold-set accuracy and coverage over time, and the doctors' ratings (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_accuracy(
    request: Request, user: CurrentUserDep, days: Annotated[int, Query(ge=1, le=366)] = 90
) -> dict[str, Any]:
    return await read_accuracy_dashboard(_admin(request, user), days)


@router.get(
    "/registries",
    response_model=dict[str, Any],
    operation_id="listAdminRegistries",
    summary="Every reviewable registry item with its status, draft or approved (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_registries(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    database = _admin(request, user)
    decided = {(r["registry"], r["item"]): r for r in await list_registry_reviews(database)}
    out: dict[str, Any] = {}
    for registry, items in registries.review_items().items():
        out[registry] = [
            {
                **it,
                "status": decided[(registry, it["key"])]["status"]
                if (registry, it["key"]) in decided
                else it["status"],
                "note": decided[(registry, it["key"])]["note"] if (registry, it["key"]) in decided else None,
            }
            for it in items
        ]
    return out


class RegistryReviewIn(WireModel):
    status: str = Field(pattern=r"^(draft|approved)$")
    note: str | None = Field(default=None, max_length=1000)


@router.put(
    "/registries/{registry}/{item}",
    status_code=204,
    operation_id="reviewAdminRegistryItem",
    summary="Approve a registry item, or put it back to draft (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def review_registry_item(
    registry: Annotated[
        str,
        Path(
            pattern=r"^(medicines|lab_ranges|red_flags|case_types|conditions|specialist_packs|must_not_miss)$"
        ),
    ],
    item: Annotated[str, Path(pattern=r"^[A-Za-z0-9_.+ -]{1,120}$")],
    body: RegistryReviewIn,
    request: Request,
    user: CurrentUserDep,
) -> None:
    await set_registry_review(
        _admin(request, user, "reviewer"), registry, item, body.status, user.user_id, body.note
    )


@router.get(
    "/sample-queue",
    response_model=list[dict[str, Any]],
    operation_id="getAdminSampleQueue",
    summary="Random synthetic reports waiting for a doctor's rating (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_sample_queue(
    request: Request, user: CurrentUserDep, limit: Annotated[int, Query(ge=1, le=20)] = 5
) -> list[dict[str, Any]]:
    return await read_sample_queue(_admin(request, user), limit)


class SampleRatingIn(WireModel):
    run_id: uuid.UUID
    case_id: uuid.UUID | None = None
    rating: str = Field(pattern=r"^(correct|minor_error|major_error)$")
    comment: str | None = Field(default=None, max_length=2000)


@router.post(
    "/sample-ratings",
    status_code=201,
    response_model=dict[str, str],
    operation_id="rateAdminSample",
    summary="A doctor rates a report: correct, minor error or major error (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def rate_sample(body: SampleRatingIn, request: Request, user: CurrentUserDep) -> dict[str, str]:
    new_id = await add_sample_rating(
        _admin(request, user, "reviewer"),
        user.user_id,
        run_id=body.run_id,
        case_id=body.case_id,
        rating=body.rating,
        comment=body.comment,
    )
    return {"id": str(new_id)}


@router.get(
    "/sample-ratings",
    response_model=list[dict[str, Any]],
    operation_id="listAdminSampleRatings",
    summary="The doctors' ratings, newest first (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_sample_ratings(
    request: Request, user: CurrentUserDep, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[dict[str, Any]]:
    return await list_sample_ratings(_admin(request, user), limit)


class SampleMarkIn(WireModel):
    status: str = Field(pattern=r"^(new|regression_drafted|closed)$")
    draft_case: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_.-]{1,80}$")


@router.post(
    "/sample-ratings/{rating_id}/mark",
    status_code=204,
    operation_id="markAdminSampleRating",
    summary="Mark a rating as turned into a regression case (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def mark_rating(
    rating_id: uuid.UUID, body: SampleMarkIn, request: Request, user: CurrentUserDep
) -> None:
    if not await mark_sample_rating(
        _admin(request, user, "reviewer"), rating_id, body.status, body.draft_case
    ):
        raise _hidden()


@router.get(
    "/fact-corrections",
    response_model=list[dict[str, Any]],
    operation_id="listAdminFactCorrections",
    summary="What doctors corrected on shared key facts: reading-mistakes list (administrators only)",
    responses={
        404: {
            "description": "Not found (also for anyone who is not an administrator, or the feature is off)."
        }
    },
)
async def get_fact_corrections(
    request: Request, user: CurrentUserDep, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[dict[str, Any]]:
    _may(request, user, "reviewer")
    service = request.app.state.case_share
    if service is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return cast(list[dict[str, Any]], await service.corrections_for_admin(limit))


# ── privacy concerns and wrong-report tickets (administrators only) ─────────────────────────────────
def _rights(request: Request) -> Any:
    service = request.app.state.data_rights
    if service is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return service


@router.get(
    "/support-tickets",
    response_model=list[dict[str, Any]],
    operation_id="listAdminSupportTickets",
    summary="Privacy concerns, wrong-report and correction requests, newest first (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def get_support_tickets(
    request: Request, user: CurrentUserDep, limit: Annotated[int, Query(ge=1, le=200)] = 100
) -> list[dict[str, Any]]:
    _may(request, user, "reviewer")
    return cast(list[dict[str, Any]], await _rights(request).admin_list(limit))


class SupportTicketUpdate(WireModel):
    status: Literal["open", "in_review", "resolved", "closed"]
    resolution: str | None = Field(default=None, max_length=500)


@router.patch(
    "/support-tickets/{ticket_id}",
    status_code=204,
    operation_id="updateAdminSupportTicket",
    summary="Set a ticket's status and a short answer the person can see (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def update_support_ticket(
    ticket_id: uuid.UUID, body: SupportTicketUpdate, request: Request, user: CurrentUserDep
) -> Response:
    _may(request, user, "reviewer")
    found = await _rights(request).admin_set(
        user.user_id,
        ticket_id,
        body.status,
        body.resolution,
        client_ip=request.client.host if request.client else None,
    )
    if not found:
        raise _hidden()
    return Response(status_code=204)
