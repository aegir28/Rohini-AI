"""The credit ledger, written only through the SECURITY DEFINER functions of migration 20261030000001
(system role).

Every call is idempotent by its `ref`: asking twice charges, grants or refunds once. Nothing here logs a name,
an email or a payment detail; logs carry counts and ids only."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.credits")


@dataclass(frozen=True, slots=True)
class HistoryRow:
    delta: int
    reason: str
    note: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PaidOrder:
    owner: uuid.UUID
    quantity: int
    newly_paid: bool


@dataclass(frozen=True, slots=True)
class Pack:
    """A pack on sale: how many credits (reports) it gives and its own fixed price in each currency
    (minor units: paise for INR, cents for USD). Prices are never converted between currencies."""

    id: str
    credits: int
    label: str
    prices: dict[str, int]

    def price(self, currency: str) -> int | None:
        return self.prices.get(currency)


@dataclass(frozen=True, slots=True)
class Refunded:
    owner: uuid.UUID
    credits_removed: int
    newly_refunded: bool


@dataclass(frozen=True, slots=True)
class PlayCredited:
    owner: uuid.UUID
    quantity: int
    newly_credited: bool


def insufficient() -> AppError:
    return AppError(
        ErrorCode.INSUFFICIENT_CREDITS,
        "You are out of reports. Your case is saved.",
        status_code=402,
    )


def _is(exc: DBAPIError, marker: str) -> bool:
    return marker in str(getattr(exc, "orig", exc))


class CreditLedger:
    def __init__(self, database: Database) -> None:
        self._db = database

    async def balance(self, owner: uuid.UUID) -> int:
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            return int(
                (await conn.execute(text("select public.credits_balance(:o)"), {"o": owner})).scalar_one()
            )

    async def history(self, owner: uuid.UUID, limit: int = 20) -> list[HistoryRow]:
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            rows = (
                await conn.execute(
                    text("select * from public.credits_history(:o, :n)"), {"o": owner, "n": limit}
                )
            ).mappings()
            return [HistoryRow(r["delta"], r["reason"], r["note"], r["created_at"]) for r in rows]

    async def apply(
        self, owner: uuid.UUID, delta: int, reason: str, ref: str, note: str | None = None
    ) -> int:
        """One ledger row; returns the new balance. A spend without enough credits is a 402."""
        try:
            async with self._db.system_session(SystemOperation.CREDITS) as conn:
                return int(
                    (
                        await conn.execute(
                            text("select public.credits_apply(:o, :d, :r, :f, :n)"),
                            {"o": owner, "d": delta, "r": reason, "f": ref, "n": note},
                        )
                    ).scalar_one()
                )
        except DBAPIError as exc:
            if _is(exc, "insufficient_credits"):
                raise insufficient() from None
            raise

    async def spend(self, owner: uuid.UUID, run_id: uuid.UUID, cost: int) -> int:
        return await self.apply(owner, -cost, "analysis", f"run:{run_id}")

    async def refund_run(self, run_id: uuid.UUID) -> int:
        """Gives the credit of a run that did not finish back (once). 0 when the run was never charged."""
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            given = int(
                (await conn.execute(text("select public.credits_refund_run(:r)"), {"r": run_id})).scalar_one()
            )
        if given:
            logger.info("credit_refunded credits=%d", given)
        return given

    async def create_order(
        self, owner: uuid.UUID, provider_order_id: str, quantity: int, amount_paise: int
    ) -> None:
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            await conn.execute(
                text("select public.credit_order_create(:o, :p, :q, :a)"),
                {"o": owner, "p": provider_order_id, "q": quantity, "a": amount_paise},
            )

    async def order_owner(self, provider_order_id: str) -> uuid.UUID | None:
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            value = (
                await conn.execute(text("select public.credit_order_owner(:p)"), {"p": provider_order_id})
            ).scalar_one()
        return None if value is None else uuid.UUID(str(value))

    async def mark_paid(
        self, provider_order_id: str, payment_id: str, amount_minor: int, currency: str
    ) -> PaidOrder | None:
        """Adds a paid order's credits, once (None if no such order). Amount and currency must match."""
        try:
            async with self._db.system_session(SystemOperation.CREDITS) as conn:
                row: Any = (
                    (
                        await conn.execute(
                            text("select * from public.credit_order_mark_paid_checked(:p, :pay, :a, :c)"),
                            {"p": provider_order_id, "pay": payment_id, "a": amount_minor, "c": currency},
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            if _is(exc, "order_not_found"):
                return None
            if _is(exc, "amount_mismatch") or _is(exc, "currency_mismatch"):
                raise AppError(
                    ErrorCode.PAYMENT_INVALID, "That payment does not match the order.", status_code=400
                ) from None
            raise
        paid = PaidOrder(row["owner_user_id"], int(row["quantity"]), bool(row["newly_paid"]))
        if paid.newly_paid:
            logger.info("credits_purchased credits=%d", paid.quantity)
        return paid

    async def packs(self) -> list[Pack]:
        """The packs on sale, from credit_settings (the database validates their shape)."""
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            raw = (await conn.execute(text("select public.credit_packs_get()"))).scalar_one()
        items = json.loads(raw) if isinstance(raw, str) else raw
        return [
            Pack(
                str(i["id"]),
                int(i["credits"]),
                str(i["label"]),
                {str(k): int(v) for k, v in i["prices"].items()},
            )
            for i in items
        ]

    async def create_pack_order(
        self, owner: uuid.UUID, provider_order_id: str, pack: Pack, currency: str
    ) -> None:
        """Records the order at the pack's own price in `currency` (the database refuses any other amount)."""
        amount = pack.price(currency)
        if amount is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "That option is not available.", status_code=422)
        try:
            async with self._db.system_session(SystemOperation.CREDITS) as conn:
                await conn.execute(
                    text("select public.credit_order_create_priced(:o, :p, :k, :c, :q, :a)"),
                    {
                        "o": owner,
                        "p": provider_order_id,
                        "k": pack.id,
                        "c": currency,
                        "q": pack.credits,
                        "a": amount,
                    },
                )
        except DBAPIError as exc:
            if _is(exc, "pack_price_mismatch"):
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, "That option is not available right now.", status_code=422
                ) from None
            raise

    async def refund_order(
        self, provider_order_id: str, refund_id: str, amount_minor: int, currency: str
    ) -> Refunded | None:
        """Takes back the credits a Razorpay refund pays for, once per refund id. The balance may go below
        zero (a debt: new spends are refused until a purchase pays it off). None when the order is unknown
        or was never paid, or the refund is in another currency than the order."""
        try:
            async with self._db.system_session(SystemOperation.CREDITS) as conn:
                row: Any = (
                    (
                        await conn.execute(
                            text("select * from public.credit_order_refund_checked(:p, :r, :a, :c)"),
                            {"p": provider_order_id, "r": refund_id, "a": amount_minor, "c": currency},
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            if _is(exc, "order_not_found") or _is(exc, "order_not_paid"):
                return None
            if _is(exc, "currency_mismatch"):
                logger.warning("refund_currency_mismatch")
                return None
            raise
        refunded = Refunded(row["o_owner"], int(row["o_removed"]), bool(row["o_new"]))
        if refunded.newly_refunded:
            logger.info("credits_refunded credits=%d", refunded.credits_removed)
        return refunded

    async def record_event(
        self, event_id: str, event_type: str, provider_order_id: str | None, payment_id: str | None
    ) -> bool:
        """Writes the audit row for a payment notice (ids only). True when the notice is new."""
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            return bool(
                (
                    await conn.execute(
                        text("select public.credit_event_record(:e, :t, :o, :p)"),
                        {"e": event_id[:200], "t": event_type[:80], "o": provider_order_id, "p": payment_id},
                    )
                ).scalar_one()
            )

    async def signup_credits(self) -> int:
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            return int((await conn.execute(text("select public.credit_settings_get()"))).scalar_one())

    async def set_signup_credits(self, credits: int) -> int:
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            return int(
                (
                    await conn.execute(text("select public.credit_settings_set(:c)"), {"c": credits})
                ).scalar_one()
            )

    # ── Google Play ─────────────────────────────────────────────────────────────────────────────────
    async def play_products(self) -> dict[str, str]:
        """pack id -> Play product id, from credit_settings (the one place the mapping lives)."""
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            raw = (await conn.execute(text("select public.credit_play_products_get()"))).scalar_one()
        items = json.loads(raw) if isinstance(raw, str) else raw
        return {str(k): str(v) for k, v in items.items()}

    async def play_apply(
        self, owner: uuid.UUID, order_id: str, token_hash: str, pack_id: str, product_id: str
    ) -> PlayCredited:
        """Adds a Google purchase's reports once per Google order id and per token (a replay adds nothing).
        A purchase
        that belongs to another account, or reuses a token for another order, is refused."""
        try:
            async with self._db.system_session(SystemOperation.CREDITS) as conn:
                row: Any = (
                    (
                        await conn.execute(
                            text("select * from public.credit_play_purchase_apply(:o, :id, :h, :k, :p)"),
                            {"o": owner, "id": order_id, "h": token_hash, "k": pack_id, "p": product_id},
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            if (
                _is(exc, "order_owner_mismatch")
                or _is(exc, "pack_unknown")
                or _is(exc, "credit_orders_play_token_key")
            ):
                raise AppError(
                    ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400
                ) from None
            raise
        credited = PlayCredited(row["o_owner"], int(row["o_quantity"]), bool(row["o_new"]))
        if credited.newly_credited:
            logger.info("credits_purchased provider=google_play credits=%d", credited.quantity)
        return credited

    async def play_void(self, order_id: str, void_id: str) -> Refunded | None:
        """Takes back the reports of a voided Google purchase, once per void id (same maths as a Razorpay
        refund).
        None when the order is unknown or was never paid."""
        try:
            async with self._db.system_session(SystemOperation.CREDITS) as conn:
                row: Any = (
                    (
                        await conn.execute(
                            text("select * from public.credit_play_purchase_void(:o, :v)"),
                            {"o": order_id, "v": void_id},
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            if _is(exc, "order_not_found") or _is(exc, "order_not_paid"):
                return None
            raise
        refunded = Refunded(row["o_owner"], int(row["o_removed"]), bool(row["o_new"]))
        if refunded.newly_refunded:
            logger.info("credits_refunded provider=google_play credits=%d", refunded.credits_removed)
        return refunded

    async def play_event(
        self, event_id: str, event_type: str, order_id: str | None, token_hash: str | None
    ) -> bool:
        async with self._db.system_session(SystemOperation.CREDITS) as conn:
            return bool(
                (
                    await conn.execute(
                        text("select public.credit_play_event_record(:e, :t, :o, :h)"),
                        {"e": event_id[:200], "t": event_type[:80], "o": order_id, "h": token_hash},
                    )
                ).scalar_one()
            )
