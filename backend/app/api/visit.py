"""Visit Flow v2 routes. The whole contract, with examples, is company/engineering/visit-flow-api.md.

Every route needs a signed-in account and the Visit Flow flag (off by default: 404 while off). A non-member
is answered exactly like a clinic that does not exist: a plain 404. A refusal that the screen must tell
apart carries `error.details.reason` (for example `slot_unavailable`); no new error codes were added."""

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request, Response, status

from app.api.dependencies import VisitServiceDep
from app.auth.dependencies import CurrentUser, CurrentUserDep
from app.auth.roles import allowed
from app.core.errors import AppError
from app.schemas.errors import ErrorCode
from app.schemas.partners import Code
from app.schemas.visit import (
    CONSENT_VERSION,
    AttendanceBody,
    Availability,
    BlockBody,
    BlockItem,
    BlockList,
    BookingCreated,
    BookingHealth,
    BookingHealthItem,
    BookingItem,
    BookingList,
    BookingSettings,
    ClinicBookingItem,
    ClinicBookingList,
    ClinicProfile,
    ClinicSlotItem,
    ClinicSlotList,
    Closures,
    ClosureSet,
    CreateBooking,
    CreateInvite,
    InviteCreated,
    InviteItem,
    InviteList,
    MarkedCount,
    MarkRead,
    MemberItem,
    MemberList,
    MyInvite,
    MyInvites,
    MyRole,
    MyRoles,
    NoteBody,
    NoticeItem,
    NoticeList,
    NoticeParams,
    ProposeBody,
    RescheduleBody,
    RespondToInvite,
    RespondToProposal,
    SetClosure,
    SetRole,
    ShareItem,
    ShareList,
    ShareRevoked,
    SlotItem,
    SlotList,
    UnreadCount,
    VisitStatus,
)
from app.services.case_share import not_ready
from app.services.doctor_brief import DoctorBrief
from app.services.visit import VisitService, parse_instant

router = APIRouter(tags=["visit"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "Not found (also while the Visit Flow flag is off)."}
}
_ROLE: dict[int | str, dict[str, Any]] = {
    403: {"description": "A member whose role may not do this (details.reason)."}
}


def _not_found() -> AppError:
    return AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


def _forbidden(reason: str) -> AppError:
    return AppError(
        ErrorCode.FORBIDDEN, "Your role cannot do that.", status_code=403, details={"reason": reason}
    )


def _iso(value: Any) -> str:
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _opt(body: dict[str, Any], key: str, value: Any, *, convert: Any = None) -> None:
    if value is not None:
        body[key] = convert(value) if convert else value


async def _role(user: CurrentUser, visit: VisitService, partner_id: uuid.UUID) -> str:
    """The caller's role at this clinic, or 404 (nothing confirms that a clinic or its bookings exist)."""
    for row in await visit.roles(user):
        if row["partner_id"] == partner_id:
            return str(row["role"])
    raise _not_found()


async def _need(user: CurrentUser, visit: VisitService, partner_id: uuid.UUID, *roles: str) -> str:
    role = await _role(user, visit, partner_id)
    if role not in roles:
        raise _forbidden("owner_required" if roles == ("owner",) else "role_required")
    return role


# ── slots ───────────────────────────────────────────────────────────────────────────────────────
@router.get(
    "/visit/slots",
    response_model=SlotList,
    response_model_exclude_none=True,
    operation_id="getVisitSlots",
    summary="Bookable clock slots of a clinic, by its code, for the next days (India time; never says how "
    "many are taken)",
    responses=_AUTH | _NOT_FOUND,
)
async def slots(
    user: CurrentUserDep,
    visit: VisitServiceDep,
    code: Annotated[Code, Query()],
    days: Annotated[int, Query(ge=1, le=60)] = 14,
) -> SlotList:
    rows = await visit.slots(user, code, days)
    return SlotList(slots=[SlotItem(start=_iso(r["slot_start"]), end=_iso(r["slot_end"])) for r in rows])


# ── the patient ─────────────────────────────────────────────────────────────────────────────────
@router.post(
    "/visit/bookings",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingCreated,
    response_model_exclude_none=True,
    operation_id="createVisitBooking",
    summary="Ask a clinic for one specific slot (a request: the clinic decides). Consent v2, shares and "
    "details travel with it",
    responses=_AUTH
    | _NOT_FOUND
    | {
        409: {
            "description": "details.reason: slot_unavailable (also when the clinic has blocked this "
            "account), "
            "too_many_pending, too_many_requests, already_requested_here, or the case is not finished."
        },
        422: {
            "description": "details.reason: consent_required, consent_version_outdated, details_invalid, "
            "share_invalid."
        },
    },
)
async def create_booking(body: CreateBooking, user: CurrentUserDep, visit: VisitServiceDep) -> BookingCreated:
    if body.consent_version != CONSENT_VERSION:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "The consent wording has changed. Please read it again.",
            status_code=422,
            details={"reason": "consent_version_outdated", "current": CONSENT_VERSION},
        )
    if (body.case_id is None) != (body.run_id is None):
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Send both the case and its run, or neither.",
            status_code=422,
            details={"reason": "share_invalid"},
        )
    if body.share.brief and body.case_id is None:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Choose a finished case to share, or turn sharing off.",
            status_code=422,
            details={"reason": "share_invalid"},
        )
    if body.share.contact and body.patient.contact is None:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Add a phone number, or turn contact sharing off.",
            status_code=422,
            details={"reason": "details_invalid"},
        )
    case_id = uuid.UUID(body.case_id) if body.case_id else None
    run_id = uuid.UUID(body.run_id) if body.run_id else None
    # The brief the clinic will see is taken NOW from the finished case (the pure `build_doctor_brief`) and
    # stored with the request, so the clinic sees exactly what the patient was shown. Built first: an
    # unfinished case stops here,
    # before any booking exists.
    brief: dict[str, Any] | None = None
    if body.share.brief and case_id is not None and run_id is not None:
        brief = await visit.snapshot_brief(user, case_id, run_id)
    created = await visit.request(
        user,
        code=body.code,
        slot_start=parse_instant(body.slot_start),
        consent_version=body.consent_version,
        share_brief=body.share.brief,
        share_contact=body.share.contact,
        share_days=body.share.days,
        name=body.patient.name,
        age=body.patient.age,
        sex=body.patient.sex,
        booked_for=body.patient.booked_for,
        contact=body.patient.contact,
        case_id=case_id,
        run_id=run_id,
    )
    if created is None:
        raise _not_found()
    if brief is not None:
        try:
            stored = await visit.store_brief(user, created, brief)
        except Exception:  # undo the booking, then re-raise unchanged
            await visit.cancel(user, created)  # never leave a booking whose brief cannot be shown
            raise
        if not stored:
            await visit.cancel(user, created)
            raise not_ready()
    return BookingCreated(id=str(created))


def _mine(r: dict[str, Any]) -> BookingItem:
    body: dict[str, Any] = {
        "id": str(r["id"]),
        "clinic_label": r["clinic_label"],
        "slot_start": _iso(r["slot_start"]),
        "slot_end": _iso(r["slot_end"]),
        "status": r["status"],
        "expires_at": _iso(r["expires_at"]),
        "share_brief": bool(r["share_brief"]),
        "share_contact": bool(r["share_contact"]),
        "share_active": bool(r["share_active"]),
        "created_at": _iso(r["created_at"]),
    }
    _opt(body, "clinic_phone", r["clinic_phone"])
    _opt(body, "requested_start", r["requested_start"], convert=_iso)
    _opt(body, "reply", r["reply_note"])
    _opt(body, "share_expires_at", r["share_expires_at"], convert=_iso)
    _opt(body, "link_id", r["link_id"], convert=str)
    _opt(body, "clinic_code", r.get("clinic_code"))
    _opt(body, "clinic_address", r.get("clinic_address"))
    return BookingItem.model_validate(body)


@router.get(
    "/visit/bookings",
    response_model=BookingList,
    response_model_exclude_none=True,
    operation_id="getMyVisitBookings",
    summary="This account's own bookings (new-style), newest first",
    responses=_AUTH | _NOT_FOUND,
)
async def my_bookings(user: CurrentUserDep, visit: VisitServiceDep) -> BookingList:
    return BookingList(items=[_mine(r) for r in await visit.mine(user)])


@router.post(
    "/visit/bookings/{booking_id}/cancel",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="cancelVisitBooking",
    summary="Cancel your own booking while it is waiting, proposed or confirmed (the clinic is told and "
    "loses access to the brief)",
    responses=_AUTH | _NOT_FOUND,
)
async def cancel_booking(booking_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep) -> Response:
    if not await visit.cancel(user, booking_id):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/visit/bookings/{booking_id}/respond",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="respondToProposedTime",
    summary="Accept or decline the other time the clinic proposed",
    responses=_AUTH | _NOT_FOUND,
)
async def respond(
    booking_id: uuid.UUID, body: RespondToProposal, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    if not await visit.respond(user, booking_id, body.accept):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/visit/bookings/{booking_id}/reschedule",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="rescheduleVisitBooking",
    summary="Change the time of a waiting or confirmed booking at the same clinic. It becomes a new request: "
    "the old time is released and the clinic decides again (the clinic is told)",
    responses=_AUTH
    | _NOT_FOUND
    | {409: {"description": "details.reason slot_unavailable: that time is not free."}},
)
async def reschedule_booking(
    booking_id: uuid.UUID, body: RescheduleBody, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    if not await visit.reschedule(user, booking_id, parse_instant(body.slot_start)):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _share(r: dict[str, Any]) -> ShareItem:
    body: dict[str, Any] = {
        "link_id": str(r["link_id"]),
        "clinic_label": r["clinic_label"],
        "created_at": _iso(r["created_at"]),
        "expires_at": _iso(r["expires_at"]),
        "active": bool(r["active"]),
        "view_count": int(r["view_count"]),
    }
    _opt(body, "booking_id", r["booking_id"], convert=str)
    if r["booking_status"] in {
        "requested",
        "confirmed",
        "declined",
        "proposed_other_time",
        "cancelled_by_patient",
        "cancelled_by_clinic",
        "expired",
        "completed",
        "no_show",
    }:
        body["booking_status"] = r["booking_status"]
    _opt(body, "revoked_at", r["revoked_at"], convert=_iso)
    _opt(body, "last_viewed_at", r["last_viewed_at"], convert=_iso)
    return ShareItem.model_validate(body)


@router.get(
    "/visit/shares",
    response_model=ShareList,
    response_model_exclude_none=True,
    operation_id="getMyClinicShares",
    summary="Every case this account sent to a clinic, with its expiry and whether the clinic opened it",
    responses=_AUTH | _NOT_FOUND,
)
async def my_shares(user: CurrentUserDep, visit: VisitServiceDep) -> ShareList:
    return ShareList(items=[_share(r) for r in await visit.shares(user)])


@router.post(
    "/visit/shares/{link_id}/revoke",
    response_model=ShareRevoked,
    response_model_exclude_none=True,
    operation_id="revokeClinicShare",
    summary="Stop sharing a case with a clinic: the clinic loses access at once and a waiting or upcoming "
    "booking that used it is cancelled",
    responses=_AUTH | _NOT_FOUND,
)
async def revoke_share(link_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep) -> ShareRevoked:
    result = await visit.revoke_share(user, link_id)
    if result is None:
        raise _not_found()
    booking = result["booking_id"]
    body: dict[str, Any] = {"revoked": True, "booking_cancelled": booking is not None}
    _opt(body, "booking_id", booking, convert=str)
    return ShareRevoked.model_validate(body)


# ── notices ─────────────────────────────────────────────────────────────────────────────────────
def deep_link(r: dict[str, Any]) -> str:
    """Where tapping a notice goes (a path in the web app)."""
    kind, target = r["target_kind"], r["target_id"]
    if kind == "clinic_request" and r["partner_id"] is not None:
        return f"/clinic?partner={r['partner_id']}&request={target}"
    if kind == "booking" and target is not None:
        return f"/appointments?booking={target}"
    return "/appointments"


def _notice(r: dict[str, Any]) -> NoticeItem:
    body: dict[str, Any] = {
        "id": str(r["id"]),
        "audience": r["audience"],
        "type": r["type"],
        "title": r["title"],
        "body": r["body"],
        "deep_link": deep_link(r),
        "created_at": _iso(r["created_at"]),
        "read": r["read_at"] is not None,
    }
    _opt(body, "partner_id", r["partner_id"], convert=str)
    params = r.get("params")
    if isinstance(params, dict):
        known = {k: v for k, v in params.items() if k in ("clinic", "at") and isinstance(v, str)}
        if known:
            body["params"] = NoticeParams.model_validate(known)
    return NoticeItem.model_validate(body)


@router.get(
    "/notices",
    response_model=NoticeList,
    response_model_exclude_none=True,
    operation_id="getNotices",
    summary="The in-app inbox: newest first. audience=patient or clinic keeps the two inboxes apart",
    responses=_AUTH | _NOT_FOUND,
)
async def notices(
    user: CurrentUserDep,
    visit: VisitServiceDep,
    audience: Annotated[Literal["patient", "clinic"] | None, Query()] = None,
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    before: Annotated[
        datetime | None, Query(description="Only notices older than this instant (paging).")
    ] = None,
) -> NoticeList:
    rows = await visit.notices(user, audience=audience, unread_only=unread_only, limit=limit, before=before)
    return NoticeList(items=[_notice(r) for r in rows], unread=await visit.unread(user, audience))


@router.get(
    "/notices/unread-count",
    response_model=UnreadCount,
    response_model_exclude_none=True,
    operation_id="getUnreadNoticeCount",
    summary="How many unread notices (for the badge)",
    responses=_AUTH | _NOT_FOUND,
)
async def unread_count(
    user: CurrentUserDep,
    visit: VisitServiceDep,
    audience: Annotated[Literal["patient", "clinic"] | None, Query()] = None,
) -> UnreadCount:
    return UnreadCount(count=await visit.unread(user, audience))


@router.post(
    "/notices/read",
    response_model=MarkedCount,
    response_model_exclude_none=True,
    operation_id="markNoticesRead",
    summary="Mark some of your notices as read",
    responses=_AUTH | _NOT_FOUND,
)
async def mark_read(body: MarkRead, user: CurrentUserDep, visit: VisitServiceDep) -> MarkedCount:
    return MarkedCount(count=await visit.mark_read(user, [uuid.UUID(i) for i in body.ids]))


@router.post(
    "/notices/read-all",
    response_model=MarkedCount,
    response_model_exclude_none=True,
    operation_id="markAllNoticesRead",
    summary="Mark all your notices (of one audience, if given) as read",
    responses=_AUTH | _NOT_FOUND,
)
async def mark_all_read(
    user: CurrentUserDep,
    visit: VisitServiceDep,
    audience: Annotated[Literal["patient", "clinic"] | None, Query()] = None,
) -> MarkedCount:
    return MarkedCount(count=await visit.mark_all_read(user, audience))


# ── the clinic: bookings ────────────────────────────────────────────────────────────────────────
def _clinic_item(r: dict[str, Any]) -> ClinicBookingItem:
    body: dict[str, Any] = {
        "id": str(r["id"]),
        "status": r["status"],
        "slot_start": _iso(r["slot_start"]),
        "slot_end": _iso(r["slot_end"]),
        "is_new_patient": bool(r["is_new_patient"]),
        "expires_at": _iso(r["expires_at"]),
        "created_at": _iso(r["created_at"]),
        "share_brief": bool(r["share_brief"]),
        "share_contact": bool(r["share_contact"]),
        "patient_blocked": bool(r["patient_blocked"]),
    }
    _opt(body, "requested_start", r["requested_start"], convert=_iso)
    _opt(body, "reply", r["reply_note"])
    _opt(body, "answered_at", r["answered_at"], convert=_iso)
    _opt(body, "link_id", r["link_id"], convert=str)
    _opt(body, "patient_name", r["patient_name"])
    _opt(body, "patient_age", r["patient_age"], convert=int)
    _opt(body, "patient_sex", r["patient_sex"])
    _opt(body, "booked_for", r["booked_for"])
    _opt(body, "patient_contact", r["patient_contact"])
    _opt(body, "consent_version", r["consent_version"])
    _opt(body, "share_expires_at", r["share_expires_at"], convert=_iso)
    return ClinicBookingItem.model_validate(body)


@router.get(
    "/clinic/{partner_id}/visit/bookings",
    response_model=ClinicBookingList,
    response_model_exclude_none=True,
    operation_id="getClinicVisitBookings",
    summary="This clinic's bookings: waiting first, then by slot. Filter by status and by slot time "
    "(members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def clinic_bookings(
    partner_id: uuid.UUID,
    user: CurrentUserDep,
    visit: VisitServiceDep,
    booking_status: Annotated[VisitStatus | None, Query(alias="status")] = None,
    since: Annotated[datetime | None, Query(alias="from")] = None,
    until: Annotated[datetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> ClinicBookingList:
    await _role(user, visit, partner_id)
    rows = await visit.clinic_list(
        user, partner_id, status=booking_status, since=since, until=until, limit=limit
    )
    return ClinicBookingList(items=[_clinic_item(r) for r in rows])


@router.get(
    "/clinic/{partner_id}/visit/bookings/{booking_id}/brief",
    response_model=DoctorBrief,
    operation_id="getClinicVisitBrief",
    summary="The one-page brief the patient shared for this booking, exactly as they saw it when they asked "
    "(members only; 404 once the patient revoked, the share ended or the booking ended without a visit)",
    responses=_AUTH | _NOT_FOUND,
)
async def clinic_brief(
    partner_id: uuid.UUID,
    booking_id: uuid.UUID,
    user: CurrentUserDep,
    visit: VisitServiceDep,
    opened: Annotated[bool, Query(alias="open")] = False,
) -> DoctorBrief:
    await _role(user, visit, partner_id)
    snapshot = await visit.clinic_brief(user, partner_id, booking_id, record_view=opened)
    if snapshot is None:
        raise _not_found()
    return DoctorBrief.model_validate(snapshot)


async def _act(done: bool) -> Response:
    if not done:
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/clinic/{partner_id}/visit/bookings/{booking_id}/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="confirmVisitBooking",
    summary="Confirm a waiting request (any member: owner, doctor or staff)",
    responses=_AUTH | _NOT_FOUND,
)
async def confirm(
    partner_id: uuid.UUID,
    booking_id: uuid.UUID,
    user: CurrentUserDep,
    visit: VisitServiceDep,
    body: NoteBody | None = None,
) -> Response:
    await _role(user, visit, partner_id)
    return await _act(
        await visit.decide(user, partner_id, booking_id, "confirm", body.note if body else None)
    )


@router.post(
    "/clinic/{partner_id}/visit/bookings/{booking_id}/decline",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="declineVisitBooking",
    summary="Decline a waiting request. No reason is required (any member)",
    responses=_AUTH | _NOT_FOUND,
)
async def decline(
    partner_id: uuid.UUID,
    booking_id: uuid.UUID,
    user: CurrentUserDep,
    visit: VisitServiceDep,
    body: NoteBody | None = None,
) -> Response:
    await _role(user, visit, partner_id)
    return await _act(
        await visit.decide(user, partner_id, booking_id, "decline", body.note if body else None)
    )


@router.post(
    "/clinic/{partner_id}/visit/bookings/{booking_id}/propose",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="proposeOtherTime",
    summary="Propose another slot for a waiting request. The patient accepts or declines (any member)",
    responses=_AUTH
    | _NOT_FOUND
    | {409: {"description": "details.reason slot_unavailable: not a free slot."}},
)
async def propose(
    partner_id: uuid.UUID,
    booking_id: uuid.UUID,
    body: ProposeBody,
    user: CurrentUserDep,
    visit: VisitServiceDep,
) -> Response:
    await _role(user, visit, partner_id)
    return await _act(
        await visit.propose(user, partner_id, booking_id, parse_instant(body.slot_start), body.note)
    )


@router.post(
    "/clinic/{partner_id}/visit/bookings/{booking_id}/cancel",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="cancelConfirmedVisitBooking",
    summary="Cancel a CONFIRMED booking. The patient is told and the clinic loses access to the brief (any "
    "member)",
    responses=_AUTH | _NOT_FOUND,
)
async def clinic_cancel(
    partner_id: uuid.UUID,
    booking_id: uuid.UUID,
    user: CurrentUserDep,
    visit: VisitServiceDep,
    body: NoteBody | None = None,
) -> Response:
    await _role(user, visit, partner_id)
    return await _act(await visit.clinic_cancel(user, partner_id, booking_id, body.note if body else None))


@router.post(
    "/clinic/{partner_id}/visit/bookings/{booking_id}/attendance",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="markVisitAttendance",
    summary="Mark a confirmed booking came (completed) or did not come (no_show), once its slot has begun "
    "(any member)",
    responses=_AUTH | _NOT_FOUND,
)
async def attendance(
    partner_id: uuid.UUID,
    booking_id: uuid.UUID,
    body: AttendanceBody,
    user: CurrentUserDep,
    visit: VisitServiceDep,
) -> Response:
    await _role(user, visit, partner_id)
    return await _act(await visit.attendance(user, partner_id, booking_id, body.attendance))


@router.post(
    "/clinic/{partner_id}/visit/bookings/{booking_id}/block",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="blockVisitPatient",
    summary="Block (blocked=true) or unblock the patient of this booking from asking this clinic again. "
    "Soft and audited (owner or doctor)",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def block(
    partner_id: uuid.UUID,
    booking_id: uuid.UUID,
    body: BlockBody,
    user: CurrentUserDep,
    visit: VisitServiceDep,
) -> Response:
    await _need(user, visit, partner_id, "owner", "doctor")
    return await _act(await visit.block(user, partner_id, booking_id, body.blocked))


@router.get(
    "/clinic/{partner_id}/visit/blocks",
    response_model=BlockList,
    response_model_exclude_none=True,
    operation_id="getVisitBlocks",
    summary="Patients this clinic has blocked (owner or doctor)",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def blocks(partner_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep) -> BlockList:
    await _need(user, visit, partner_id, "owner", "doctor")
    items = []
    for r in await visit.blocks(user, partner_id):
        body: dict[str, Any] = {"id": str(r["id"]), "blocked_at": _iso(r["blocked_at"])}
        _opt(body, "booking_id", r["booking_id"], convert=str)
        _opt(body, "patient_name", r["patient_name"])
        items.append(BlockItem.model_validate(body))
    return BlockList(items=items)


# ── the clinic: set-up ──────────────────────────────────────────────────────────────────────────
@router.get(
    "/clinic/{partner_id}/visit/slots",
    response_model=ClinicSlotList,
    response_model_exclude_none=True,
    operation_id="getClinicVisitSlots",
    summary="This clinic's own slots with how many are held, to pick a time to propose (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def clinic_slots(
    partner_id: uuid.UUID,
    user: CurrentUserDep,
    visit: VisitServiceDep,
    days: Annotated[int, Query(ge=1, le=60)] = 14,
) -> ClinicSlotList:
    await _role(user, visit, partner_id)
    rows = await visit.clinic_slots(user, partner_id, days)
    return ClinicSlotList(
        slots=[
            ClinicSlotItem(
                start=_iso(r["slot_start"]),
                end=_iso(r["slot_end"]),
                held=int(r["held"]),
                capacity=int(r["capacity"]),
            )
            for r in rows
        ]
    )


@router.get(
    "/clinic/{partner_id}/visit/settings",
    response_model=BookingSettings,
    response_model_exclude_none=True,
    operation_id="getVisitSettings",
    summary="Slot length, capacity, horizon, least notice and answer time (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def get_settings(
    partner_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep
) -> BookingSettings:
    await _role(user, visit, partner_id)
    row = await visit.settings(user, partner_id)
    if row is None:
        raise _not_found()
    return BookingSettings.model_validate({**row, "timezone": "Asia/Kolkata"})


@router.put(
    "/clinic/{partner_id}/visit/settings",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="setVisitSettings",
    summary="Set slot length (10, 15, 20, 30, 45 or 60 minutes), capacity per slot, horizon, least notice "
    "and answer time (owner or doctor)",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def put_settings(
    partner_id: uuid.UUID, body: BookingSettings, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    await _need(user, visit, partner_id, "owner", "doctor")
    values = body.model_dump(exclude={"timezone"})
    return await _act(await visit.set_settings(user, partner_id, values))


@router.get(
    "/clinic/{partner_id}/visit/profile",
    response_model=ClinicProfile,
    response_model_exclude_none=True,
    operation_id="getClinicProfile",
    summary="The clinic's own profile: speciality, address, phone, languages, short description "
    "(members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def get_profile(partner_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep) -> ClinicProfile:
    await _role(user, visit, partner_id)
    row = await visit.profile(user, partner_id)
    if row is None:
        raise _not_found()
    body: dict[str, Any] = {"languages": list(row["languages"] or [])}
    for key in ("speciality", "address", "phone", "description"):
        _opt(body, key, row[key])
    return ClinicProfile.model_validate(body)


@router.put(
    "/clinic/{partner_id}/visit/profile",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="setClinicProfile",
    summary="Replace the clinic's profile (owners only). An omitted field clears it. Patients see the "
    "speciality "
    "and the address; do not type health details",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def put_profile(
    partner_id: uuid.UUID, body: ClinicProfile, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    await _need(user, visit, partner_id, "owner")
    return await _act(await visit.set_profile(user, partner_id, body.model_dump(exclude_none=True)))


@router.get(
    "/clinic/{partner_id}/visit/availability",
    response_model=Availability,
    response_model_exclude_none=True,
    operation_id="getVisitAvailability",
    summary="Weekly windows (India time) in which this clinic takes bookings (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def get_availability(
    partner_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep
) -> Availability:
    await _role(user, visit, partner_id)
    rows = await visit.availability(user, partner_id)
    return Availability.model_validate(
        {
            "windows": [
                {"weekday": int(r["weekday"]), "start": r["start_time"], "end": r["end_time"]} for r in rows
            ]
        }
    )


@router.put(
    "/clinic/{partner_id}/visit/availability",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="setVisitAvailability",
    summary="Replace the weekly windows. An empty list means no bookable slots (owner or doctor)",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def put_availability(
    partner_id: uuid.UUID, body: Availability, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    await _need(user, visit, partner_id, "owner", "doctor")
    return await _act(await visit.set_availability(user, partner_id, [w.model_dump() for w in body.windows]))


@router.get(
    "/clinic/{partner_id}/visit/closures",
    response_model=Closures,
    response_model_exclude_none=True,
    operation_id="getVisitClosures",
    summary="Closed (leave or holiday) days from today on (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def get_closures(partner_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep) -> Closures:
    await _role(user, visit, partner_id)
    return Closures(days=[r["day"].isoformat() for r in await visit.closures(user, partner_id)])


@router.put(
    "/clinic/{partner_id}/visit/closures/{day}",
    response_model=ClosureSet,
    response_model_exclude_none=True,
    operation_id="setVisitClosure",
    summary="Close or reopen one whole day. Existing bookings on it are not cancelled; the count is "
    "returned (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def put_closure(
    partner_id: uuid.UUID, day: date, body: SetClosure, user: CurrentUserDep, visit: VisitServiceDep
) -> ClosureSet:
    await _role(user, visit, partner_id)
    affected = await visit.set_closure(user, partner_id, day, body.closed)
    if affected is None:
        raise _not_found()
    return ClosureSet(affected_bookings=affected)


# ── members, roles, invites ─────────────────────────────────────────────────────────────────────
@router.get(
    "/clinic-roles",
    response_model=MyRoles,
    response_model_exclude_none=True,
    operation_id="getMyClinicRoles",
    summary="This account's role (owner, doctor or staff) at each clinic it belongs to",
    responses=_AUTH | _NOT_FOUND,
)
async def my_roles(user: CurrentUserDep, visit: VisitServiceDep) -> MyRoles:
    return MyRoles(
        roles=[MyRole(partner_id=str(r["partner_id"]), role=r["role"]) for r in await visit.roles(user)]
    )


@router.get(
    "/clinic/{partner_id}/members",
    response_model=MemberList,
    response_model_exclude_none=True,
    operation_id="getClinicMembers",
    summary="The team of this clinic (owner only)",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def members(partner_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep) -> MemberList:
    await _need(user, visit, partner_id, "owner")
    return MemberList(
        members=[
            MemberItem(user_id=str(r["user_id"]), email=r["email"], role=r["role"], is_me=bool(r["is_me"]))
            for r in await visit.members(user, partner_id)
        ]
    )


@router.put(
    "/clinic/{partner_id}/members/{member_id}/role",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="setClinicMemberRole",
    summary="Change a member's role. A clinic keeps at least one owner (owner only)",
    responses=_AUTH | _NOT_FOUND | _ROLE | {409: {"description": "details.reason last_owner."}},
)
async def set_member_role(
    partner_id: uuid.UUID, member_id: uuid.UUID, body: SetRole, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    await _need(user, visit, partner_id, "owner")
    return await _act(await visit.set_role(user, partner_id, member_id, body.role))


@router.delete(
    "/clinic/{partner_id}/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removeClinicMember",
    summary="Remove a member from the clinic. The last owner cannot be removed (owner only)",
    responses=_AUTH | _NOT_FOUND | _ROLE | {409: {"description": "details.reason last_owner."}},
)
async def remove_member(
    partner_id: uuid.UUID, member_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    await _need(user, visit, partner_id, "owner")
    return await _act(await visit.remove_member(user, partner_id, member_id))


@router.post(
    "/clinic/{partner_id}/invites",
    status_code=status.HTTP_201_CREATED,
    response_model=InviteCreated,
    response_model_exclude_none=True,
    operation_id="inviteClinicMember",
    summary="Invite a person by email as owner, doctor or staff. Always pending until they accept; nothing "
    "is emailed from here (owner only)",
    responses=_AUTH | _NOT_FOUND | _ROLE | {409: {"description": "details.reason too_many_members."}},
)
async def invite(
    partner_id: uuid.UUID, body: CreateInvite, user: CurrentUserDep, visit: VisitServiceDep
) -> InviteCreated:
    await _need(user, visit, partner_id, "owner")
    created = await visit.invite(user, partner_id, body.email, body.role)
    if created is None:
        raise _not_found()
    return InviteCreated(id=str(created))


@router.get(
    "/clinic/{partner_id}/invites",
    response_model=InviteList,
    response_model_exclude_none=True,
    operation_id="getClinicInvites",
    summary="Pending invites of this clinic (owner only)",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def invites(partner_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep) -> InviteList:
    await _need(user, visit, partner_id, "owner")
    return InviteList(
        invites=[
            InviteItem(
                id=str(r["id"]),
                email=r["email"],
                role=r["role"],
                created_at=_iso(r["created_at"]),
                expires_at=_iso(r["expires_at"]),
            )
            for r in await visit.invites(user, partner_id)
        ]
    )


@router.delete(
    "/clinic/{partner_id}/invites/{invite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="revokeClinicInvite",
    summary="Withdraw a pending invite (owner only)",
    responses=_AUTH | _NOT_FOUND | _ROLE,
)
async def revoke_invite(
    partner_id: uuid.UUID, invite_id: uuid.UUID, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    await _need(user, visit, partner_id, "owner")
    return await _act(await visit.revoke_invite(user, partner_id, invite_id))


@router.get(
    "/clinic-invites",
    response_model=MyInvites,
    response_model_exclude_none=True,
    operation_id="getMyClinicInvites",
    summary="Invites waiting for this account (matched on its sign-in email)",
    responses=_AUTH | _NOT_FOUND,
)
async def my_invites(user: CurrentUserDep, visit: VisitServiceDep) -> MyInvites:
    return MyInvites(
        invites=[
            MyInvite(
                id=str(r["id"]),
                clinic_label=r["clinic_label"],
                role=r["role"],
                expires_at=_iso(r["expires_at"]),
            )
            for r in await visit.my_invites(user)
        ]
    )


@router.post(
    "/clinic-invites/{invite_id}/respond",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="respondToClinicInvite",
    summary="Accept or decline an invite sent to this account's email",
    responses=_AUTH | _NOT_FOUND,
)
async def respond_invite(
    invite_id: uuid.UUID, body: RespondToInvite, user: CurrentUserDep, visit: VisitServiceDep
) -> Response:
    return await _act(await visit.respond_invite(user, invite_id, body.accept))


# ── the owner (administrator) ───────────────────────────────────────────────────────────────────
@router.get(
    "/admin/visit/booking-health",
    response_model=BookingHealth,
    response_model_exclude_none=True,
    operation_id="adminBookingHealth",
    summary="Per clinic: requests, answered within 24 hours, unanswered, cancelled, expired (counts only; "
    "administrators only)",
    responses={
        404: {
            "description": "Not found (also for anyone who is not an administrator, and while the flag is "
            "off)."
        }
    },
)
async def booking_health(
    request: Request,
    user: CurrentUserDep,
    visit: VisitServiceDep,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
) -> BookingHealth:
    settings = request.app.state.settings
    if not allowed(settings.admin_user_ids, settings.admin_roles, user.user_id, "owner"):
        raise _not_found()
    rows = await visit.admin_booking_health(days)
    return BookingHealth(
        days=days,
        clinics=[
            BookingHealthItem(
                partner_id=str(r["partner_id"]),
                clinic_label=r["clinic_label"],
                requests=int(r["requests"]),
                answered_within_24h=int(r["answered_within_24h"]),
                unanswered=int(r["unanswered"]),
                confirmed=int(r["confirmed"]),
                declined=int(r["declined"]),
                cancelled=int(r["cancelled"]),
                expired=int(r["expired"]),
                completed=int(r["completed"]),
                no_show=int(r["no_show"]),
            )
            for r in rows
        ],
    )
