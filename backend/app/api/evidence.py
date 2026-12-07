"""/cases/{id}/evidence: the evidence shown from the person's own prescription, and their review of it.

Marks seen on the page are observations. Reviewing one never changes a medicine (see
docintel/mark_guard.py). A reviewed PRINTED LINE may, but only through the next analysis
(re-analysis), never by editing the old report."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Header, Request

from app.api.dependencies import DatabaseDep
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.schemas.common import Id
from app.schemas.evidence_review import EvidenceReviewData, ReviewRequest, ReviewResult
from app.services.evidence_review import EvidenceReviewService

router = APIRouter(prefix="/cases/{case_id}/evidence", tags=["evidence"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "No such case, document or item."}}


@router.get(
    "",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=EvidenceReviewData,
    response_model_exclude_none=True,
    operation_id="getEvidenceReview",
    summary="Printed lines and marks seen on the caller's prescription images, with their review state",
    responses=_AUTH | _NOT_FOUND,
)
async def get_evidence(
    case_id: uuid.UUID,
    user: CurrentUserDep,
    database: DatabaseDep,
    request: Request,
    run_id: uuid.UUID | None = None,
) -> EvidenceReviewData:
    del request
    return await EvidenceReviewService(database).get(user, case_id, run_id)


@router.post(
    "/{document_id}/items/{item_id}/review",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=ReviewResult,
    response_model_exclude_none=True,
    operation_id="reviewEvidenceItem",
    summary="Confirm, correct or reject one item (appended to an immutable trail)",
    responses=_AUTH | _NOT_FOUND | {409: {"description": "The item changed since the client last read it."}},
)
async def review_item(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    item_id: Id,
    body: ReviewRequest,
    user: CurrentUserDep,
    database: DatabaseDep,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")
    ] = None,
) -> ReviewResult:
    return await EvidenceReviewService(database).review(
        user, case_id, document_id, item_id, body, idempotency_key
    )
