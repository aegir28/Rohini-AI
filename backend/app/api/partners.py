"""/partners: an account checks and redeems a partner code (once, ever); /admin/partners: administrators
create, switch off, and list partner codes with their redemption counts."""

import uuid
from typing import Any

from fastapi import APIRouter, Request

from app.api.dependencies import PartnerServiceDep
from app.auth.dependencies import CurrentUserDep
from app.auth.roles import allowed
from app.core.errors import AppError
from app.schemas.errors import ErrorCode
from app.schemas.partners import (
    AdminPartnerCreate,
    AdminPartnerList,
    AdminPartnerOut,
    AdminPartnerSetActive,
    CodeChecked,
    CodeRedeemed,
    PartnerOffer,
    RedeemCode,
)

router = APIRouter(tags=["partners"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}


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


@router.post(
    "/admin/partners",
    response_model=AdminPartnerOut,
    status_code=201,
    operation_id="adminCreatePartner",
    summary="Create a partner code (administrators only)",
    responses={
        404: {"description": "Not found (also for anyone who is not an administrator)."},
        409: {"description": "That code is already taken."},
    },
)
async def admin_create(
    body: AdminPartnerCreate, request: Request, user: CurrentUserDep, partners: PartnerServiceDep
) -> AdminPartnerOut:
    _admin(request, user)
    row = await partners.admin_create(body.code, body.label, body.bonus_credits, user.user_id)
    return AdminPartnerOut(
        id=row.id,
        code=row.code,
        label=row.label,
        bonus_credits=row.bonus_credits,
        active=row.active,
        created_at=row.created_at.isoformat(),
        redemptions=row.redemptions,
    )


@router.get(
    "/admin/partners",
    response_model=AdminPartnerList,
    operation_id="adminListPartners",
    summary="Every partner code with its redemption count (administrators only; no owner is ever named)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_list(request: Request, user: CurrentUserDep, partners: PartnerServiceDep) -> AdminPartnerList:
    _admin(request, user)
    rows = await partners.admin_list()
    return AdminPartnerList(
        partners=[
            AdminPartnerOut(
                id=r.id,
                code=r.code,
                label=r.label,
                bonus_credits=r.bonus_credits,
                active=r.active,
                created_at=r.created_at.isoformat(),
                redemptions=r.redemptions,
            )
            for r in rows
        ]
    )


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
