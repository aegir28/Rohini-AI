"""Credits for people: the balance, buying (Razorpay order -> checkout -> confirmation or webhook),
refunds, and the admin tools.

A payment is trusted only through a verified signature AND, for the browser's confirmation, Razorpay's own
word that the payment is captured; the amount must equal the order's, and crediting is idempotent (the
browser confirmation and the webhook can both arrive; the credits are added once). A refund takes back its
credits, once per refund id; the balance may then be negative (a debt that blocks new spends until a
purchase pays it), but people only ever see 0 or more. The packs on sale come from the database; the
`payments_enabled` switch only stops NEW purchases."""

import hashlib
import hmac
import json
import logging
import time
import uuid
from typing import Any, cast

from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.alerts import Alerts
from app.core.errors import AppError
from app.credits.google_play import CANCELLED, PENDING, PURCHASED, PlayGateway, account_hash, token_hash
from app.credits.ledger import CreditLedger
from app.credits.razorpay import OrderGateway, checkout_signature_ok, unavailable, webhook_signature_ok
from app.schemas.credits import (
    ConfirmPayment,
    ConfirmPlayPurchase,
    CreditEntry,
    CreditsSummary,
    NewOrder,
    OrderOut,
    PackOut,
    PackPrices,
    Paid,
    PlayConfirmed,
    PlayInfo,
    PlayProduct,
    VoidedCheck,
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
        google: PlayGateway | None = None,
        google_enabled: bool = False,
        google_package: str = "ai.rohini.app",
        google_voided_token: SecretStr | None = None,
        alerts: Alerts | None = None,
    ) -> None:
        self._alerts = alerts
        self._ledger = ledger
        self._payments_enabled = payments_enabled
        self._key_id, self._key_secret, self._webhook_secret = key_id, key_secret, webhook_secret
        self._orders = orders
        self._google, self._google_enabled, self._google_package = google, google_enabled, google_package
        self._google_voided_token = google_voided_token

    async def _alert(self, kind: str, reason: str) -> None:
        """Tell the team through the optional alert webhook (kind and a short code only, never a payload). An
        alert can never fail the request: Alerts.send already swallows its own transport errors."""
        if self._alerts is not None:
            await self._alerts.send(kind, {"reason": reason})

    @property
    def can_buy(self) -> bool:
        """New purchases are possible: the switch is on and the keys are set (past payments still count)."""
        return (
            self._payments_enabled
            and self._orders is not None
            and self._key_id is not None
            and self._key_secret is not None
        )

    @property
    def play_on(self) -> bool:
        """Google Play purchases are possible: the switch is on and the service account is set."""
        return self._google_enabled and self._google is not None

    async def summary(self, user: CurrentUser) -> CreditsSummary:
        balance = await self._ledger.balance(user.user_id)
        history = await self._ledger.history(user.user_id, 10)
        packs = await self._ledger.packs()
        extra: dict[str, PlayInfo] = {}
        if self.play_on:
            mapping = await self._ledger.play_products()
            extra["play"] = PlayInfo(
                account_id=account_hash(user.user_id),
                products=[
                    PlayProduct(pack_id=p.id, product_id=mapping[p.id], credits=p.credits)
                    for p in packs
                    if p.id in mapping
                ],
            )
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
            **extra,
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
            await self._alert("payment_failure", "checkout_signature_rejected")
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

    # ── Google Play ─────────────────────────────────────────────────────────────────────────────────
    async def play_confirm(self, user: CurrentUser, body: ConfirmPlayPurchase) -> PlayConfirmed:
        """The app's report of a Google Play purchase. Nothing the phone says is trusted: Google itself is
        asked about
        the purchase; it must be this app's, a known product, purchased (not pending or cancelled) and bound
        to this
        account by the obfuscated account id. The reports are added once per Google order (a replay adds
        nothing),
        and only then is the purchase consumed so it can be bought again."""
        if not self.play_on or self._google is None:
            raise unavailable()
        invalid = AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400)
        mapping = await self._ledger.play_products()
        pack_id = next((pack for pack, product in mapping.items() if product == body.product_id), None)
        if pack_id is None:
            raise invalid
        purchase = await self._google.get_purchase(body.product_id, body.purchase_token)
        if purchase.package_name != self._google_package or purchase.product_id != body.product_id:
            logger.warning("play_purchase_wrong_app")
            raise invalid
        balance = max(0, await self._ledger.balance(user.user_id))
        if purchase.purchase_state == PENDING:
            return PlayConfirmed(status="pending", balance=balance, added=0, consumed=False)
        if purchase.purchase_state == CANCELLED:
            return PlayConfirmed(status="cancelled", balance=balance, added=0, consumed=False)
        if purchase.purchase_state != PURCHASED or not purchase.order_id or purchase.quantity != 1:
            raise invalid
        expected = account_hash(user.user_id)
        if not purchase.obfuscated_account_id or not hmac.compare_digest(
            purchase.obfuscated_account_id.encode(), expected.encode()
        ):
            logger.warning("play_purchase_wrong_account")
            raise invalid
        digest = token_hash(body.purchase_token)
        credited = await self._ledger.play_apply(
            user.user_id, purchase.order_id, digest, pack_id, body.product_id
        )
        await self._ledger.play_event(f"purchase:{purchase.order_id}", "purchase", purchase.order_id, digest)
        consumed = purchase.consumed
        if not consumed:
            try:  # credited first, consumed second; if this fails the app asks again, nothing is added twice
                await self._google.consume(body.product_id, body.purchase_token)
                consumed = True
            except AppError:
                logger.warning("play_consume_failed")
        return PlayConfirmed(
            status="credited" if credited.newly_credited else "already_credited",
            balance=max(0, await self._ledger.balance(user.user_id)),
            added=credited.quantity if credited.newly_credited else 0,
            consumed=consumed,
        )

    async def play_check_voided(self, token: str | None) -> VoidedCheck:
        """The scheduled check (a cron job calls it with the shared secret): reads Google's voided purchases
        of the last
        30 days and takes back the reports of each paid one, once (the void id is the Google order id).
        Works even when
        new purchases are switched off, like a Razorpay refund does."""
        secret = self._google_voided_token
        if self._google is None or secret is None:
            raise unavailable()
        if not token or not hmac.compare_digest(token.encode(), secret.get_secret_value().encode()):
            await self._alert("webhook_signature_failure", "play_voided_check_token")
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
        since_ms = int((time.time() - 30 * 86400) * 1000)
        voided = await self._google.voided_purchases(since_ms)
        taken = 0
        for item in voided:
            refunded = await self._ledger.play_void(item.order_id, f"gp:{item.order_id}")
            if refunded is not None and refunded.newly_refunded:
                taken += refunded.credits_removed
                await self._ledger.play_event(f"void:{item.order_id}", "voided", item.order_id, None)
        return VoidedCheck(checked=len(voided), reports_taken_back=taken)

    async def webhook(self, raw_body: bytes, signature: str | None, event_id: str | None = None) -> bool:
        """Razorpay's own notice: a captured payment adds its credits even if the browser was closed, a refund
        takes its credits back, a failed payment adds nothing. False when the signature is wrong (the caller
        answers 400); other events are accepted and ignored. A notice about an unknown order or a mismatched
        amount is logged and acknowledged (retrying it would never help)."""
        if self._webhook_secret is None:
            raise unavailable()
        if not signature or not webhook_signature_ok(raw_body, signature, self._webhook_secret):
            logger.warning("webhook_signature_rejected")
            await self._alert("webhook_signature_failure", "razorpay")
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
                    await self._alert("payment_failure", "amount_or_currency_mismatch")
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
        elif kind == "payment.failed":
            await self._alert("payment_failure", "razorpay_payment_failed")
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
