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
from app.schemas.case_share import SharedCase, SubmitFeedbackInput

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
