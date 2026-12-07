"""/clinic: a clinic's own workspace (its members only) and the patient's "send my case to this clinic".

Every route needs a signed-in account. A non-member is answered exactly like a clinic that does not
exist: a plain 404, so nothing here confirms that a clinic or an inbox is real."""

import uuid
from typing import Annotated, Any, cast

from fastapi import APIRouter, Header, Query, Request, Response, status

from app.api.dependencies import ClinicServiceDep, DatabaseDep
from app.api.profile_scope import PROFILE_HEADER, require_case_in_profile, resolve_active_profile
from app.auth.dependencies import CurrentUser, CurrentUserDep
from app.core.errors import AppError
from app.schemas.case_share import SharedCase
from app.schemas.clinic import (
    ClinicList,
    ClinicLookup,
    ClinicStats,
    ClinicSummary,
    Inbox,
    InboxItem,
    SendToClinic,
)
from app.schemas.errors import ErrorCode
from app.schemas.partners import Code, PartnerKind, SubscriptionStatus
from app.services.clinic import ClinicRow

router = APIRouter(prefix="/clinic", tags=["clinic"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Not found."}}


def _not_found() -> AppError:
    return AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


def _summary(r: ClinicRow) -> ClinicSummary:
    # WireModel rejects an explicit null (ADR 0001): leave unset values out rather than passing None.
    candidates: dict[str, Any] = {
        "subscription_tier": r.subscription_tier,
        "monthly_price_inr": r.monthly_price_inr,
        "trial_ends_at": r.trial_ends_at.isoformat() if r.trial_ends_at else None,
        "trial_days_left": r.trial_days_left,
    }
    optional = {k: v for k, v in candidates.items() if v is not None}
    return ClinicSummary(
        id=str(r.id),
        code=r.code,
        label=r.label,
        kind=cast(PartnerKind, r.kind),
        subscription_status=cast(SubscriptionStatus, r.subscription_status),
        accepting=r.accepting,
        **optional,
    )


async def _require_member(user: CurrentUser, clinics: ClinicServiceDep, partner_id: uuid.UUID) -> None:
    if not any(c.id == partner_id for c in await clinics.my(user)):
        raise _not_found()


@router.get(
    "/me",
    response_model=ClinicList,
    response_model_exclude_none=True,
    operation_id="getMyClinics",
    summary="The clinics this account belongs to (empty for almost everyone)",
    responses=_AUTH,
)
async def my_clinics(user: CurrentUserDep, clinics: ClinicServiceDep) -> ClinicList:
    return ClinicList(clinics=[_summary(r) for r in await clinics.my(user)])


@router.get(
    "/lookup",
    response_model=ClinicLookup,
    response_model_exclude_none=True,
    operation_id="lookupClinic",
    summary="The name of a clinic, from the code on its QR sign (only while it is taking cases)",
    responses=_AUTH | _NOT_FOUND,
)
async def lookup(
    user: CurrentUserDep, clinics: ClinicServiceDep, code: Annotated[Code, Query()]
) -> ClinicLookup:
    row = await clinics.lookup(user, code)
    if row is None:
        raise _not_found()
    body: dict[str, Any] = {"label": row.label, "kind": row.kind}
    if row.city is not None:
        body["city"] = row.city
    return ClinicLookup.model_validate(body)


@router.post(
    "/send",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="sendCaseToClinic",
    summary="Send one of your own finished cases to a clinic, by its QR code",
    responses=_AUTH | _NOT_FOUND | {409: {"description": "The case is not finished, or has no report yet."}},
)
async def send(
    body: SendToClinic,
    request: Request,
    user: CurrentUserDep,
    clinics: ClinicServiceDep,
    database: DatabaseDep,
    x_profile_id: Annotated[str | None, Header(alias=PROFILE_HEADER)] = None,
) -> Response:
    case_id, run_id = uuid.UUID(body.case_id), uuid.UUID(body.run_id)
    profile = await resolve_active_profile(request, user, database, x_profile_id)
    await require_case_in_profile(database, user, case_id, profile)
    if not await clinics.send_case(user, body.code, case_id, run_id, body.label):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{partner_id}/stats",
    response_model=ClinicStats,
    operation_id="getClinicStats",
    summary="A clinic's own numbers for the last 30 days (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def stats(partner_id: uuid.UUID, user: CurrentUserDep, clinics: ClinicServiceDep) -> ClinicStats:
    row = await clinics.stats(user, partner_id)
    if row is None:
        raise _not_found()
    return ClinicStats(
        received=row.received,
        opened=row.opened,
        estimated_minutes_saved=row.estimated_minutes_saved,
        nearby_viewed=row.nearby_viewed,
        nearby_called=row.nearby_called,
        nearby_directions=row.nearby_directions,
        nearby_booked=row.nearby_booked,
    )


@router.get(
    "/{partner_id}/inbox",
    response_model=Inbox,
    response_model_exclude_none=True,
    operation_id="getClinicInbox",
    summary="Cases patients have sent to this clinic, newest first (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def inbox(partner_id: uuid.UUID, user: CurrentUserDep, clinics: ClinicServiceDep) -> Inbox:
    await _require_member(user, clinics, partner_id)
    items: list[InboxItem] = []
    for r in await clinics.inbox(user, partner_id):
        body: dict[str, Any] = {"id": str(r.id), "received_at": r.received_at.isoformat(), "opened": r.opened}
        if r.last_opened_at is not None:
            body["last_opened_at"] = r.last_opened_at.isoformat()
        if r.patient_label is not None:
            body["patient_label"] = r.patient_label
        items.append(InboxItem.model_validate(body))
    return Inbox(items=items)


@router.get(
    "/{partner_id}/inbox/{link_id}",
    response_model=SharedCase,
    operation_id="openClinicInboxCase",
    summary="Open one case a patient sent to this clinic (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def open_case(
    partner_id: uuid.UUID, link_id: uuid.UUID, user: CurrentUserDep, clinics: ClinicServiceDep
) -> SharedCase:
    report = await clinics.open_case(user, partner_id, link_id)
    if report is None:
        raise _not_found()
    return SharedCase(case_report=report)
