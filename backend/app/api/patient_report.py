"""GET /cases/{case_id}/report: the patient report of Rohini AI 2.0 (a summary and two question lists).

It is a VIEW over the stored, immutable report of one finished analysis (the 12-section `report.v2`
artifact): the summary is that report's section 1, the questions are its sections 9 (current doctor)
and 10 (second-opinion doctor). Nothing is generated, rewritten or invented here. The long report, the
specialist section, priorities, evidence list and run internals stay operator-only. A line of text that
names the machinery (`app.safety.patient_surface`) is dropped rather than shown; the count of dropped
lines is logged, never the text.

`snapshot_id` is the stored report's own id: immutable for a version, new for every new analysis."""

import logging
import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from pydantic import Field
from sqlalchemy import text

from app.api.dependencies import DatabaseDep
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.db import cases as case_repo
from app.safety.patient_surface import text_leaks
from app.schemas.common import Id, WireModel
from app.schemas.errors import ErrorCode
from app.schemas.report import PatientReport, ReportSection
from app.services.cases import case_not_found

logger = logging.getLogger("advisorai.patient_report")
router = APIRouter(prefix="/cases/{case_id}", tags=["report"])

SUMMARY, QUESTIONS_CURRENT, QUESTIONS_SECOND = 1, 9, 10


class SummaryLine(WireModel):
    id: Id | None = None
    text: str
    # `uncertain` or `missing` only; the stored `disagreement` flag is an internal notion and is shown as
    # `uncertain`.
    flag: str | None = None
    # Where the line comes from, as far as the stored report says: `your_information` (what the person
    # told us or shared), `interpretation` (a reading of it) or `reference` (general background).
    # Absent when not recorded.
    source: str | None = None


class QuestionLine(WireModel):
    id: Id
    text: str


class PatientReportView(WireModel):
    snapshot_id: Id
    version: Annotated[int, Field(ge=1)]
    case_id: Id
    generated_at: str
    summary: list[SummaryLine]
    questions_current_doctor: list[QuestionLine]
    questions_second_opinion: list[QuestionLine]
    # True when one or more documents could not be read clearly and the report is based on the rest.
    partial: bool = False
    # How soon to get help, from the case report's warning-sign check (code, not a model):
    # `emergency` (call 112 now) or `today` (see a doctor today). Absent when neither applies.
    # Clients show fixed words for each level; no case-specific text is exposed.
    urgency: Literal["emergency", "today"] | None = None


_SOURCE_BY_KIND = {
    "patient_fact": "your_information",
    "interpretation": "interpretation",
    "external_evidence": "reference",
}


def _section(report: PatientReport, number: int) -> ReportSection:
    return next(s for s in report.sections if s.number == number)


def build_view(report: PatientReport, version: int, *, partial: bool = False) -> PatientReportView:
    """Pure: the patient view of one stored report."""
    dropped = 0
    summary: list[SummaryLine] = []
    for item in _section(report, SUMMARY).items:
        if text_leaks(item.text):
            dropped += 1
            continue
        line: dict[str, object] = {"text": item.text}
        if item.id:
            line["id"] = item.id
        if item.flag:
            line["flag"] = "missing" if item.flag == "missing" else "uncertain"
        if item.kind in _SOURCE_BY_KIND:
            line["source"] = _SOURCE_BY_KIND[item.kind]
        summary.append(SummaryLine.model_validate(line))
    questions: dict[int, list[QuestionLine]] = {QUESTIONS_CURRENT: [], QUESTIONS_SECOND: []}
    for number in questions:
        for item in _section(report, number).items:
            if (
                item.kind == "template" or not item.id
            ):  # the "no questions were generated" note is not a question
                continue
            if text_leaks(item.text):
                dropped += 1
                continue
            questions[number].append(QuestionLine.model_validate({"id": item.id, "text": item.text}))
    if dropped:
        logger.warning("patient_report_lines_dropped count=%d", dropped)
    return PatientReportView(
        snapshot_id=report.id,
        version=version,
        case_id=report.case_id,
        generated_at=report.generated_at,
        summary=summary,
        questions_current_doctor=questions[QUESTIONS_CURRENT],
        questions_second_opinion=questions[QUESTIONS_SECOND],
        partial=partial,
    )


@router.get(
    "/report",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=PatientReportView,
    response_model_exclude_none=True,
    operation_id="getPatientReport",
    summary="The patient report: a summary and the questions to ask (newest version, or ?version=n)",
    responses={404: {"description": "No such case, or no finished analysis (or version) yet."}},
)
async def get_patient_report(
    case_id: uuid.UUID,
    user: CurrentUserDep,
    database: DatabaseDep,
    version: Annotated[int | None, Query(ge=1, le=9999)] = None,
) -> PatientReportView:
    async with database.user_session(user) as conn:
        if await case_repo.get_case(conn, user.user_id, case_id) is None:
            raise case_not_found()
        runs = [
            (r[0], r[1])
            for r in (
                await conn.execute(
                    text(
                        "select id, status from public.workflow_runs"
                        " where case_id = :c and owner_user_id = :o"
                        " and definition = 'case_analysis' and status in ('complete', 'partial')"
                        " order by created_at"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            ).all()
        ]
        number = version if version is not None else len(runs)
        if not runs or number < 1 or number > len(runs):
            raise AppError(ErrorCode.RUN_NOT_FOUND, "No report yet.", status_code=404)
        payload = (
            await conn.execute(
                text(
                    "select payload from public.analysis_artifacts where run_id = :r and owner_user_id = :o"
                    " and kind = 'report' and key = '-'"
                ),
                {"r": runs[number - 1][0], "o": user.user_id},
            )
        ).first()
        urgent = (
            await conn.execute(
                text(
                    "select payload->'urgent' from public.analysis_artifacts"
                    " where run_id = :r and owner_user_id = :o and kind = 'case_report' and key = '-'"
                ),
                {"r": runs[number - 1][0], "o": user.user_id},
            )
        ).first()
    if payload is None:
        raise AppError(ErrorCode.RUN_NOT_FOUND, "No report yet.", status_code=404)
    view = build_view(
        PatientReport.model_validate(dict(payload[0])), number, partial=runs[number - 1][1] == "partial"
    )
    return view.model_copy(update={"urgency": urgency_of(urgent[0] if urgent else None)})


def urgency_of(urgent: Any) -> Literal["emergency", "today"] | None:
    """The banner level of a stored case report. A report written before the two levels existed has only
    `show`: its banner was the 112 one."""
    if not isinstance(urgent, dict) or not urgent.get("show"):
        return None
    return "today" if urgent.get("level") == "today" else "emergency"
