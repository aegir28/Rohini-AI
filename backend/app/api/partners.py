"""/partners: an account checks and redeems a partner code (once, ever), and finds nearby tied-up care.
/admin/partners: administrators create, price, and list partner accounts. A partner pays a flat monthly
subscription for the AI pre-triage tools (never a per-patient fee — see migration 20261119000001)."""

import uuid
from datetime import datetime
from typing import Annotated, Any, cast

from fastapi import APIRouter, Query, Request, Response

from app.api.dependencies import AppointmentServiceDep, PartnerServiceDep
from app.auth.dependencies import CurrentUserDep
from app.auth.roles import allowed
from app.core.errors import AppError
from app.schemas.appointments import (
    AdminApplicationList,
    AdminApplicationOut,
    AdminDecideApplication,
    AdminDecided,
    AdminSetLocation,
)
from app.schemas.clinic import AdminAddMember
from app.schemas.errors import ErrorCode
from app.schemas.partners import (
    AdminPartnerCreate,
    AdminPartnerLeadCounts,
    AdminPartnerLeadsSummary,
    AdminPartnerList,
    AdminPartnerOut,
    AdminPartnerSetActive,
    AdminPartnerSetLimits,
    AdminPartnerSetSubscription,
    AdminSetPhoneVerified,
    CodeChecked,
    CodeRedeemed,
    NearbyPartner,
    NearbyPartners,
    PartnerKind,
    PartnerOffer,
    RecordLead,
    RedeemCode,
    ReportPartner,
    SubscriptionStatus,
)
from app.services.partners import NearbyRow

router = APIRouter(tags=["partners"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}


def _nearby_out(r: NearbyRow, profile: dict[str, Any] | None = None) -> NearbyPartner:
    # WireModel rejects an explicit null for a declared field (ADR 0001): build the dict with only the keys
    # this row actually has, rather than passing `city=None` etc. straight through.
    candidates = {"city": r.city, "specialty": r.specialty, "phone": r.phone, "booking_url": r.booking_url}
    if profile is not None:
        # The clinic's own profile wins over the registration value when it has filled it in.
        candidates["specialty"] = profile.get("speciality") or r.specialty
        candidates["address"] = profile.get("address")
    optional = {k: v for k, v in candidates.items() if v is not None}
    return NearbyPartner(
        id=r.id,
        code=r.code,
        label=r.label,
        kind=cast(PartnerKind, r.kind),
        distance_km=r.distance_km,
        **optional,
    )


def _partner_out(r: Any) -> AdminPartnerOut:
    # WireModel rejects an explicit null for a declared field (ADR 0001): a trial has no price yet.
    candidates = {
        "subscription_tier": r.subscription_tier,
        "monthly_price_inr": r.monthly_price_inr,
        "trial_ends_at": r.trial_ends_at.isoformat() if r.trial_ends_at else None,
    }
    optional = {k: v for k, v in candidates.items() if v is not None}
    return AdminPartnerOut(
        id=r.id,
        code=r.code,
        label=r.label,
        bonus_credits=r.bonus_credits,
        active=r.active,
        created_at=r.created_at.isoformat(),
        redemptions=r.redemptions,
        subscription_status=cast(SubscriptionStatus, r.subscription_status),
        featured=r.featured,
        hidden=r.hidden,
        phone_verified=r.phone_verified,
        recent_reports=r.recent_reports,
        **optional,
    )


def _admin(request: Request, user: Any) -> None:
    if not allowed(
        request.app.state.settings.admin_user_ids,
        request.app.state.settings.admin_roles,
        user.user_id,
        "owner",
    ):
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


@router.post(
    "/partners/check",
    response_model=CodeChecked,
    response_model_exclude_none=True,
    operation_id="checkPartnerCode",
    summary="What a partner code would give, without redeeming it (no oracle for an invalid code)",
    responses=_AUTH,
)
async def check(body: RedeemCode, user: CurrentUserDep, partners: PartnerServiceDep) -> CodeChecked:
    offer = await partners.check(user.user_id, body.code)
    if offer is None:
        return CodeChecked()
    return CodeChecked(offer=PartnerOffer(label=offer.label, bonus_credits=offer.bonus_credits))


@router.post(
    "/partners/redeem",
    response_model=CodeRedeemed,
    operation_id="redeemPartnerCode",
    summary="Redeem a partner code (once per account, ever)",
    responses=_AUTH
    | {
        404: {"description": "The code is not valid."},
        409: {"description": "A partner code has already been used on this account."},
    },
)
async def redeem(body: RedeemCode, user: CurrentUserDep, partners: PartnerServiceDep) -> CodeRedeemed:
    result = await partners.redeem(user.user_id, body.code)
    return CodeRedeemed(label=result.label, bonus_credits=result.bonus_credits, balance=result.balance)


@router.get(
    "/partners/nearby",
    response_model=NearbyPartners,
    operation_id="getNearbyPartners",
    summary="Tied-up hospitals, clinics, labs and doctors near a point, nearest first (distance only, never "
    "paid ranking)",
    responses=_AUTH,
)
async def nearby(
    user: CurrentUserDep,
    partners: PartnerServiceDep,
    request: Request,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    radius_km: Annotated[float, Query(ge=1, le=200)] = 25,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> NearbyPartners:
    del user  # signed-in only to keep this on the same rate-limit and audit posture as the rest of the app
    rows = await partners.nearby(lat, lng, radius_km, limit)
    profiles: dict[uuid.UUID, dict[str, Any]] = {}
    if request.app.state.settings.visit_flow_enabled:
        # Speciality and address come from migration 20261127000005: read only while Visit Flow is on.
        profiles = await partners.profiles_public([r.id for r in rows])
    return NearbyPartners(partners=[_nearby_out(r, profiles.get(r.id)) for r in rows])


@router.post(
    "/partners/{partner_id}/lead",
    status_code=204,
    operation_id="recordPartnerLead",
    summary="Record a tap on a partner's card (call, directions, booking) — ROI evidence, never a bill",
    responses=_AUTH,
)
async def lead(
    partner_id: uuid.UUID, body: RecordLead, user: CurrentUserDep, partners: PartnerServiceDep
) -> None:
    await partners.record_lead(user.user_id, partner_id, body.action)


@router.post(
    "/partners/{partner_id}/report",
    status_code=204,
    operation_id="reportPartner",
    summary="Report a listing (no answer, wrong details, closed). Three accounts hide it until it is checked",
    responses=_AUTH,
)
async def report(
    partner_id: uuid.UUID, body: ReportPartner, user: CurrentUserDep, partners: PartnerServiceDep
) -> None:
    await partners.record_report(user.user_id, partner_id, body.reason)


@router.post(
    "/admin/partners",
    response_model=AdminPartnerOut,
    response_model_exclude_none=True,
    status_code=201,
    operation_id="adminCreatePartner",
    summary="Open a partner account on a free trial (administrators only) — never billed, never featured yet",
    responses={
        404: {"description": "Not found (also for anyone who is not an administrator)."},
        409: {"description": "That code is already taken."},
    },
)
async def admin_create(
    body: AdminPartnerCreate, request: Request, user: CurrentUserDep, partners: PartnerServiceDep
) -> AdminPartnerOut:
    _admin(request, user)
    row = await partners.admin_create(
        body.code,
        body.label,
        body.bonus_credits,
        user.user_id,
        kind=body.kind,
        city=body.city,
        lat=body.lat,
        lng=body.lng,
        specialty=body.specialty,
        phone=body.phone,
        booking_url=body.booking_url,
        subscription_tier=body.subscription_tier,
        trial_days=body.trial_days,
    )
    return _partner_out(row)


@router.get(
    "/admin/partners",
    response_model=AdminPartnerList,
    response_model_exclude_none=True,
    operation_id="adminListPartners",
    summary="Every partner account with its subscription and redemption count (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_list(request: Request, user: CurrentUserDep, partners: PartnerServiceDep) -> AdminPartnerList:
    _admin(request, user)
    rows = await partners.admin_list()
    return AdminPartnerList(partners=[_partner_out(r) for r in rows])


@router.put(
    "/admin/partners/{partner_id}/active",
    response_model=AdminPartnerSetActive,
    operation_id="adminSetPartnerActive",
    summary="Switch a partner code on or off (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_set_active(
    partner_id: uuid.UUID,
    body: AdminPartnerSetActive,
    request: Request,
    user: CurrentUserDep,
    partners: PartnerServiceDep,
) -> AdminPartnerSetActive:
    _admin(request, user)
    active = await partners.admin_set_active(partner_id, body.active)
    return AdminPartnerSetActive(active=active)


@router.put(
    "/admin/partners/{partner_id}/limits",
    status_code=204,
    operation_id="adminSetPartnerLimits",
    summary="Cap how many accounts may redeem a code and when it expires (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_set_limits(
    partner_id: uuid.UUID,
    body: AdminPartnerSetLimits,
    request: Request,
    user: CurrentUserDep,
    partners: PartnerServiceDep,
) -> Response:
    _admin(request, user)
    expires = None
    if body.expires_at is not None:
        try:
            expires = datetime.fromisoformat(body.expires_at.replace("Z", "+00:00"))
        except ValueError:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Not a valid date and time.", status_code=422
            ) from None
    await partners.admin_set_limits(partner_id, body.max_redemptions, expires)
    return Response(status_code=204)


@router.delete(
    "/admin/partners/{partner_id}/reports",
    status_code=204,
    operation_id="adminClearPartnerReports",
    summary="Clear a partner's reports and show it in nearby care again (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_clear_reports(
    partner_id: uuid.UUID, request: Request, user: CurrentUserDep, partners: PartnerServiceDep
) -> Response:
    _admin(request, user)
    await partners.admin_clear_reports(partner_id)
    return Response(status_code=204)


@router.put(
    "/admin/partners/{partner_id}/phone-verified",
    status_code=204,
    operation_id="adminSetPartnerPhoneVerified",
    summary="Confirm that a partner's phone number answers (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_set_phone_verified(
    partner_id: uuid.UUID,
    body: AdminSetPhoneVerified,
    request: Request,
    user: CurrentUserDep,
    partners: PartnerServiceDep,
) -> Response:
    _admin(request, user)
    await partners.admin_set_phone_verified(partner_id, body.verified)
    return Response(status_code=204)


@router.put(
    "/admin/partners/{partner_id}/members",
    status_code=204,
    operation_id="adminAddPartnerMember",
    summary="Give an existing account access to a partner's clinic workspace, by email (administrators only)",
    responses={404: {"description": "Not found (no such account or partner, or not an administrator)."}},
)
async def admin_add_member(
    partner_id: uuid.UUID,
    body: AdminAddMember,
    request: Request,
    user: CurrentUserDep,
    partners: PartnerServiceDep,
) -> Response:
    _admin(request, user)
    await partners.admin_add_member(partner_id, body.email)
    return Response(status_code=204)


@router.put(
    "/admin/partners/{partner_id}/subscription",
    response_model=AdminPartnerSetSubscription,
    operation_id="adminSetPartnerSubscription",
    summary="Move a partner onto (or off) a paid tier (administrators only) — flat fee, never per patient",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_set_subscription(
    partner_id: uuid.UUID,
    body: AdminPartnerSetSubscription,
    request: Request,
    user: CurrentUserDep,
    partners: PartnerServiceDep,
) -> AdminPartnerSetSubscription:
    _admin(request, user)
    await partners.admin_set_subscription(
        partner_id, body.subscription_tier, body.monthly_price_inr, body.subscription_status
    )
    return body


@router.get(
    "/admin/partners/leads",
    response_model=AdminPartnerLeadsSummary,
    response_model_exclude_none=True,
    operation_id="adminPartnerLeadsSummary",
    summary="Usage counts by partner and action — the ROI dashboard, not a bill (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_leads_summary(
    request: Request, user: CurrentUserDep, partners: PartnerServiceDep
) -> AdminPartnerLeadsSummary:
    _admin(request, user)
    rows = await partners.admin_leads_summary()
    leads = []
    for r in rows:
        candidates: dict[str, Any] = {
            "subscription_tier": r.subscription_tier,
            "monthly_price_inr": r.monthly_price_inr,
        }
        optional = {k: v for k, v in candidates.items() if v is not None}
        leads.append(
            AdminPartnerLeadCounts(
                partner_id=r.partner_id,
                code=r.code,
                label=r.label,
                featured=r.featured,
                subscription_status=cast(SubscriptionStatus, r.subscription_status),
                viewed=r.viewed,
                called=r.called,
                directions=r.directions,
                booked=r.booked,
                **optional,
            )
        )
    return AdminPartnerLeadsSummary(leads=leads)


# ── applications to register a clinic (administrators only) ─────────────────────────────────────
@router.get(
    "/admin/applications",
    response_model=AdminApplicationList,
    response_model_exclude_none=True,
    operation_id="adminListClinicApplications",
    summary="Applications to register a clinic or doctor, waiting ones first (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_applications(
    request: Request, user: CurrentUserDep, appointments: AppointmentServiceDep
) -> AdminApplicationList:
    _admin(request, user)
    items: list[AdminApplicationOut] = []
    for r in await appointments.admin_applications():
        body: dict[str, Any] = {
            "id": str(r["id"]),
            "label": r["label"],
            "kind": r["kind"],
            "city": r["city"],
            "phone": r["phone"],
            "status": r["status"],
            "created_at": r["created_at"].isoformat(),
        }
        if r.get("registration_no"):
            body["registration_no"] = r["registration_no"]
        if r.get("applicant_email"):
            body["applicant_email"] = r["applicant_email"]
        items.append(AdminApplicationOut.model_validate(body))
    return AdminApplicationList(applications=items)


@router.post(
    "/admin/applications/{application_id}/decision",
    response_model=AdminDecided,
    response_model_exclude_none=True,
    operation_id="adminDecideClinicApplication",
    summary="Approve (one-time 30-day trial) or reject an application (administrators only)",
    responses={404: {"description": "Not found, already decided, or not an administrator."}},
)
async def admin_decide(
    application_id: uuid.UUID,
    body: AdminDecideApplication,
    request: Request,
    user: CurrentUserDep,
    appointments: AppointmentServiceDep,
) -> AdminDecided:
    _admin(request, user)
    if (body.lat is None) != (body.lng is None):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Give both latitude and longitude, or neither.", status_code=422
        )
    partner = await appointments.admin_decide(
        application_id,
        approve=body.approve,
        code=body.code.upper() if body.code else None,
        lat=body.lat,
        lng=body.lng,
        phone_verified=body.phone_verified,
    )
    return AdminDecided(partner_id=str(partner)) if partner is not None else AdminDecided()


@router.put(
    "/admin/partners/{partner_id}/location",
    status_code=204,
    operation_id="adminSetPartnerLocation",
    summary="Place a partner on the map; no location means not shown in nearby care (administrators only)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_set_location(
    partner_id: uuid.UUID,
    body: AdminSetLocation,
    request: Request,
    user: CurrentUserDep,
    appointments: AppointmentServiceDep,
) -> Response:
    _admin(request, user)
    await appointments.admin_set_location(partner_id, body.lat, body.lng)
    return Response(status_code=204)
