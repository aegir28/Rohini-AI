"""User-facing endpoints for the n8n-orchestrated analysis: start, cancel, read the finished report."""

import uuid
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import Field, model_validator

from app.api.launch_gate import require_new_work_allowed
from app.api.operator import OPERATOR_ONLY
from app.api.profile_scope import PROFILE_SCOPED_CASE, PROFILE_SCOPED_RUN
from app.auth.dependencies import CurrentUserDep
from app.auth.roles import allowed
from app.core.config import Settings
from app.core.errors import AppError
from app.metrics.admin import record_report_download
from app.orchestration.starter import AnalysisStarter
from app.schemas.common import WireModel
from app.schemas.errors import ErrorCode
from app.schemas.report import PatientReport

router = APIRouter(tags=["analysis"])


class StartedRun(WireModel):
    run_id: str
    created: bool


_MODE_WORDS = {
    "auto": "auto",
    "automatic": "auto",
    "automatically": "auto",
    "default": "auto",
    "": "auto",
    "quick": "quick",
    "fast": "quick",
    "reuse": "quick",
    "full": "full",
    "complete": "full",
    "thorough": "full",
    "everything": "full",
}


def normalise_mode(raw: Any) -> str:
    """Every spelling a client may send for the three modes: auto (also automatic, default, empty or
    absent), quick and full, in any capitals. Anything else is refused with the normal validation error."""
    if raw is None:
        return "auto"
    word = str(raw).strip().lower()
    return _MODE_WORDS.get(word, word)


class ReanalysisIn(WireModel):
    """A request for a new review. The note is the person's own words (kept as information they
    reported). An empty or null note means "no note"; the mode may be auto (or automatic), quick or
    full, in any capitals."""

    note: str | None = Field(default=None, max_length=1000)
    mode: str = Field(default="auto", pattern=r"^(auto|quick|full)$")

    @model_validator(mode="before")
    @classmethod
    def _tolerant(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        note = out.get("note")
        if note is None or (isinstance(note, str) and not note.strip()):
            out.pop("note", None)  # no note
        elif isinstance(note, str):
            out["note"] = note.strip()
        if "mode" in out:
            out["mode"] = normalise_mode(out["mode"])
        return out


class StartedReanalysis(StartedRun):
    mode: str  # quick | full: what was chosen (full automatically when files were added)


class ReportVersion(WireModel):
    version: int
    run_id: str
    created_at: str | None = None
    mode: str  # first | quick | full
    note: str | None = None


class WhatChanged(WireModel):
    lines: list[str]


class ReportDownloadIn(WireModel):
    """A download of the report, logged for audit. `full` is the administrator's full analysis."""

    run_id: uuid.UUID | None = None
    version: int | None = Field(default=None, ge=1, le=9999)
    kind: Literal["user", "full"] = "user"


def _starter(request: Request) -> AnalysisStarter:
    starter = request.app.state.analysis_starter
    if starter is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "Analysis is not available right now.", status_code=503)
    return cast(AnalysisStarter, starter)


@router.post(
    "/cases/{case_id}/analysis",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=StartedRun,
    operation_id="startAnalysis",
    dependencies=[*PROFILE_SCOPED_CASE, Depends(require_new_work_allowed)],
    summary="Start an analysis (idempotent per Idempotency-Key)",
)
async def start_analysis(
    case_id: uuid.UUID,
    user: CurrentUserDep,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")],
) -> StartedRun:
    run_id, created = await _starter(request).start(user, case_id, idempotency_key)
    return StartedRun(run_id=str(run_id), created=created)


@router.post(
    "/cases/{case_id}/reanalysis",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=StartedReanalysis,
    operation_id="startReanalysis",
    dependencies=[*PROFILE_SCOPED_CASE, Depends(require_new_work_allowed)],
    summary="Review the case again with the newest rules (quick reuses the cached reading, full reads all)",
)
async def start_reanalysis(
    case_id: uuid.UUID,
    body: ReanalysisIn,
    user: CurrentUserDep,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")],
) -> StartedReanalysis:
    run_id, created, mode = await _starter(request).reanalyze(
        user, case_id, idempotency_key, note=body.note, mode=body.mode
    )
    return StartedReanalysis(run_id=str(run_id), created=created, mode=mode)


@router.get(
    "/cases/{case_id}/report-versions",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=list[ReportVersion],
    response_model_exclude_none=True,
    operation_id="listReportVersions",
    summary="The finished reviews of the case: Report v1, v2, v3 (oldest first)",
)
async def list_report_versions(
    case_id: uuid.UUID, user: CurrentUserDep, request: Request
) -> list[ReportVersion]:
    return [ReportVersion.model_validate(v) for v in await _starter(request).versions(user, case_id)]


@router.get(
    "/analysis/{run_id}/what-changed",
    dependencies=PROFILE_SCOPED_RUN,
    response_model=WhatChanged,
    operation_id="getWhatChanged",
    summary="What is different from the review before this one, in simple words",
    responses={404: {"description": "This run has no earlier review to compare with."}},
)
async def get_what_changed(run_id: uuid.UUID, user: CurrentUserDep, request: Request) -> WhatChanged:
    payload = await _starter(request).report(user, run_id, "what_changed")
    if payload is None:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "Nothing to compare with.", status_code=404)
    return WhatChanged(lines=[str(x) for x in cast(list[Any], payload.get("lines", []))])


@router.post(
    "/analysis/{run_id}/cancel",
    dependencies=PROFILE_SCOPED_RUN,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="cancelAnalysis",
    summary="Ask a running analysis to stop",
)
async def cancel_analysis(run_id: uuid.UUID, user: CurrentUserDep, request: Request) -> None:
    await _starter(request).cancel(user, run_id)


@router.post(
    "/analysis/{run_id}/resume",
    dependencies=PROFILE_SCOPED_RUN,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="resumeAnalysis",
    summary="Resume an analysis that stopped part-way (finished parts are not redone)",
)
async def resume_analysis(run_id: uuid.UUID, user: CurrentUserDep, request: Request) -> None:
    await _starter(request).resume(user, run_id)


@router.get(
    "/analysis/{run_id}/report",
    response_model=PatientReport,
    operation_id="getRunReport",
    **OPERATOR_ONLY,
    summary="The finished patient report of a run",
    responses={404: {"description": "No report for this run (yet)."}},
)
async def get_report(run_id: uuid.UUID, user: CurrentUserDep, request: Request) -> PatientReport:
    payload = await _starter(request).report(user, run_id, "report")
    if payload is None:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "No report for this run yet.", status_code=404)
    return PatientReport.model_validate(payload)


@router.get(
    "/analysis/{run_id}/case-report",
    response_model=dict[str, Any],
    operation_id="getRunCaseReport",
    **OPERATOR_ONLY,
    summary="The case-model report (case_report.v3) of a run; its early preview while the run is still going",
    responses={404: {"description": "No case report for this run (yet)."}},
)
async def get_run_case_report(run_id: uuid.UUID, user: CurrentUserDep, request: Request) -> dict[str, Any]:
    starter = _starter(request)
    payload = await starter.report(user, run_id, "case_report")
    if payload is None:
        # While the analysis is still running, the checked report built from the case alone (the cards, short
        # points, charts and questions) is already there: it is shown early and replaced by the final one.
        payload = await starter.report(user, run_id, "case_report_preview")
    if payload is None:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "No case report for this run yet.", status_code=404)
    return dict(payload)


@router.post(
    "/cases/{case_id}/report-downloads",
    dependencies=PROFILE_SCOPED_CASE,
    status_code=status.HTTP_201_CREATED,
    response_model=dict[str, str],
    operation_id="logReportDownload",
    summary="Log that the report was downloaded (case, version, person, time) for audit",
    responses={404: {"description": "Not your case (or, for the full analysis, not an administrator)."}},
)
async def log_report_download(
    case_id: uuid.UUID, body: ReportDownloadIn, user: CurrentUserDep, request: Request
) -> dict[str, str]:
    settings = cast(Settings, request.app.state.settings)
    if body.kind == "full" and not allowed(
        settings.admin_user_ids, settings.admin_roles, user.user_id, "owner"
    ):
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
    database = request.app.state.database
    if database is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    try:
        new_id = await record_report_download(
            database, user.user_id, case_id, run_id=body.run_id, version=body.version, kind=body.kind
        )
    except LookupError:
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404) from None
    return {"id": str(new_id)}
