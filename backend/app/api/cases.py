"""/cases: the case lifecycle. The owner is always the verified caller (no owner or user ID is accepted)."""

import uuid
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Header, Request, Response, status

from app.api.dependencies import CaseServiceDep, DatabaseDep, client_ip
from app.api.launch_gate import require_new_work_allowed
from app.auth.dependencies import CurrentUserDep
from app.chat.text import SELF_HARM, URGENT
from app.core.config import Settings
from app.core.errors import AppError
from app.safety.red_flags import check
from app.schemas.case_api import (
    CaseSettingsInput,
    CaseSummary,
    NewCaseInput,
    RenameCaseInput,
    SafetyCheckRequest,
    SafetyCheckResult,
)
from app.schemas.errors import ErrorCode
from app.services.consent import require_current_consent

router = APIRouter(prefix="/cases", tags=["cases"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "No such case for this account."}}

CaseId = Annotated[uuid.UUID, "case id"]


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
    dependencies=[Depends(require_new_work_allowed)],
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
    # category is returned.
    screen = check(f"{body.concern}\n{body.proposed_treatment or ''}", [])
    if screen.red_flag:
        message = URGENT["en"] + (("\n\n" + SELF_HARM["en"]) if screen.category == "self_harm" else "")
        raise AppError(
            ErrorCode.URGENT_HELP_NEEDED,
            message,
            status_code=422,
            details={"red_flag": True, "category": screen.category},
        )
    # One versioned consent per ACCOUNT (not per case). Checked after the urgent-help screen, so a person in
    # an emergency
    # is never held behind a consent screen.
    settings = cast(Settings, request.app.state.settings)
    if settings.consent_required:
        async with database.user_session(user) as connection:
            await require_current_consent(connection, user.user_id, settings)
    summary, created = await cases.create_idempotent(
        user, body, client_ip=client_ip(request), request_key=idempotency_key
    )
    if not created:  # the same Idempotency-Key again: the same case, nothing new
        response.status_code = status.HTTP_200_OK
    return summary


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
