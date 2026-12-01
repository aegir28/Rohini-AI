"""/cases: the case lifecycle. The owner is always the verified caller (no owner or user ID is accepted)."""

import uuid
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Header, Request, Response, status
from sqlalchemy import text

from app.api.dependencies import CaseServiceDep, DatabaseDep, client_ip
from app.api.launch_gate import check_new_work_allowed
from app.auth.dependencies import CurrentUserDep
from app.chat.text import SELF_HARM, URGENT
from app.core.config import Settings
from app.core.errors import AppError
from app.safety.red_flags import check
from app.schemas.case_api import (
    CaseSettingsInput,
    CaseSummary,
    Concern,
    NewCaseInput,
    RenameCaseInput,
    SafetyCheckRequest,
    SafetyCheckResult,
)
from app.schemas.common import WireModel
from app.schemas.errors import ErrorCode
from app.services.cases import case_not_found
from app.services.consent import require_current_consent

router = APIRouter(prefix="/cases", tags=["cases"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "No such case for this account."}}

CaseId = Annotated[uuid.UUID, "case id"]


def _raise_if_urgent(words: str) -> None:
    """The server-side red-flag screen. Raises 422 URGENT_HELP_NEEDED; nothing is stored or logged."""
    screen = check(words, [])
    if screen.red_flag:
        message = URGENT["en"] + (("\n\n" + SELF_HARM["en"]) if screen.category == "self_harm" else "")
        raise AppError(
            ErrorCode.URGENT_HELP_NEEDED,
            message,
            status_code=422,
            details={"red_flag": True, "category": screen.category},
        )


async def _new_work_gate(request: Request, user: CurrentUserDep) -> None:
    """The pause / invite gate for a new case, except for a message that is an emergency: that one is answered
    with the urgent-help text (by the handler), never with "paused"."""
    try:
        data = await request.json()
    except ValueError:
        data = None
    if isinstance(data, dict):
        words = "\n".join(
            str(data[k]) for k in ("concern", "proposed_treatment") if isinstance(data.get(k), str)
        )
        if words and check(words, []).red_flag:
            return
    check_new_work_allowed(cast(Settings, request.app.state.settings), user)


class ConcernInput(WireModel):
    concern: Concern


class ConcernSaved(WireModel):
    saved: bool


@router.post(
    "/safety-check",
    response_model=SafetyCheckResult,
    response_model_exclude_none=True,
    summary="Red-flag screen (rules only: no AI, nothing stored or logged)",
    operation_id="safetyCheck",
    responses=_AUTH,
)
async def safety_check(body: SafetyCheckRequest, user: CurrentUserDep) -> SafetyCheckResult:
    del user  # authenticated callers only; the screen itself is stateless
    result = check(body.text, body.current_symptoms)
    return SafetyCheckResult.model_validate(
        {"red_flag": result.red_flag, "matched": result.matched}
        | ({"category": result.category} if result.category else {})
    )


@router.get(
    "",
    response_model=list[CaseSummary],
    response_model_exclude_none=True,
    summary="The caller's cases",
    operation_id="listCases",
    responses=_AUTH,
)
async def list_cases(
    user: CurrentUserDep, cases: CaseServiceDep, person_id: uuid.UUID | None = None
) -> list[CaseSummary]:
    """All of the caller's cases, or only those of one person (`person_id`)."""
    return await cases.list(user, person_id)


@router.post(
    "",
    response_model=CaseSummary,
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
    summary="Create a case",
    operation_id="createCase",
    dependencies=[Depends(_new_work_gate)],
    responses=_AUTH,
)
async def create_case(
    body: NewCaseInput,
    request: Request,
    response: Response,
    user: CurrentUserDep,
    cases: CaseServiceDep,
    database: DatabaseDep,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")
    ] = None,
) -> CaseSummary:
    # The server runs the red-flag screen itself: a client that skipped it (or an old one) cannot start a
    # case that says "I want to die" or "chest pain right now". Nothing is stored or logged; only the
    # category is returned. It runs BEFORE the pause / invite gate, so a person in an emergency is never
    # answered with "paused".
    _raise_if_urgent(f"{body.concern}\n{body.proposed_treatment or ''}")
    settings = cast(Settings, request.app.state.settings)
    # One versioned consent per ACCOUNT (not per case). Checked after the urgent-help screen, so a person in
    # an emergency
    # is never held behind a consent screen.
    if settings.consent_required:
        async with database.user_session(user) as connection:
            await require_current_consent(connection, user.user_id, settings)
    summary, created = await cases.create_idempotent(
        user, body, client_ip=client_ip(request), request_key=idempotency_key
    )
    if not created:  # the same Idempotency-Key again: the same case, nothing new
        response.status_code = status.HTTP_200_OK
    return summary


@router.put(
    "/{case_id}/concern",
    response_model=ConcernSaved,
    summary="Set what the person told us, before any analysis (screened for urgent symptoms first)",
    operation_id="setCaseConcern",
    responses=_AUTH | _NOT_FOUND | {409: {"description": "An analysis has already started for this case."}},
)
async def set_case_concern(
    case_id: uuid.UUID, body: ConcernInput, user: CurrentUserDep, database: DatabaseDep
) -> ConcernSaved:
    """Files are attached to a case before the person presses Send, so the story typed in the same message
    reaches the case here, and the server-side red-flag screen sees it exactly as it would on case creation.
    Urgent wording answers 422 URGENT_HELP_NEEDED and stores nothing."""
    _raise_if_urgent(body.concern)
    async with database.user_session(user) as conn:
        started = (
            await conn.execute(
                text("select 1 from public.workflow_runs where case_id = :c and owner_user_id = :o limit 1"),
                {"c": case_id, "o": user.user_id},
            )
        ).first()
        if started is not None:
            raise AppError(ErrorCode.CONFLICT, "This case has already started.", status_code=409)
        result = await conn.execute(
            text(
                "update public.cases set concern = :concern, updated_at = now()"
                " where id = :id and owner_user_id = :owner and deletion_requested_at is null"
            ),
            {"concern": body.concern, "id": case_id, "owner": user.user_id},
        )
        if not result.rowcount:
            raise case_not_found()
    return ConcernSaved(saved=True)


@router.get(
    "/{case_id}",
    response_model=CaseSummary,
    response_model_exclude_none=True,
    summary="One of the caller's cases",
    operation_id="getCase",
    responses=_AUTH | _NOT_FOUND,
)
async def get_case(case_id: uuid.UUID, user: CurrentUserDep, cases: CaseServiceDep) -> CaseSummary:
    return await cases.get(user, case_id)


@router.patch(
    "/{case_id}",
    response_model=CaseSummary,
    response_model_exclude_none=True,
    summary="Rename a case (only its visible name changes)",
    operation_id="renameCase",
    responses=_AUTH | _NOT_FOUND,
)
async def rename_case(
    case_id: uuid.UUID, body: RenameCaseInput, request: Request, user: CurrentUserDep, cases: CaseServiceDep
) -> CaseSummary:
    return await cases.rename(user, case_id, body, client_ip=client_ip(request))


@router.put(
    "/{case_id}/report-language",
    response_model=CaseSummary,
    response_model_exclude_none=True,
    summary="Choose the language the case's report is written in",
    operation_id="setReportLanguage",
    responses=_AUTH | _NOT_FOUND,
)
async def set_report_language(
    case_id: uuid.UUID, body: CaseSettingsInput, request: Request, user: CurrentUserDep, cases: CaseServiceDep
) -> CaseSummary:
    return await cases.set_report_language(user, case_id, body.report_language, client_ip=client_ip(request))


@router.delete(
    "/{case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a case, its documents and its files",
    operation_id="deleteCase",
    responses=_AUTH | _NOT_FOUND | {503: {"description": "Files could not be removed; retry."}},
)
async def delete_case(
    case_id: uuid.UUID, request: Request, user: CurrentUserDep, cases: CaseServiceDep
) -> Response:
    await cases.delete(user, case_id, client_ip=client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
