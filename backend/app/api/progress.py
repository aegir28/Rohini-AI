"""GET /cases/{case_id}/progress: the patient-safe progress feed (Rohini AI 2.0).

The response is built ONLY from persisted `analysis_events` (generic stage codes) and the run's own
status. It carries no internal stage name, no specialist or model information, no count of anything and
no time-based estimate: the percent is `step / total_steps` of the newest stored event, so it can only
move when something real happened. Read under the caller's own row-level security; another account's
case is the same 404 as one that does not exist."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import text

from app.api.dependencies import DatabaseDep
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.chat.text import ANALYSIS_FAILED
from app.db import cases as case_repo
from app.orchestration import patient_stages as stages
from app.schemas.common import WireModel
from app.services.cases import case_not_found

router = APIRouter(prefix="/cases/{case_id}", tags=["progress"], dependencies=PROFILE_SCOPED_CASE)

StageCode = Literal["received", "history", "review", "connect", "prepare", "ready", "failed"]
ProgressState = Literal["not_started", "in_progress", "ready", "failed"]


class ProgressEvent(WireModel):
    seq: Annotated[int, Field(ge=1)]
    stage_code: StageCode
    at: str


class CaseProgress(WireModel):
    state: ProgressState
    # Absent only while nothing has started.
    stage_code: StageCode | None = None
    step: Annotated[int, Field(ge=0, le=stages.TOTAL_STEPS)]
    total_steps: Annotated[int, Field(ge=stages.TOTAL_STEPS, le=stages.TOTAL_STEPS)]
    percent_from_events: Annotated[int, Field(ge=0, le=100)]
    events: list[ProgressEvent]
    # Present only when `state` is `failed`: the one fixed, person-safe sentence (in the case's language).
    failure_message: str | None = None


def build_progress(
    run_status: str | None, events: list[tuple[int, str, str]], language: str = "en"
) -> CaseProgress:
    """Pure: the wire body from the newest run's status and its stored events (seq, code, iso time)."""
    codes = [c for _, c, _ in events]
    step = max((stages.rank(c) for c in codes), default=0)
    if run_status is None:
        return CaseProgress.model_validate(
            {
                "state": "not_started",
                "step": 0,
                "total_steps": stages.TOTAL_STEPS,
                "percent_from_events": 0,
                "events": [],
            }
        )
    if run_status in ("complete", "partial"):
        state, code, step = "ready", "ready", stages.TOTAL_STEPS
    elif run_status == "failed":
        state, code = "failed", "failed"
    else:
        state = "in_progress"
        # The newest stored step; a run with no event yet (started before the feed existed) has at least been
        # received.
        code = next((c for c in reversed(codes) if c != stages.FAILED), "received")
        step = max(step, 1)
    body: dict[str, object] = {
        "state": state,
        "stage_code": code,
        "step": step,
        "total_steps": stages.TOTAL_STEPS,
        "percent_from_events": stages.percent(step),
        "events": [{"seq": n, "stage_code": c, "at": at} for n, c, at in events],
    }
    if state == "failed":
        body["failure_message"] = ANALYSIS_FAILED.get(language, ANALYSIS_FAILED["en"])
    return CaseProgress.model_validate(body)


@router.get(
    "/progress",
    response_model=CaseProgress,
    response_model_exclude_none=True,
    operation_id="getCaseProgress",
    summary="Where the newest analysis of this case stands (generic stages only; percent from stored events)",
    responses={404: {"description": "No such case for this account."}},
)
async def get_case_progress(case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep) -> CaseProgress:
    async with database.user_session(user) as conn:
        case = await case_repo.get_case(conn, user.user_id, case_id)
        if case is None:
            raise case_not_found()
        run = (
            await conn.execute(
                text(
                    "select id, status from public.workflow_runs where case_id = :c and owner_user_id = :o"
                    " and definition = 'case_analysis' order by created_at desc limit 1"
                ),
                {"c": case_id, "o": user.user_id},
            )
        ).first()
        if run is None:
            return build_progress(None, [])
        rows = (
            await conn.execute(
                text(
                    "select seq, stage_code, at from public.analysis_events"
                    " where run_id = :r and owner_user_id = :o order by seq"
                ),
                {"r": run[0], "o": user.user_id},
            )
        ).all()
    return build_progress(
        str(run[1]), [(int(r[0]), str(r[1]), r[2].isoformat()) for r in rows], case.report_language
    )
