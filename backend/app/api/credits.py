"""/credits: a person's credits and buying more; the payment provider's webhook; the administrators' tools.

Credits are written only by the server (never by a client). A payment counts only through a verified
signature."""

from typing import Annotated, Any

from fastapi import APIRouter, Header, Request, Response

from app.api.dependencies import CreditServiceDep
from app.auth.dependencies import CurrentUserDep
from app.auth.roles import allowed
from app.core.errors import AppError
from app.schemas.credits import (
    AdminBalance,
    AdminGrant,
    ConfirmPayment,
    ConfirmPlayPurchase,
    CreditsSummary,
    NewOrder,
    OrderOut,
    Paid,
    PlayConfirmed,
    SignupCredits,
    VoidedCheck,
)
from app.schemas.errors import ErrorCode

router = APIRouter(tags=["credits"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}


@router.get(
    "/credits",
    response_model=CreditsSummary,
    response_model_exclude_none=True,
    operation_id="getCredits",
    summary="The caller's credits, the price of one, and whether buying is available",
    responses=_AUTH,
)
async def get_credits(user: CurrentUserDep, credits: CreditServiceDep) -> CreditsSummary:
    return await credits.summary(user)


@router.post(
    "/credits/orders",
    response_model=OrderOut,
    response_model_exclude_none=True,
    status_code=201,
    operation_id="createCreditOrder",
    summary="Start buying a credit pack (returns what Razorpay Checkout needs)",
    responses=_AUTH | {503: {"description": "Payments are not available."}},
)
async def create_order(body: NewOrder, user: CurrentUserDep, credits: CreditServiceDep) -> OrderOut:
    return await credits.create_order(user, body)


@router.post(
    "/credits/confirm",
    response_model=Paid,
    response_model_exclude_none=True,
    operation_id="confirmCreditPayment",
    summary="Confirm a payment after Checkout (the signature is verified; credits are added once)",
    responses=_AUTH | {400: {"description": "The payment could not be confirmed."}},
)
async def confirm(body: ConfirmPayment, user: CurrentUserDep, credits: CreditServiceDep) -> Paid:
    return await credits.confirm(user, body)


@router.post(
    "/credits/play/confirm",
    response_model=PlayConfirmed,
    operation_id="confirmPlayPurchase",
    summary="Confirm a Google Play purchase (Google is asked; reports are added once per purchase)",
    responses=_AUTH
    | {400: {"description": "The purchase could not be confirmed."}, 503: {"description": "Not available."}},
)
async def confirm_play(
    body: ConfirmPlayPurchase, user: CurrentUserDep, credits: CreditServiceDep
) -> PlayConfirmed:
    return await credits.play_confirm(user, body)


@router.post(
    "/payments/google-play/voided-check",
    response_model=VoidedCheck,
    operation_id="googlePlayVoidedCheck",
    summary="Scheduled check of Google's voided purchases (shared secret in X-Rohini-Cron-Token; no login)",
    responses={404: {"description": "Not found (wrong secret)."}, 503: {"description": "Not available."}},
)
async def play_voided_check(
    credits: CreditServiceDep,
    token: Annotated[str | None, Header(alias="X-Rohini-Cron-Token")] = None,
) -> VoidedCheck:
    return await credits.play_check_voided(token)


@router.post(
    "/payments/razorpay/webhook",
    status_code=200,
    operation_id="razorpayWebhook",
    summary="Razorpay's payment notice (signed; no login)",
    responses={400: {"description": "Bad signature."}},
)
async def razorpay_webhook(
    request: Request,
    credits: CreditServiceDep,
    signature: Annotated[str | None, Header(alias="X-Razorpay-Signature")] = None,
    event_id: Annotated[str | None, Header(alias="X-Razorpay-Event-Id")] = None,
) -> Response:
    ok = await credits.webhook(await request.body(), signature, event_id)
    if not ok:
        raise AppError(ErrorCode.BAD_REQUEST, "Bad request.", status_code=400)
    return Response(status_code=200)


def _admin(request: Request, user: Any) -> None:
    if not allowed(
        request.app.state.settings.admin_user_ids,
        request.app.state.settings.admin_roles,
        user.user_id,
        "owner",
    ):
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


@router.post(
    "/admin/credits/grant",
    response_model=AdminBalance,
    operation_id="adminGrantCredits",
    summary="Add or remove credits for one account (administrators only; once per reference)",
    responses={404: {"description": "Not found (also for anyone who is not an administrator)."}},
)
async def admin_grant(
    body: AdminGrant, request: Request, user: CurrentUserDep, credits: CreditServiceDep
) -> AdminBalance:
    _admin(request, user)
    if body.credits == 0:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Credits cannot be zero.", status_code=422)
    return AdminBalance(
        balance=await credits.admin_grant(body.account_id, body.credits, body.note, body.reference)
    )


@router.get(
    "/admin/credits/settings",
    response_model=SignupCredits,
    operation_id="adminGetCreditSettings",
    summary="How many credits a new account gets (administrators only)",
    responses={404: {"description": "Not found."}},
)
async def admin_get_settings(
    request: Request, user: CurrentUserDep, credits: CreditServiceDep
) -> SignupCredits:
    _admin(request, user)
    return SignupCredits(signup_credits=await credits.signup_credits())


@router.put(
    "/admin/credits/settings",
    response_model=SignupCredits,
    operation_id="adminSetCreditSettings",
    summary="Change how many credits a new account gets (administrators only; existing ones unchanged)",
    responses={404: {"description": "Not found."}},
)
async def admin_set_settings(
    body: SignupCredits, request: Request, user: CurrentUserDep, credits: CreditServiceDep
) -> SignupCredits:
    _admin(request, user)
    return SignupCredits(signup_credits=await credits.set_signup_credits(body.signup_credits))
