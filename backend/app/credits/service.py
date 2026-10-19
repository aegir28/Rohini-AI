"""Credits for people: the balance, buying (Razorpay order -> checkout -> confirmation or webhook), and the
admin tools.

A payment is trusted only through a verified signature, the amount must equal the order's, and crediting is
idempotent (the browser confirmation and the webhook can both arrive; the credits are added once)."""

import json
import logging
import uuid
from typing import Any, cast

from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.credits.ledger import CreditLedger
from app.credits.razorpay import OrderGateway, checkout_signature_ok, unavailable, webhook_signature_ok
from app.schemas.credits import ConfirmPayment, CreditEntry, CreditsSummary, NewOrder, OrderOut, Paid
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.credits")


class CreditService:
    def __init__(
        self,
        ledger: CreditLedger,
        *,
        price_inr: int,
        max_per_order: int,
        key_id: str | None = None,
        key_secret: SecretStr | None = None,
        webhook_secret: SecretStr | None = None,
        orders: OrderGateway | None = None,
    ) -> None:
        self._ledger = ledger
        self._price = price_inr
        self._max = max_per_order
        self._key_id, self._key_secret, self._webhook_secret = key_id, key_secret, webhook_secret
        self._orders = orders

    @property
    def can_buy(self) -> bool:
        return self._orders is not None and self._key_id is not None and self._key_secret is not None

    async def summary(self, user: CurrentUser) -> CreditsSummary:
        balance = await self._ledger.balance(user.user_id)
        history = await self._ledger.history(user.user_id, 10)
        return CreditsSummary(
            balance=max(0, balance),
            price_inr=self._price,
            max_per_order=self._max,
            can_buy=self.can_buy,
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
        if body.quantity > self._max:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"You can add up to {self._max} credits at a time.",
                status_code=422,
            )
        amount = body.quantity * self._price * 100
        order_id = await self._orders.create_order(amount, f"jenny-{uuid.uuid4().hex[:24]}")
        await self._ledger.create_order(user.user_id, order_id, body.quantity, amount)
        return OrderOut(
            order_id=order_id,
            key_id=self._key_id,
            amount_paise=amount,
            currency="INR",
            quantity=body.quantity,
        )

    async def confirm(self, user: CurrentUser, body: ConfirmPayment) -> Paid:
        """The browser's confirmation after Checkout. The signature proves the payment; the order must be this
        person's own."""
        if self._key_secret is None:
            raise unavailable()
        invalid = AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this payment.", status_code=400)
        if not checkout_signature_ok(
            body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature, self._key_secret
        ):
            logger.warning("payment_signature_rejected")
            raise invalid
        if await self._ledger.order_owner(body.razorpay_order_id) != user.user_id:
            raise invalid
        paid = await self._ledger.mark_paid(body.razorpay_order_id, body.razorpay_payment_id, None)
        if paid is None:
            raise invalid
        return Paid(
            balance=await self._ledger.balance(user.user_id), added=paid.quantity if paid.newly_paid else 0
        )

    async def webhook(self, raw_body: bytes, signature: str | None) -> bool:
        """Razorpay's own notice that a payment was captured: adds the credits even if the browser was closed.
        False when the signature is wrong (the caller answers 400); other events are accepted and ignored."""
        if self._webhook_secret is None:
            raise unavailable()
        if not signature or not webhook_signature_ok(raw_body, signature, self._webhook_secret):
            logger.warning("webhook_signature_rejected")
            return False
        try:
            event: dict[str, Any] = json.loads(raw_body)
        except ValueError:
            return False
        if event.get("event") not in ("payment.captured", "order.paid"):
            return True
        entity = ((event.get("payload") or {}).get("payment") or {}).get("entity") or {}
        order_id, payment_id, amount = entity.get("order_id"), entity.get("id"), entity.get("amount")
        if isinstance(order_id, str) and isinstance(payment_id, str) and isinstance(amount, int):
            await self._ledger.mark_paid(order_id, payment_id, amount)  # an unknown order is ignored (None)
        return True

    async def signup_credits(self) -> int:
        return await self._ledger.signup_credits()

    async def set_signup_credits(self, credits: int) -> int:
        return await self._ledger.set_signup_credits(credits)

    # ── administrators ──────────────────────────────────────────────────────────────────────────────
    async def admin_grant(self, user_id: uuid.UUID, credits: int, note: str, reference: str) -> int:
        reason = "admin_grant" if credits > 0 else "admin_adjust"
        return await self._ledger.apply(user_id, credits, reason, f"admin:{reference}", note)
