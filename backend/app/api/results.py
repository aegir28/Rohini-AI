"""Owner-scoped reads of a case's finished analysis (and the question edits a person makes).

Results come from the stored, versioned, de-identified artifacts of the caller's own newest
finished run, under row-level security. Another person's case is `CASE_NOT_FOUND` (the same as
one that does not exist); a case with no finished run yet is `RUN_NOT_FOUND`. Every response is
validated against the contract the frontend decodes. Nothing here runs a model or reads a document.
"""

import re
import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Request
from sqlalchemy import text

from app.api.dependencies import DatabaseDep
from app.api.operator import OPERATOR_ONLY
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.db import cases as case_repo
from app.orchestration.reader import ResultReader
from app.orchestration.results import (
    KINDS_FOR,
    RunResults,
    evidence_data,
    perspectives_data,
    timeline_data,
    trace_sources,
    with_states,
)
from app.orchestration.trace import Tracer
from app.schemas.comparison import Comparison
from app.schemas.cross_review import CrossReviewData
from app.schemas.errors import ErrorCode
from app.schemas.evidence import EvidenceData
from app.schemas.perspectives import PerspectivesData
from app.schemas.questions import Question, QuestionPatch
from app.schemas.report import PatientReport
from app.schemas.synthesis import Synthesis
from app.schemas.timeline import TimelineData
from app.schemas.trace import Trace
from app.services.cases import case_not_found

router = APIRouter(prefix="/cases/{case_id}/results", tags=["results"])

_ITEM_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_NOT_YET = "No results for this case yet."
_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: {"description": "No such case, or no finished analysis yet."}
}


def _no_results() -> AppError:
    return AppError(ErrorCode.RUN_NOT_FOUND, _NOT_YET, status_code=404)


async def _results(
    request: Request,
    user: Any,
    database: Any,
    case_id: uuid.UUID,
    view: str,
    definition: str = "case_analysis",
) -> RunResults:
    del request
    async with database.user_session(user) as conn:
        if await case_repo.get_case(conn, user.user_id, case_id) is None:
            raise case_not_found()
    reader = ResultReader(database)
    found = await reader.latest_run(user, case_id, definition)
    if found is None:
        raise _no_results()
    return await reader.load(user, found[0], case_id, definition, KINDS_FOR[view])


@router.get(
    "/timeline",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=TimelineData,
    response_model_exclude_none=True,
    operation_id="getTimeline",
    summary="The dated timeline of the case's records",
    responses=_RESPONSES,
)
async def get_timeline(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> TimelineData:
    results = await _results(request, user, database, case_id, "timeline")
    if results.context is None:
        raise _no_results()
    return timeline_data(results.context)


@router.get(
    "/perspectives",
    response_model=PerspectivesData,
    response_model_exclude_none=True,
    operation_id="getPerspectives",
    **OPERATOR_ONLY,
    summary="The specialist perspectives and why they were chosen",
    responses=_RESPONSES,
)
async def get_perspectives(
    case_id: uuid.UUID,
    user: CurrentUserDep,
    database: DatabaseDep,
    request: Request,
    run: Literal["analysis", "second_opinion"] = "analysis",
) -> PerspectivesData:
    definition = "second_opinion" if run == "second_opinion" else "case_analysis"
    data = perspectives_data(await _results(request, user, database, case_id, "perspectives", definition))
    if data is None:
        raise _no_results()
    return data


@router.get(
    "/evidence",
    response_model=EvidenceData,
    response_model_exclude_none=True,
    operation_id="getEvidence",
    **OPERATOR_ONLY,
    summary="The claims that were checked against the records",
    responses=_RESPONSES,
)
async def get_evidence(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> EvidenceData:
    data = evidence_data(await _results(request, user, database, case_id, "evidence"))
    if data is None:
        raise _no_results()
    return data


@router.get(
    "/cross-review",
    response_model=CrossReviewData,
    response_model_exclude_none=True,
    operation_id="getCrossReview",
    **OPERATOR_ONLY,
    summary="How the perspectives relate, topic by topic",
    responses=_RESPONSES,
)
async def get_cross_review(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> CrossReviewData:
    results = await _results(request, user, database, case_id, "cross-review")
    if results.cross is None:
        raise _no_results()
    return results.cross


@router.get(
    "/synthesis",
    response_model=Synthesis,
    response_model_exclude_none=True,
    operation_id="getSynthesis",
    **OPERATOR_ONLY,
    summary="The combined review the report is written from",
    responses=_RESPONSES,
)
async def get_synthesis(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> Synthesis:
    results = await _results(request, user, database, case_id, "synthesis")
    if results.synthesis is None:
        raise _no_results()
    return results.synthesis


@router.get(
    "/report",
    response_model=PatientReport,
    response_model_exclude_none=True,
    operation_id="getCaseReport",
    **OPERATOR_ONLY,
    summary="The patient report of the case's newest finished analysis",
    responses=_RESPONSES,
)
async def get_case_report(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> PatientReport:
    results = await _results(request, user, database, case_id, "report")
    if results.report is None:
        raise _no_results()
    return results.report


@router.get(
    "/case-report",
    response_model=dict[str, Any],
    operation_id="getCaseModelReport",
    **OPERATOR_ONLY,
    summary="The case-model report (case_report.v3) of the case's newest finished analysis",
    responses=_RESPONSES,
)
async def get_case_model_report(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> dict[str, Any]:
    results = await _results(request, user, database, case_id, "case-report")
    if results.case_report is None:
        raise _no_results()
    return results.case_report


@router.get(
    "/questions",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=list[Question],
    response_model_exclude_none=True,
    operation_id="getQuestions",
    summary="The personalised questions, with the person's own status and notes",
    responses=_RESPONSES,
)
async def get_questions(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> list[Question]:
    results = await _results(request, user, database, case_id, "questions")
    if not results.questions:
        raise _no_results()
    return with_states(results.questions, results.states)


@router.patch(
    "/questions/{question_id}",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=Question,
    response_model_exclude_none=True,
    operation_id="updateQuestion",
    summary="Mark a question asked or answered, or add a private note",
    responses=_RESPONSES,
)
async def update_question(
    case_id: uuid.UUID,
    question_id: Annotated[str, Path(pattern=_ITEM_ID.pattern)],
    patch: QuestionPatch,
    user: CurrentUserDep,
    database: DatabaseDep,
    request: Request,
) -> Question:
    if patch.status is None and patch.note is None:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Nothing to change.", status_code=422)
    results = await _results(request, user, database, case_id, "questions")
    question = next((q for q in results.questions if q.id == question_id), None)
    if question is None:
        raise AppError(ErrorCode.NOT_FOUND, "Question could not be found.", status_code=404)
    async with database.user_session(user) as conn:
        row = (
            await conn.execute(
                text(
                    "insert into public.question_states (case_id, run_id, question_id, status, note)"
                    " values (:c, :r, :q, coalesce(:s, 'not_asked'), :n)"
                    " on conflict (run_id, question_id) do update set"
                    " status = coalesce(:s, public.question_states.status),"
                    " note = case when :ng then :n else public.question_states.note end"
                    " returning status, note"
                ),
                {
                    "c": case_id,
                    "r": results.run_id,
                    "q": question_id,
                    "s": patch.status,
                    "n": (patch.note or None) if patch.note is not None else None,
                    "ng": patch.note is not None,
                },
            )
        ).one()
    return question.model_copy(update={"status": row[0], "note": row[1]})


@router.get(
    "/trace/{item_id}",
    response_model=Trace,
    response_model_exclude_none=True,
    operation_id="getTrace",
    **OPERATOR_ONLY,
    summary="Where a statement in the report comes from, down to the page",
    responses=_RESPONSES,
)
async def get_trace(
    case_id: uuid.UUID,
    item_id: Annotated[str, Path(pattern=_ITEM_ID.pattern)],
    user: CurrentUserDep,
    database: DatabaseDep,
    request: Request,
) -> Trace:
    primary = await _results(request, user, database, case_id, "trace")
    second: RunResults | None = None
    if item_id.startswith("cmp_"):
        reader = ResultReader(database)
        found = await reader.latest_run(user, case_id, "second_opinion")
        if found is None:
            raise _no_results()
        second = await reader.load(user, found[0], case_id, "second_opinion", KINDS_FOR["trace"])
    trace = Tracer(trace_sources(primary, second)).trace(item_id)
    if trace is None:
        raise AppError(ErrorCode.TRACE_ITEM_NOT_FOUND, "That item could not be traced.", status_code=404)
    return trace


@router.get(
    "/comparison",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=Comparison,
    response_model_exclude_none=True,
    operation_id="getComparison",
    summary="The second opinion compared with the first, side by side",
    responses=_RESPONSES,
)
async def get_comparison(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> Comparison:
    results = await _results(request, user, database, case_id, "comparison", "second_opinion")
    if results.comparison is None:
        raise _no_results()
    return results.comparison
