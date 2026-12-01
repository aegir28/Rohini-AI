"""/cases/{case_id}/share-links: the owner manages their own doctor share links and reads any feedback left on
them. See docs/adr/0005-database-user-context.md (`case_share.public`) and the public /shared router."""

import uuid
from typing import Any

from fastapi import APIRouter, Response, status

from app.api.dependencies import CaseShareServiceDep
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.schemas.case_share import (
    CreatedShareLink,
    CreateShareLinkInput,
    FactReviewSummary,
    ShareLinkFeedback,
    ShareLinkSummary,
)
from app.schemas.errors import ErrorCode
from app.services.case_share import LinkRow

router = APIRouter(prefix="/cases/{case_id}/share-links", tags=["case-share"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}


def _summary(row: LinkRow, case_id: uuid.UUID) -> ShareLinkSummary | None:
    if row.case_id != case_id:
        return None
    # A `WireModel` rejects an explicit null for an optional field (ADR 0001): absent means omitted, so
    # `note`, `revoked_at`, `max_views` and `last_viewed_at` are left out of the dict entirely when unset.
    body: dict[str, Any] = {
        "id": str(row.id),
        "case_id": str(row.case_id),
        "run_id": str(row.run_id),
        "created_at": row.created_at.isoformat(),
        "expires_at": row.expires_at.isoformat(),
        "view_count": row.view_count,
        "status": row.status,
    }
    optional = {
        "note": row.note,
        "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        "max_views": row.max_views,
        "last_viewed_at": row.last_viewed_at.isoformat() if row.last_viewed_at else None,
    }
    body.update({k: v for k, v in optional.items() if v is not None})
    return ShareLinkSummary.model_validate(body)


@router.post(
    "",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=CreatedShareLink,
    status_code=status.HTTP_201_CREATED,
    operation_id="createCaseShareLink",
    summary="Make a no-login link a doctor can open (the token is shown once, here, and never again)",
    responses=_AUTH | {409: {"description": "The run is not finished, or has no report yet."}},
)
async def create_share_link(
    case_id: uuid.UUID, body: CreateShareLinkInput, user: CurrentUserDep, service: CaseShareServiceDep
) -> CreatedShareLink:
    link_id, token, expires_at = await service.create(
        user, case_id, uuid.UUID(body.run_id), body.hours, body.max_views, body.note
    )
    return CreatedShareLink(id=str(link_id), token=token, expires_at=expires_at.isoformat())


@router.get(
    "",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=list[ShareLinkSummary],
    response_model_exclude_none=True,
    operation_id="listCaseShareLinks",
    summary="The links made for this case (never the token again)",
    responses=_AUTH,
)
async def list_share_links(
    case_id: uuid.UUID, user: CurrentUserDep, service: CaseShareServiceDep
) -> list[ShareLinkSummary]:
    rows = await service.list(user)
    return [s for r in rows if (s := _summary(r, case_id)) is not None]


@router.delete(
    "/{link_id}",
    dependencies=PROFILE_SCOPED_CASE,
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="revokeCaseShareLink",
    summary="Revoke a link (it stops working at once; already-left feedback is kept)",
    responses=_AUTH,
)
async def revoke_share_link(
    case_id: uuid.UUID, link_id: uuid.UUID, user: CurrentUserDep, service: CaseShareServiceDep
) -> Response:
    del case_id  # revoke is scoped by ownership alone; the path segment is for REST tidiness only
    await service.revoke(user, link_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/feedback",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=list[ShareLinkFeedback],
    response_model_exclude_none=True,
    operation_id="listCaseShareFeedback",
    summary="Ratings doctors have left on this case's links (anonymous; at most one per link)",
    responses=_AUTH,
)
async def list_share_feedback(
    case_id: uuid.UUID, user: CurrentUserDep, service: CaseShareServiceDep
) -> list[ShareLinkFeedback]:
    rows = await service.feedback(user)
    out = []
    for r in rows:
        if r.case_id != case_id:
            continue
        body: dict[str, Any] = {
            "link_id": str(r.link_id),
            "case_id": str(r.case_id),
            "rating": r.rating,
            "created_at": r.created_at.isoformat(),
        }
        if r.note is not None:
            body["note"] = r.note
        out.append(ShareLinkFeedback.model_validate(body))
    return out


@router.get(
    "/fact-review",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=FactReviewSummary,
    response_model_exclude_none=True,
    operation_id="getCaseFactReview",
    summary="What a doctor confirmed or corrected on this case's key facts (404 if none, or feature off)",
    responses=_AUTH | {404: {"description": "No doctor review yet, or the feature is switched off."}},
)
async def get_case_fact_review(
    case_id: uuid.UUID, user: CurrentUserDep, service: CaseShareServiceDep
) -> FactReviewSummary:
    summary = await service.owner_review(user, case_id)
    if summary is None:
        raise AppError(ErrorCode.NOT_FOUND, "No doctor review yet.", status_code=404)
    return FactReviewSummary.model_validate({**summary, "reviewed_at": summary["reviewed_at"].isoformat()})
