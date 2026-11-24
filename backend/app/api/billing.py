"""Clinic subscription billing.

Owner (administrators only; anyone else gets a plain 404): settings, manual invoices and the CA's CSV,
recording a bank/UPI
payment or refund, and the lapse sweep. A clinic's own members: their plan and a report of their Google
Play purchase. Google
Play's real-time notices arrive at /payments/google-play/clinic-rtdn (shared secret on the URL, never
trusted for content).
The paying path is Google Play; the invoice routes are the documented fallback. No card data is ever
handled here."""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import PlainTextResponse

from app.api.dependencies import BillingServiceDep
from app.auth.dependencies import CurrentUserDep
from app.auth.roles import allowed
from app.billing.service import Settings, clinic_account_hash
from app.core.errors import AppError
from app.schemas.billing import (
    BillingSettings,
    BillingSettingsOut,
    ClinicBilling,
    InvoiceList,
    InvoiceOut,
    MarkPaid,
    NewInvoice,
    PlayConfirm,
    PlayConfirmed,
    RefundInvoice,
    SweepResult,
)
from app.schemas.errors import ErrorCode

router = APIRouter(tags=["billing"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Not found."}}
_ADMIN_404: dict[int | str, dict[str, Any]] = {
    404: {"description": "Not found (also for anyone who is not an administrator)."}
}


def _admin(request: Request, user: Any) -> None:
    if not allowed(
        request.app.state.settings.admin_user_ids,
        request.app.state.settings.admin_roles,
        user.user_id,
        "owner",
    ):
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


def _settings_out(s: Settings, play_available: bool) -> BillingSettingsOut:
    return BillingSettingsOut(
        default_monthly_price_inr=s.default_monthly_price_inr,
        gst_rate_bp=s.gst_rate_bp,
        sac_code=s.sac_code,
        invoice_prefix=s.invoice_prefix,
        grace_days=s.grace_days,
        tax_confirmed=s.tax_confirmed,
        play_available=play_available,
    )


def _day(value: Any) -> str:
    return value.isoformat() if isinstance(value, datetime) else str(value)


def _invoice(row: dict[str, Any]) -> InvoiceOut:
    body: dict[str, Any] = {
        "id": str(row["id"]),
        "partner_id": str(row["partner_id"]),
        "partner_code": row["partner_code"],
        "invoice_number": row["invoice_number"],
        "period_months": row["period_months"],
        "base_amount_paise": row["base_amount_paise"],
        "gst_rate_bp": row["gst_rate_bp"],
        "gst_amount_paise": row["gst_amount_paise"],
        "total_paise": row["total_paise"],
        "currency": row["currency"],
        "sac_code": row["sac_code"],
        "tax_confirmed": row["tax_confirmed"],
        "status": row["status"],
        "created_at": _day(row["created_at"]),
        "refunded_paise": row["refunded_paise"],
    }
    for key in ("buyer_name", "buyer_gstin", "payment_provider", "provider_payment_id"):
        if row.get(key) is not None:
            body[key] = row[key]
    if row.get("paid_at") is not None:
        body["paid_at"] = _day(row["paid_at"])
    return InvoiceOut.model_validate(body)


# ── the owner ──────────────────────────────────────────────────────────────────────────────────
@router.get(
    "/admin/billing/settings",
    response_model=BillingSettingsOut,
    operation_id="adminGetBillingSettings",
    summary="Billing values: invoice price, GST rate, SAC code, grace days (administrators only)",
    responses=_AUTH | _ADMIN_404,
)
async def get_settings(
    request: Request, user: CurrentUserDep, billing: BillingServiceDep
) -> BillingSettingsOut:
    _admin(request, user)
    s = await billing.settings()
    return _settings_out(s, billing.play_available)


@router.put(
    "/admin/billing/settings",
    response_model=BillingSettingsOut,
    operation_id="adminSetBillingSettings",
    summary="Change the billing values (administrators only; confirm tax only after the accountant does)",
    responses=_AUTH | _ADMIN_404,
)
async def set_settings(
    body: BillingSettings, request: Request, user: CurrentUserDep, billing: BillingServiceDep
) -> BillingSettingsOut:
    _admin(request, user)
    s = await billing.set_settings(
        user.user_id,
        Settings(
            default_monthly_price_inr=body.default_monthly_price_inr,
            gst_rate_bp=body.gst_rate_bp,
            sac_code=body.sac_code,
            invoice_prefix=body.invoice_prefix,
            grace_days=body.grace_days,
            tax_confirmed=body.tax_confirmed,
        ),
    )
    return _settings_out(s, billing.play_available)


@router.post(
    "/admin/partners/{partner_id}/invoices",
    response_model=InvoiceOut,
    response_model_exclude_none=True,
    status_code=201,
    operation_id="adminCreateInvoice",
    summary="Make a manual invoice for a clinic (the fallback to Google Play); GST figures are placeholders",
    responses=_AUTH | _ADMIN_404 | {422: {"description": "Check the invoice details."}},
)
async def create_invoice(
    partner_id: uuid.UUID,
    body: NewInvoice,
    request: Request,
    user: CurrentUserDep,
    billing: BillingServiceDep,
) -> InvoiceOut:
    _admin(request, user)
    row = await billing.create_invoice(
        user.user_id, partner_id, body.months, body.buyer_name, body.buyer_gstin
    )
    return _invoice(row)


@router.get(
    "/admin/partners/{partner_id}/invoices",
    response_model=InvoiceList,
    response_model_exclude_none=True,
    operation_id="adminListPartnerInvoices",
    summary="One clinic's invoices (administrators only)",
    responses=_AUTH | _ADMIN_404,
)
async def partner_invoices(
    partner_id: uuid.UUID, request: Request, user: CurrentUserDep, billing: BillingServiceDep
) -> InvoiceList:
    _admin(request, user)
    return InvoiceList(invoices=[_invoice(r) for r in await billing.list_invoices(partner_id)])


@router.get(
    "/admin/billing/invoices",
    response_model=InvoiceList,
    response_model_exclude_none=True,
    operation_id="adminListInvoices",
    summary="Every invoice, newest first (administrators only)",
    responses=_AUTH | _ADMIN_404,
)
async def all_invoices(request: Request, user: CurrentUserDep, billing: BillingServiceDep) -> InvoiceList:
    _admin(request, user)
    return InvoiceList(invoices=[_invoice(r) for r in await billing.list_invoices(None)])


@router.get(
    "/admin/billing/invoices.csv",
    response_class=PlainTextResponse,
    operation_id="adminInvoicesCsv",
    summary="The invoice record as CSV for the accountant (administrators only)",
    responses=_AUTH | _ADMIN_404,
)
async def invoices_csv(request: Request, user: CurrentUserDep, billing: BillingServiceDep) -> Response:
    _admin(request, user)
    return PlainTextResponse(
        await billing.invoices_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="rohini-invoices.csv"'},
    )


@router.post(
    "/admin/billing/invoices/{invoice_id}/mark-paid",
    response_model=InvoiceOut,
    response_model_exclude_none=True,
    operation_id="adminMarkInvoicePaid",
    summary="Record a bank or UPI payment for an invoice (administrators only; once per invoice)",
    responses=_AUTH
    | _ADMIN_404
    | {400: {"description": "Does not match the invoice."}, 409: {"description": "Settled or cancelled."}},
)
async def mark_paid(
    invoice_id: uuid.UUID, body: MarkPaid, request: Request, user: CurrentUserDep, billing: BillingServiceDep
) -> InvoiceOut:
    _admin(request, user)
    return _invoice(await billing.mark_paid_manually(user.user_id, invoice_id, body.reference))


@router.post(
    "/admin/billing/invoices/{invoice_id}/refund",
    response_model=InvoiceOut,
    response_model_exclude_none=True,
    operation_id="adminRefundInvoice",
    summary="Record a refund paid back for a manual invoice (administrators only; once per reference)",
    responses=_AUTH | _ADMIN_404,
)
async def refund_invoice(
    invoice_id: uuid.UUID,
    body: RefundInvoice,
    request: Request,
    user: CurrentUserDep,
    billing: BillingServiceDep,
) -> InvoiceOut:
    _admin(request, user)
    return _invoice(
        await billing.record_manual_refund(user.user_id, invoice_id, body.reference, body.amount_paise)
    )


@router.post(
    "/admin/billing/invoices/{invoice_id}/void",
    status_code=204,
    operation_id="adminVoidInvoice",
    summary="Cancel an unpaid invoice (administrators only)",
    responses=_AUTH | _ADMIN_404 | {409: {"description": "Only an unpaid invoice can be cancelled."}},
)
async def void_invoice(
    invoice_id: uuid.UUID, request: Request, user: CurrentUserDep, billing: BillingServiceDep
) -> None:
    _admin(request, user)
    await billing.void_invoice(user.user_id, invoice_id)


@router.post(
    "/admin/billing/sweep",
    response_model=SweepResult,
    operation_id="adminBillingSweep",
    summary="Move lapsed plans along: past its period to past due, past its grace to cancelled",
    responses=_AUTH | _ADMIN_404,
)
async def sweep(request: Request, user: CurrentUserDep, billing: BillingServiceDep) -> SweepResult:
    _admin(request, user)
    past_due, cancelled = await billing.sweep(user.user_id)
    return SweepResult(moved_to_past_due=past_due, cancelled=cancelled)


# ── a clinic's members ─────────────────────────────────────────────────────────────────────────
@router.get(
    "/clinic/{partner_id}/billing",
    response_model=ClinicBilling,
    response_model_exclude_none=True,
    operation_id="getClinicBilling",
    summary="A clinic's own plan: status, trial end, paid-through date and invoices (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def clinic_billing(
    partner_id: uuid.UUID, request: Request, user: CurrentUserDep, billing: BillingServiceDep
) -> ClinicBilling:
    view = await billing.clinic_view(user, partner_id)
    if view is None:
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
    plan, invoices = view
    status_row = plan
    body: dict[str, Any] = {
        "subscription_status": status_row["subscription_status"],
        "grace_days": plan["grace_days"],
        "invoices": [
            {k: (_day(v) if k in ("created_at", "paid_at") else v) for k, v in inv.items() if v is not None}
            | {"id": str(inv["id"])}
            for inv in invoices
        ],
    }
    if status_row.get("trial_ends_at") is not None and status_row["subscription_status"] == "trial":
        body["trial_ends_at"] = _day(status_row["trial_ends_at"])
    if plan.get("paid_through") is not None:
        body["paid_through"] = _day(plan["paid_through"])
    if plan.get("grace_ends_at") is not None:
        body["grace_ends_at"] = _day(plan["grace_ends_at"])
    product = billing.product_id
    if product is not None:
        package = request.app.state.settings.google_play_package_name
        body["play_product_id"] = product
        body["play_account_id"] = clinic_account_hash(partner_id)
        body["manage_url"] = (
            f"https://play.google.com/store/account/subscriptions?sku={product}&package={package}"
        )
    return ClinicBilling.model_validate(body)


@router.post(
    "/clinic/{partner_id}/billing/play/confirm",
    response_model=PlayConfirmed,
    operation_id="confirmClinicPlaySubscription",
    summary="Report a Google Play subscription purchase for this clinic (Google is asked; members only)",
    responses=_AUTH
    | _NOT_FOUND
    | {400: {"description": "The purchase could not be confirmed."}, 503: {"description": "Not available."}},
)
async def confirm_play(
    partner_id: uuid.UUID, body: PlayConfirm, user: CurrentUserDep, billing: BillingServiceDep
) -> PlayConfirmed:
    status = await billing.confirm_play(user, partner_id, body.product_id, body.purchase_token)
    return PlayConfirmed(subscription_status=status)  # type: ignore[arg-type]


# ── Google Play's real-time notices ────────────────────────────────────────────────────────────
@router.post(
    "/payments/google-play/clinic-rtdn",
    status_code=200,
    operation_id="clinicPlayNotification",
    summary="Google Play's subscription notice (Pub/Sub push; shared secret in the URL; no login)",
    responses={404: {"description": "Not found (wrong secret)."}, 503: {"description": "Not available."}},
)
async def rtdn(
    request: Request, billing: BillingServiceDep, token: Annotated[str | None, Query(max_length=200)] = None
) -> Response:
    await billing.rtdn(token, await request.body())
    return Response(status_code=200)
