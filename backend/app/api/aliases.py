"""Run-scoped and case-scoped read paths named in the product API.

These are thin views over the same stored, verified artifacts the `/cases/{id}/results/*` reads serve; they
add no new data and run no model. Run-scoped reads take a run id (the report, perspectives and questions of
THAT run); every one runs under the caller's own row-level security, so another person's run is the same 404
as one that does not exist.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Header, Path, Request, status
from sqlalchemy import text

from app.api.dependencies import DatabaseDep
from app.api.operator import OPERATOR_ONLY
from app.api.orchestration import StartedRun
from app.api.profile_scope import PROFILE_SCOPED_CASE, PROFILE_SCOPED_RUN
from app.api.results import _ITEM_ID, get_comparison, get_timeline
from app.api.second_opinion import start_second_opinion
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.db import cases as case_repo
from app.orchestration.reader import FINISHED, ResultReader
from app.orchestration.results import KINDS_FOR, RunResults, perspectives_data, trace_sources, with_states
from app.orchestration.trace import Tracer
from app.safety.warning_signs import check
from app.schemas.case_api import SafetyCheckRequest, SafetyCheckResult
from app.schemas.comparison import Comparison
from app.schemas.errors import ErrorCode
from app.schemas.perspectives import PerspectivesData
from app.schemas.questions import Question
from app.schemas.report import PatientReport
from app.schemas.timeline import TimelineData
from app.schemas.trace import Trace
from app.services.cases import case_not_found

cases_router = APIRouter(prefix="/cases/{case_id}", tags=["cases"])
runs_router = APIRouter(prefix="/runs/{run_id}", tags=["runs"])

_CASE_404: dict[int | str, dict[str, Any]] = {404: {"description": "No such case for this account."}}
_RUN_404: dict[int | str, dict[str, Any]] = {
    404: {"description": "No such run, or no finished result for it."}
}


# ── case-scoped ────────────────────────────────────────────────────────────────────────────────────
@cases_router.post(
    "/safety-check",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=SafetyCheckResult,
    response_model_exclude_none=True,
    operation_id="safetyCheckCase",
    summary="Red-flag screen for one of the caller's cases (rules only: no AI, nothing stored or logged)",
    responses=_CASE_404,
)
async def safety_check_case(
    case_id: uuid.UUID, body: SafetyCheckRequest, user: CurrentUserDep, database: DatabaseDep
) -> SafetyCheckResult:
    async with database.user_session(user) as conn:
        if await case_repo.get_case(conn, user.user_id, case_id) is None:
            raise case_not_found()
    result = check(body.text, body.current_symptoms)
    return SafetyCheckResult.model_validate(
        {"red_flag": result.red_flag, "matched": result.matched}
        | ({"category": result.category} if result.category else {})
    )


@cases_router.get(
    "/timeline",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=TimelineData,
    response_model_exclude_none=True,
    operation_id="getCaseTimeline",
    summary="The dated timeline of the case's records",
    responses=_CASE_404,
)
async def case_timeline(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> TimelineData:
    return await get_timeline(case_id, user, database, request)


@cases_router.get(
    "/comparison",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=Comparison,
    response_model_exclude_none=True,
    operation_id="getCaseComparison",
    summary="The second opinion compared with the first, side by side",
    responses=_CASE_404,
)
async def case_comparison(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> Comparison:
    return await get_comparison(case_id, user, database, request)


@cases_router.post(
    "/second-opinions",
    dependencies=PROFILE_SCOPED_CASE,
    status_code=status.HTTP_202_ACCEPTED,
    response_model=StartedRun,
    operation_id="startCaseSecondOpinion",
    summary="Compare a second opinion with the first analysis (idempotent per Idempotency-Key)",
    responses=_CASE_404,
)
async def case_second_opinions(
    case_id: uuid.UUID,
    user: CurrentUserDep,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")],
) -> StartedRun:
    return await start_second_opinion(case_id, user, request, idempotency_key)


# ── run-scoped ─────────────────────────────────────────────────────────────────────────────────────
async def _load_run(user: Any, database: Any, run_id: uuid.UUID, view: str) -> RunResults:
    async with database.user_session(user) as conn:
        run = (
            await conn.execute(
                text(
                    "select case_id, definition, status from public.workflow_runs"
                    " where id = :r and owner_user_id = :o"
                ),
                {"r": run_id, "o": user.user_id},
            )
        ).first()
    if run is None or run[2] not in FINISHED:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "No finished result for this run.", status_code=404)
    return await ResultReader(database).load(user, run_id, run[0], str(run[1]), KINDS_FOR[view])


@runs_router.get(
    "/perspectives",
    response_model=PerspectivesData,
    response_model_exclude_none=True,
    operation_id="getRunPerspectives",
    **OPERATOR_ONLY,
    summary="The specialist perspectives of one run and why they were chosen",
    responses=_RUN_404,
)
async def run_perspectives(
    run_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep
) -> PerspectivesData:
    data = perspectives_data(await _load_run(user, database, run_id, "perspectives"))
    if data is None:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "No finished result for this run.", status_code=404)
    return data


@runs_router.get(
    "/report",
    response_model=PatientReport,
    response_model_exclude_none=True,
    operation_id="getRunReportById",
    **OPERATOR_ONLY,
    summary="The patient report of one run",
    responses=_RUN_404,
)
async def run_report(run_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep) -> PatientReport:
    results = await _load_run(user, database, run_id, "report")
    if results.report is None:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "No finished result for this run.", status_code=404)
    return results.report


@runs_router.get(
    "/questions",
    dependencies=PROFILE_SCOPED_RUN,
    response_model=list[Question],
    response_model_exclude_none=True,
    operation_id="getRunQuestions",
    summary="The personalised questions of one run, with the person's own status and notes",
    responses=_RUN_404,
)
async def run_questions(run_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep) -> list[Question]:
    results = await _load_run(user, database, run_id, "questions")
    if not results.questions:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "No finished result for this run.", status_code=404)
    return with_states(results.questions, results.states)


@runs_router.get(
    "/trace/{item_id}",
    response_model=Trace,
    response_model_exclude_none=True,
    operation_id="getRunTrace",
    **OPERATOR_ONLY,
    summary="Where a statement in one run's report comes from, down to the page",
    responses=_RUN_404,
)
async def run_trace(
    run_id: uuid.UUID,
    item_id: Annotated[str, Path(pattern=_ITEM_ID.pattern)],
    user: CurrentUserDep,
    database: DatabaseDep,
) -> Trace:
    results = await _load_run(user, database, run_id, "trace")
    trace = Tracer(trace_sources(results)).trace(item_id)
    if trace is None:
        raise AppError(ErrorCode.TRACE_ITEM_NOT_FOUND, "That item could not be traced.", status_code=404)
    return trace
