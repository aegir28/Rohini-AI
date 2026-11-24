"""/shared/{token}: a no-login way for a doctor to open a case report, and to leave an anonymous rating.

No `CurrentUserDep` anywhere in this file: this is the one place in the API a caller is never asked to
sign in. Resolving the token happens entirely through the backend's own system-role database connection
(migration 20261112000001); a raw database client, with or without credentials, can never call the
underlying function. `Cache-Control: no-store` is already set on every response (app/core/security.py).
The general per-IP rate limit (app/core/ratelimit.py) already covers this path; token guessing is
additionally infeasible on its own (256 bits of randomness per link)."""

from typing import Annotated, Any

from fastapi import APIRouter, Path, Response

from app.api.dependencies import CaseShareServiceDep
from app.schemas.case_share import CaseFact, CaseFacts, FactAnswerInput, SharedCase, SubmitFeedbackInput

router = APIRouter(prefix="/shared", tags=["shared"])

_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "This link is no longer available."}}
TokenPath = Annotated[str, Path(min_length=16, max_length=200, pattern=r"^[A-Za-z0-9_-]+$")]


@router.get(
    "/{token}",
    response_model=SharedCase,
    operation_id="openSharedCase",
    summary="Open a case report with a doctor share link (no sign-in)",
    responses=_NOT_FOUND,
)
async def open_shared_case(token: TokenPath, service: CaseShareServiceDep) -> SharedCase:
    resolved = await service.open(token)
    return SharedCase(case_report=resolved.case_report)


@router.post(
    "/{token}/feedback",
    status_code=204,
    operation_id="submitSharedCaseFeedback",
    summary="A doctor's rating of what they saw (anonymous; at most one per link, the latest one kept)",
    responses=_NOT_FOUND,
)
async def submit_shared_case_feedback(
    token: TokenPath, body: SubmitFeedbackInput, service: CaseShareServiceDep
) -> Response:
    await service.submit_feedback(token, body.rating, body.note)
    return Response(status_code=204)


# ── Confirmed Case File v0: behind ADVISORAI_CONFIRMED_CASE_FILE_ENABLED (404 while off) ──────────
_FACT_ROUTE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"description": "This link is no longer available, or the feature is switched off."},
}
FactKeyPath = Annotated[str, Path(pattern=r"^[a-z]{3,12}_[0-9a-f]{10}$")]


@router.get(
    "/{token}/facts",
    response_model=CaseFacts,
    response_model_exclude_none=True,
    operation_id="listSharedCaseFacts",
    summary="The key facts of a shared case, for a doctor to confirm, correct or mark not sure",
    responses=_FACT_ROUTE_ERRORS,
)
async def list_shared_case_facts(token: TokenPath, service: CaseShareServiceDep) -> CaseFacts:
    facts, overall = await service.facts(token)
    return CaseFacts(facts=[CaseFact.model_validate(f) for f in facts], overall=overall)


@router.put(
    "/{token}/facts/{fact_key}",
    status_code=204,
    operation_id="answerSharedCaseFact",
    summary="A doctor's answer for one fact: confirmed, corrected (with the corrected value) or not sure",
    responses=_FACT_ROUTE_ERRORS
    | {400: {"description": "A correction is missing, or given for another answer."}},
)
async def answer_shared_case_fact(
    token: TokenPath, fact_key: FactKeyPath, body: FactAnswerInput, service: CaseShareServiceDep
) -> Response:
    await service.answer_fact(token, fact_key, body.state, body.correction)
    return Response(status_code=204)


@router.post(
    "/{token}/facts/overall",
    status_code=204,
    operation_id="confirmSharedCaseOverall",
    summary="Looks right overall: every fact not yet answered is marked confirmed",
    responses=_FACT_ROUTE_ERRORS,
)
async def confirm_shared_case_overall(token: TokenPath, service: CaseShareServiceDep) -> Response:
    await service.confirm_overall(token)
    return Response(status_code=204)
