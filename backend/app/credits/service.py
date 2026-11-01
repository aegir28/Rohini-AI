"""Credits for people: the balance, buying (Razorpay order -> checkout -> confirmation or webhook),
refunds, and the admin tools.

A payment is trusted only through a verified signature AND, for the browser's confirmation, Razorpay's own
word that the payment is captured; the amount must equal the order's, and crediting is idempotent (the
browser confirmation and the webhook can both arrive; the credits are added once). A refund takes back its
credits, once per refund id; the balance may then be negative (a debt that blocks new spends until a
purchase pays it), but people only ever see 0 or more. The packs on sale come from the database; the
`payments_enabled` switch only stops NEW purchases."""

import hashlib
import json
import logging
import uuid
from typing import Any, cast

from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.credits.ledger import CreditLedger
from app.credits.razorpay import OrderGateway, checkout_signature_ok, unavailable, webhook_signature_ok
from app.schemas.credits import (
    ConfirmPayment,
    CreditEntry,
    CreditsSummary,
    NewOrder,
    OrderOut,
    PackOut,
    PackPrices,
    Paid,
)
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.credits")
_HANDLED_EVENTS = frozenset({"payment.captured", "order.paid", "payment.failed", "refund.processed"})


class CreditService:
    def __init__(
        self,
        ledger: CreditLedger,
        *,
        payments_enabled: bool = False,
        key_id: str | None = None,
        key_secret: SecretStr | None = None,
        webhook_secret: SecretStr | None = None,
        orders: OrderGateway | None = None,
    ) -> None:
        self._ledger = ledger
        self._payments_enabled = payments_enabled
        self._key_id, self._key_secret, self._webhook_secret = key_id, key_secret, webhook_secret
        self._orders = orders

    @property
    def can_buy(self) -> bool:
        """New purchases are possible: the switch is on and the keys are set (past payments still count)."""
        return (
            self._payments_enabled
            and self._orders is not None
            and self._key_id is not None
            and self._key_secret is not None
        )

    async def summary(self, user: CurrentUser) -> CreditsSummary:
        balance = await self._ledger.balance(user.user_id)
        history = await self._ledger.history(user.user_id, 10)
        packs = await self._ledger.packs()
        return CreditsSummary(
            balance=max(0, balance),
            can_buy=self.can_buy,
            packs=[
                PackOut(id=p.id, credits=p.credits, label=p.label, prices=PackPrices(**p.prices))
                for p in packs
            ],
            recent=[
                CreditEntry(
                    delta=h.delta,
                    reason=cast(Any, h.reason),
                    created_at=h.created_at.isoformat(),
                )
                for h in history
            ],
        )

    async def create_order(self, user: CurrentUser, body: NewOrder) -> OrderOut:
        if not self.can_buy or self._orders is None or self._key_id is None:
            raise unavailable()
        pack = next((p for p in await self._ledger.packs() if p.id == body.pack_id), None)
        if pack is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "That option is not available.", status_code=422)
        amount = pack.price(body.currency)  # the pack's own fixed price in the chosen currency
        if amount is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "That option is not available.", status_code=422)
        order_id = await self._orders.create_order(amount, body.currency, f"jenny-{uuid.uuid4().hex[:24]}")
        await self._ledger.create_pack_order(user.user_id, order_id, pack, body.currency)
        return OrderOut(
            order_id=order_id,
            key_id=self._key_id,
            amount_minor=amount,
            currency=body.currency,
            quantity=pack.credits,
        )

    async def confirm(self, user: CurrentUser, body: ConfirmPayment) -> Paid:
        """The browser's confirmation after Checkout. The signature proves the browser holds Razorpay's
        proof, the order must be this person's own, and Razorpay itself must say the payment is captured for
        the order. The order's amount is checked against what Razorpay says was paid. Anything less adds
        nothing (a payment still settling is credited by the signed webhook)."""
        if self._key_secret is None or self._orders is None:
            raise unavailable()
        invalid = AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this payment.", status_code=400)
        if not checkout_signature_ok(
            body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature, self._key_secret
        ):
            logger.warning("payment_signature_rejected")
            raise invalid
        if await self._ledger.order_owner(body.razorpay_order_id) != user.user_id:
            raise invalid
        payment = await self._orders.fetch_payment(body.razorpay_payment_id)
        if payment.order_id != body.razorpay_order_id or payment.status != "captured":
            logger.info("payment_not_captured status=%s", payment.status)
            raise invalid
        paid = await self._ledger.mark_paid(
            body.razorpay_order_id, body.razorpay_payment_id, payment.amount_minor, payment.currency
        )
        if paid is None:
            raise invalid
        return Paid(
            balance=max(0, await self._ledger.balance(user.user_id)),
            added=paid.quantity if paid.newly_paid else 0,
        )

    async def webhook(self, raw_body: bytes, signature: str | None, event_id: str | None = None) -> bool:
        """Razorpay's own notice: a captured payment adds its credits even if the browser was closed, a refund
        takes its credits back, a failed payment adds nothing. False when the signature is wrong (the caller
        answers 400); other events are accepted and ignored. A notice about an unknown order or a mismatched
        amount is logged and acknowledged (retrying it would never help)."""
        if self._webhook_secret is None:
            raise unavailable()
        if not signature or not webhook_signature_ok(raw_body, signature, self._webhook_secret):
            logger.warning("webhook_signature_rejected")
            return False
        try:
            event: dict[str, Any] = json.loads(raw_body)
        except ValueError:
            return False
        kind = event.get("event")
        if kind not in _HANDLED_EVENTS:
            return True
        payload = event.get("payload") or {}
        entity = (payload.get("payment") or {}).get("entity") or {}
        raw_order, raw_payment, amount = entity.get("order_id"), entity.get("id"), entity.get("amount")
        raw_currency = entity.get("currency")
        order_id = raw_order if isinstance(raw_order, str) else None
        payment_id = raw_payment if isinstance(raw_payment, str) else None
        currency = raw_currency if isinstance(raw_currency, str) else None
        if kind in ("payment.captured", "order.paid"):
            if order_id and payment_id and currency and isinstance(amount, int):
                try:
                    # an unknown order is ignored (mark_paid answers None)
                    await self._ledger.mark_paid(order_id, payment_id, amount, currency)
                except AppError:
                    logger.warning("webhook_payment_mismatch")  # wrong amount or currency: nothing is added
        elif kind == "refund.processed":
            refund = (payload.get("refund") or {}).get("entity") or {}
            refund_id, refunded = refund.get("id"), refund.get("amount")
            if (
                order_id
                and currency
                and isinstance(refund_id, str)
                and isinstance(refunded, int)
                and refunded > 0
            ):
                await self._ledger.refund_order(order_id, refund_id, refunded, currency)
        # payment.failed: nothing to add or take; the notice is only recorded below.
        key = event_id or "body:" + hashlib.sha256(raw_body).hexdigest()[:48]
        await self._ledger.record_event(key, str(kind), order_id, payment_id)
        return True

    async def signup_credits(self) -> int:
        return await self._ledger.signup_credits()

    async def set_signup_credits(self, credits: int) -> int:
        return await self._ledger.set_signup_credits(credits)

    # ── administrators ──────────────────────────────────────────────────────────────────────────────
    async def admin_grant(self, user_id: uuid.UUID, credits: int, note: str, reference: str) -> int:
        reason = "admin_grant" if credits > 0 else "admin_adjust"
        return await self._ledger.apply(user_id, credits, reason, f"admin:{reference}", note)
