"""Clinic subscription billing.

THE PAYING PATH IS A GOOGLE PLAY SUBSCRIPTION: the app buys it, the backend asks Google (never trusts the
phone) and records the
state; Google's real-time notices (Pub/Sub push) only say "something changed", and the backend re-reads
the subscription from
Google every time, so a forged or replayed notice cannot change a clinic's plan by itself. A purchase is
bound to ONE clinic by
the obfuscated account id (sha256 of 'clinic:<partner id>') that the app attaches. Purchase tokens are
stored only as a hash.
A MANUAL invoice (bank/UPI) is the documented fallback and the CA's record. `clinic_billing_enabled` (off
by default) only stops
NEW Play subscriptions from being confirmed; notices about subscriptions already made keep working. No
card detail, name or
patient detail is stored or logged: logs and audit rows carry ids and counts only. Tax figures come from
`clinic_billing_settings`; they are placeholders until the accountant confirms them."""

import base64
import csv
import hashlib
import hmac
import io
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.audit.writer import AuditAction, AuditRecorder
from app.auth.dependencies import CurrentUser
from app.core.alerts import Alerts
from app.core.errors import AppError
from app.credits.google_play import PlaySubscription, token_hash
from app.credits.razorpay import unavailable
from app.db.database import Database, SystemOperation
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.billing")
REVOKED = 12  # RTDN notificationType: the subscription was revoked (a refund): access ends at once

# Google's subscription state -> our word (see migration 20261125000002). None: not understood, change
# nothing.
_PLAY_STATES = {
    "SUBSCRIPTION_STATE_ACTIVE": "active",
    "SUBSCRIPTION_STATE_CANCELED": "canceling",
    "SUBSCRIPTION_STATE_IN_GRACE_PERIOD": "grace",
    "SUBSCRIPTION_STATE_ON_HOLD": "on_hold",
    "SUBSCRIPTION_STATE_PAUSED": "paused",
    "SUBSCRIPTION_STATE_EXPIRED": "expired",
    "SUBSCRIPTION_STATE_PENDING": "pending",
    "SUBSCRIPTION_STATE_PENDING_PURCHASE_CANCELED": "expired",
}


class SubscriptionGateway(Protocol):
    async def get_subscription(self, token: str) -> PlaySubscription: ...

    async def acknowledge_subscription(self, product_id: str, token: str) -> None: ...


def clinic_account_hash(partner_id: object) -> str:
    """The obfuscated account id the app attaches to a clinic's subscription: sha256('clinic:<partner id>').
    One-way."""
    return hashlib.sha256(f"clinic:{partner_id}".encode()).hexdigest()


def map_state(google_state: str) -> str | None:
    return _PLAY_STATES.get(google_state)


# Two columns of the CSV the owner hands to the accountant are labelled so nobody mistakes a placeholder for
# a fact.
CSV_COLUMNS = (
    "invoice_number",
    "date",
    "clinic_code",
    "buyer_name",
    "buyer_gstin",
    "sac_code",
    "taxable_value_inr",
    "gst_rate_percent",
    "gst_amount_inr",
    "total_inr",
    "status",
    "payment_provider",
    "payment_reference",
    "refunded_inr",
    "tax_confirmed",
)


def _is(exc: DBAPIError, marker: str) -> bool:
    return marker in str(getattr(exc, "orig", exc))


def _inr(paise: int) -> str:
    return f"{paise // 100}.{paise % 100:02d}"


@dataclass(frozen=True, slots=True)
class Settings:
    default_monthly_price_inr: int
    gst_rate_bp: int
    sac_code: str
    invoice_prefix: str
    grace_days: int
    tax_confirmed: bool


class BillingService:
    def __init__(
        self,
        database: Database,
        audit: AuditRecorder | None = None,
        *,
        enabled: bool = False,
        package_name: str = "ai.rohini.app",
        product_id: str | None = None,
        rtdn_token: SecretStr | None = None,
        play: SubscriptionGateway | None = None,
        alerts: Alerts | None = None,
    ) -> None:
        self._alerts = alerts
        self._db = database
        self._audit = audit
        self._enabled = enabled
        self._package = package_name
        self._product_id = product_id
        self._rtdn_token = rtdn_token
        self._play = play

    @property
    def play_available(self) -> bool:
        """A NEW Play subscription can be confirmed: the switch is on, the product id is set and Google can
        be asked."""
        return self._enabled and self._play is not None and self._product_id is not None

    @property
    def product_id(self) -> str | None:
        return self._product_id if self.play_available else None

    async def _record(self, action: AuditAction, actor: uuid.UUID | None, target: str, **meta: Any) -> None:
        if self._audit is not None:
            await self._audit.record_completed(
                action, actor=actor, target_type="billing", target_id=target[:80], metadata=meta
            )

    # ── settings ────────────────────────────────────────────────────────────────────────────────
    async def settings(self) -> Settings:
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            row = (
                (await conn.execute(text("select * from public.admin_billing_settings_get()")))
                .mappings()
                .one()
            )
        return Settings(**dict(row))

    async def set_settings(self, actor: uuid.UUID, new: Settings) -> Settings:
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            await conn.execute(
                text("select public.admin_billing_settings_set(:p, :g, :s, :x, :d, :t)"),
                {
                    "p": new.default_monthly_price_inr,
                    "g": new.gst_rate_bp,
                    "s": new.sac_code,
                    "x": new.invoice_prefix,
                    "d": new.grace_days,
                    "t": new.tax_confirmed,
                },
            )
        await self._record(
            AuditAction.BILLING_SETTINGS_CHANGE, actor, "settings", result="ok", status=str(new.tax_confirmed)
        )
        return await self.settings()

    # ── invoices ────────────────────────────────────────────────────────────────────────────────
    async def create_invoice(
        self,
        actor: uuid.UUID,
        partner_id: uuid.UUID,
        months: int,
        buyer_name: str | None,
        buyer_gstin: str | None,
    ) -> dict[str, Any]:
        try:
            async with self._db.system_session(SystemOperation.BILLING) as conn:
                row = (
                    (
                        await conn.execute(
                            text("select * from public.admin_invoice_create(:p, :m, :a, :n, :g)"),
                            {"p": partner_id, "m": months, "a": actor, "n": buyer_name, "g": buyer_gstin},
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            if _is(exc, "invoice_partner_not_found"):
                raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404) from None
            if _is(exc, "invoice_invalid_months") or _is(exc, "clinic_invoices_buyer_gstin_check"):
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, "Check the invoice details.", status_code=422
                ) from None
            raise
        invoice_id = uuid.UUID(str(row["o_id"]))
        await self._record(AuditAction.BILLING_INVOICE_CREATE, actor, str(invoice_id), count=months)
        invoice = await self.get_invoice(invoice_id)
        assert invoice is not None
        return invoice

    async def get_invoice(self, invoice_id: uuid.UUID) -> dict[str, Any] | None:
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            row = (
                (await conn.execute(text("select * from public.admin_invoice_get(:i)"), {"i": invoice_id}))
                .mappings()
                .first()
            )
        return None if row is None else dict(row)

    async def list_invoices(self, partner_id: uuid.UUID | None) -> list[dict[str, Any]]:
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            rows = (
                (
                    await conn.execute(
                        text("select * from public.admin_invoice_list(:p, 500)"), {"p": partner_id}
                    )
                )
                .mappings()
                .all()
            )
        return [dict(r) for r in rows]

    async def invoices_csv(self) -> str:
        """The simple record for the accountant: one row per invoice, amounts in rupees. Placeholders are
        flagged in the
        `tax_confirmed` column; the accountant decides what is final."""
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(CSV_COLUMNS)
        for r in await self.list_invoices(None):
            created: datetime = r["created_at"]
            writer.writerow(
                [
                    r["invoice_number"],
                    created.date().isoformat(),
                    r["partner_code"],
                    r["buyer_name"] or "",
                    r["buyer_gstin"] or "",
                    r["sac_code"],
                    _inr(r["base_amount_paise"]),
                    f"{r['gst_rate_bp'] / 100:g}",
                    _inr(r["gst_amount_paise"]),
                    _inr(r["total_paise"]),
                    r["status"],
                    r["payment_provider"] or "",
                    r["provider_payment_id"] or "",
                    _inr(r["refunded_paise"]),
                    "yes" if r["tax_confirmed"] else "NO (accountant to confirm)",
                ]
            )
        return _csv_safe(out.getvalue())

    async def void_invoice(self, actor: uuid.UUID, invoice_id: uuid.UUID) -> None:
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            ok = (
                await conn.execute(text("select public.admin_invoice_void(:i)"), {"i": invoice_id})
            ).scalar()
        if not ok:
            raise AppError(ErrorCode.CONFLICT, "Only an unpaid invoice can be cancelled.", status_code=409)
        await self._record(AuditAction.BILLING_INVOICE_VOID, actor, str(invoice_id), result="ok")

    # ── payments and refunds ────────────────────────────────────────────────────────────────────
    async def mark_paid_manually(
        self, actor: uuid.UUID, invoice_id: uuid.UUID, reference: str
    ) -> dict[str, Any]:
        invoice = await self.get_invoice(invoice_id)
        if invoice is None:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
        await self._apply_payment(
            invoice_id, "manual", reference.strip(), invoice["total_paise"], "INR", actor
        )
        fresh = await self.get_invoice(invoice_id)
        assert fresh is not None
        return fresh

    async def _apply_payment(
        self,
        invoice_id: uuid.UUID,
        provider: str,
        payment_id: str,
        amount_paise: int,
        currency: str,
        actor: uuid.UUID | None,
    ) -> bool:
        try:
            async with self._db.system_session(SystemOperation.BILLING) as conn:
                row = (
                    (
                        await conn.execute(
                            text("select * from public.billing_payment_apply(:i, :p, :pay, :a, :c)"),
                            {
                                "i": invoice_id,
                                "p": provider,
                                "pay": payment_id[:200],
                                "a": amount_paise,
                                "c": currency,
                            },
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            for marker, status, message in (
                ("invoice_not_found", 404, "Not found."),
                ("invoice_void", 409, "That invoice was cancelled."),
                ("invoice_already_paid", 409, "That invoice is already settled."),
                ("amount_mismatch", 400, "That payment does not match the invoice."),
                ("currency_mismatch", 400, "That payment does not match the invoice."),
            ):
                if _is(exc, marker):
                    raise AppError(
                        ErrorCode.NOT_FOUND if status == 404 else ErrorCode.PAYMENT_INVALID,
                        message,
                        status_code=status,
                    ) from None
            raise
        newly = bool(row["o_new"])
        if newly:
            logger.info("clinic_payment_recorded provider=%s", provider)
            await self._record(AuditAction.BILLING_PAYMENT_RECORD, actor, str(invoice_id), provider=provider)
        return newly

    async def sweep(self, actor: uuid.UUID | None) -> tuple[int, int]:
        """Moves lapsed plans along (active past its period -> past_due; past its grace -> cancelled). Safe
        to repeat."""
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            row = (await conn.execute(text("select * from public.admin_billing_sweep()"))).mappings().one()
        moved = (int(row["o_past_due"]), int(row["o_cancelled"]))
        if any(moved):
            await self._record(AuditAction.BILLING_SWEEP, actor, "sweep", count=sum(moved))
        return moved

    async def record_manual_refund(
        self, actor: uuid.UUID, invoice_id: uuid.UUID, reference: str, amount_paise: int
    ) -> dict[str, Any]:
        """A refund the owner paid back by bank/UPI for a manual invoice. Once per reference. (A Play refund
        is made in Google Play
        Console; it reaches us as a revocation notice.)"""
        invoice = await self.get_invoice(invoice_id)
        if (
            invoice is None
            or invoice["payment_provider"] != "manual"
            or invoice["provider_payment_id"] is None
        ):
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            row = (
                (
                    await conn.execute(
                        text("select * from public.billing_refund_apply('manual', :p, :r, :a)"),
                        {
                            "p": invoice["provider_payment_id"],
                            "r": f"manual:{reference.strip()}"[:200],
                            "a": amount_paise,
                        },
                    )
                )
                .mappings()
                .first()
            )
        if row is not None and row["o_new"]:
            await self._record(
                AuditAction.BILLING_REFUND_RECORD,
                actor,
                str(invoice_id),
                result="full" if row["o_full"] else "partial",
            )
        fresh = await self.get_invoice(invoice_id)
        assert fresh is not None
        return fresh

    # ── Google Play subscriptions ───────────────────────────────────────────────────────────────
    async def _sync_play(
        self, token: str, partner_id: uuid.UUID | None, *, forced_end: bool = False
    ) -> tuple[str | None, str | None]:
        """Asks Google about one subscription token, records what it says and acknowledges it. Returns (our
        state, clinic status).
        `partner_id` is who the app says it is for (checked against Google's obfuscated account id); None
        (a notice) means
        "find it from Google's own account id". Raises 400 for a purchase that is not this app's, this
        product or this clinic."""
        if self._play is None:
            raise unavailable()
        invalid = AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400)
        sub = await self._play.get_subscription(token)
        if self._product_id is None or sub.product_id != self._product_id or not sub.obfuscated_account_id:
            logger.warning("clinic_play_wrong_product")
            raise invalid
        async with self._db.system_session(SystemOperation.BILLING) as conn:
            found = (
                await conn.execute(
                    text("select public.billing_play_partner(:h)"), {"h": sub.obfuscated_account_id}
                )
            ).scalar()
        owner = uuid.UUID(str(found)) if found is not None else None
        if owner is None or (partner_id is not None and owner != partner_id):
            logger.warning("clinic_play_wrong_clinic")
            raise invalid
        state = map_state(sub.state)
        if state is None:
            logger.warning("clinic_play_unknown_state")
            return None, None
        expiry = datetime.fromisoformat(sub.expiry_time.replace("Z", "+00:00")) if sub.expiry_time else None
        if expiry is not None and expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        try:
            async with self._db.system_session(SystemOperation.BILLING) as conn:
                row = (
                    (
                        await conn.execute(
                            text(
                                "select * from public.billing_play_apply(:p, :t, :pr, :o, :s, :e, :a, :k, :f)"
                            ),
                            {
                                "p": owner,
                                "t": token_hash(token),
                                "pr": sub.product_id,
                                "o": sub.latest_order_id,
                                "s": state,
                                "e": expiry,
                                "a": sub.auto_renewing,
                                "k": sub.acknowledged,
                                "f": forced_end,
                            },
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            if _is(exc, "play_token_other_clinic"):
                raise invalid from None
            raise
        # Acknowledge within three days or Google refunds it. Only a paid state is acknowledged.
        if not sub.acknowledged and state in ("active", "canceling", "grace") and not forced_end:
            try:
                await self._play.acknowledge_subscription(sub.product_id, token)
            except AppError:
                logger.warning("clinic_play_ack_failed")  # the next notice or app start tries again
        if row["o_changed"]:
            logger.info("clinic_play_status_changed state=%s", state)
            await self._record(
                AuditAction.BILLING_PAYMENT_RECORD,
                None,
                str(owner),
                provider="google_play",
                status=str(row["o_status"]),
            )
        return state, str(row["o_status"])

    async def confirm_play(
        self, user: CurrentUser, partner_id: uuid.UUID, product_id: str, token: str
    ) -> str:
        """The clinic app's report of a purchase. Only a member of the clinic may report; Google is asked;
        the clinic's status is
        recorded and returned. 503 while Google Play billing is not switched on."""
        if not self.play_available:
            raise unavailable()
        if await self.clinic_view(user, partner_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
        if product_id != self._product_id:
            raise AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400)
        _, status = await self._sync_play(token, partner_id)
        return status or "pending"

    async def rtdn(self, query_token: str | None, raw_body: bytes) -> bool:
        """A Google Pub/Sub push (real-time developer notification). Protected by a shared secret on the push
        URL (404 when
        wrong). The notice is never trusted for its content: the subscription is re-read from Google. A
        failure to reach
        Google answers 503 so Pub/Sub sends it again; anything this app does not need is acknowledged and
        ignored."""
        secret = self._rtdn_token
        if secret is None or self._play is None:
            raise unavailable()
        if not query_token or not hmac.compare_digest(
            query_token.encode(), secret.get_secret_value().encode()
        ):
            if self._alerts is not None:
                await self._alerts.send("webhook_signature_failure", {"reason": "play_rtdn_token"})
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
        try:
            envelope = json.loads(raw_body)
            message = envelope["message"]
            message_id = str(message.get("messageId") or "")
            data = json.loads(base64.b64decode(message["data"]))
        except (ValueError, KeyError, TypeError):
            return True  # not ours; retrying a malformed message never helps
        sub = data.get("subscriptionNotification")
        if (
            data.get("packageName") != self._package
            or not isinstance(sub, dict)
            or not isinstance(sub.get("purchaseToken"), str)
        ):
            return True  # a test notice, a one-time-purchase notice or another app
        kind = sub.get("notificationType")
        try:
            await self._sync_play(sub["purchaseToken"], None, forced_end=kind == REVOKED)
        except AppError as exc:
            if exc.status_code >= 500:
                raise
            logger.warning("clinic_rtdn_not_applied status=%d", exc.status_code)
        if message_id:
            async with self._db.system_session(SystemOperation.BILLING) as conn:
                await conn.execute(
                    text("select public.billing_event_record(:e, :t, :r)"),
                    {
                        "e": f"rtdn:{message_id}"[:200],
                        "t": f"play.{kind}"[:80],
                        "r": token_hash(sub["purchaseToken"]),
                    },
                )
        return True

    # ── a clinic member's own view (as themselves, on the normal RLS path) ─────────────────────────
    async def clinic_view(
        self, user: CurrentUser, partner_id: uuid.UUID
    ) -> tuple[dict[str, Any], list[dict[str, Any]]] | None:
        async with self._db.user_session(user) as conn:
            plan = (
                (await conn.execute(text("select * from public.clinic_billing_plan(:p)"), {"p": partner_id}))
                .mappings()
                .first()
            )
            if plan is None:
                return None
            mine = (
                (
                    await conn.execute(
                        text("select * from public.clinic_my() where id = :p"), {"p": partner_id}
                    )
                )
                .mappings()
                .first()
            )
            if mine is None:
                return None
            invoices = (
                (
                    await conn.execute(
                        text("select * from public.clinic_billing_invoices(:p)"), {"p": partner_id}
                    )
                )
                .mappings()
                .all()
            )
        return {
            **dict(plan),
            "subscription_status": mine["subscription_status"],
            "trial_ends_at": mine["trial_ends_at"],
        }, [dict(i) for i in invoices]


def _csv_safe(body: str) -> str:
    """A spreadsheet runs a cell that starts with = + - @ as a formula. Buyer names are typed by the owner,
    but the export
    is opened in a spreadsheet, so such a cell is neutralised with a leading apostrophe."""
    lines = []
    for row in csv.reader(io.StringIO(body)):
        lines.append([("'" + c if c[:1] in ("=", "+", "@") else c) for c in row])
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(lines)
    return out.getvalue()
