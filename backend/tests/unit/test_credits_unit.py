"""Credits without a database: signature checks, the Razorpay calls, and the service's rules (what it will and will not
credit, two currencies, refunds and debt, the buy switch, calm messages, no secrets in logs). The ledger here is an
in-memory copy of the database rules; the real functions are tested against Postgres in
tests/integration/test_credits.py and supabase/tests/database."""

import hashlib
import hmac
import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.credits.ledger import Pack, PaidOrder, Refunded
from app.credits.razorpay import (
    PaymentInfo,
    RazorpayOrders,
    checkout_signature_ok,
    webhook_signature_ok,
)
from app.credits.service import CreditService
from app.schemas.credits import ConfirmPayment, NewOrder
from app.schemas.errors import ErrorCode

SECRET = SecretStr("unit-secret-0123456789")
WEBHOOK = SecretStr("unit-webhook-0123456789")
# The final prices: minor units (paise, cents), each pack with its own fixed price per currency.
PACKS = [
    Pack("pack_1", 1, "Single", {"INR": 9900, "USD": 699}),
    Pack("pack_5", 5, "Family", {"INR": 44900, "USD": 2499}),
    Pack("pack_20", 20, "Care", {"INR": 149900, "USD": 7999}),
]


def mac(secret: SecretStr, message: bytes) -> str:
    return hmac.new(secret.get_secret_value().encode(), message, hashlib.sha256).hexdigest()


def test_the_checkout_signature_is_order_pipe_payment() -> None:
    good = mac(SECRET, b"order_A|pay_B")
    assert checkout_signature_ok("order_A", "pay_B", good, SECRET)
    assert not checkout_signature_ok("order_A", "pay_C", good, SECRET)
    assert not checkout_signature_ok("order_A", "pay_B", good, SecretStr("another-secret-value"))


def test_the_webhook_signature_covers_the_raw_body() -> None:
    body = json.dumps({"event": "payment.captured"}).encode()
    assert webhook_signature_ok(body, mac(SECRET, body), SECRET)
    assert not webhook_signature_ok(body + b" ", mac(SECRET, body), SECRET)


@pytest.mark.anyio
@pytest.mark.parametrize(("amount", "currency"), [(9900, "INR"), (699, "USD")])
async def test_an_order_is_created_with_basic_auth_the_amount_and_the_currency(
    amount: int, currency: str
) -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"].startswith("Basic ")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "order_XYZ123"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        order = await RazorpayOrders("rzp_test_abcdef", SECRET, client).create_order(
            amount, currency, "jenny-1"
        )
    assert order == "order_XYZ123" and seen["auth"]
    assert seen["body"] == {"amount": amount, "currency": currency, "receipt": "jenny-1"}


@pytest.mark.anyio
async def test_a_provider_failure_is_a_calm_503() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"description": "secret detail"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(AppError) as failed:
            await RazorpayOrders("rzp_test_abcdef", SECRET, client).create_order(9900, "INR", "r")
    assert failed.value.status_code == 503 and failed.value.code == ErrorCode.PAYMENTS_UNAVAILABLE
    assert "secret" not in str(failed.value)


@pytest.mark.anyio
async def test_when_razorpay_refuses_a_usd_order_the_message_is_about_the_currency_only() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "error": {"code": "BAD_REQUEST_ERROR", "description": "International payments not enabled"}
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        gateway = RazorpayOrders("rzp_test_abcdef", SECRET, client)
        with pytest.raises(AppError) as refused:
            await gateway.create_order(699, "USD", "r")
        assert refused.value.code == ErrorCode.PAYMENTS_CURRENCY_UNAVAILABLE
        assert refused.value.message == "Payments in this currency are not available right now."
        assert "nternational" not in refused.value.message and "Razorpay" not in refused.value.message
        # the same 400 for an INR order is not a currency problem
        with pytest.raises(AppError) as other:
            await gateway.create_order(9900, "INR", "r")
        assert other.value.code == ErrorCode.PAYMENTS_UNAVAILABLE


@pytest.mark.anyio
async def test_a_payment_is_looked_up_at_razorpay_with_basic_auth() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"], seen["auth"] = request.url.path, request.headers["authorization"].startswith("Basic ")
        return httpx.Response(
            200, json={"status": "captured", "amount": 2499, "currency": "USD", "order_id": "order_A"}
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        info = await RazorpayOrders("rzp_test_abcdef", SECRET, client).fetch_payment("pay_Z1")
    assert info == PaymentInfo("captured", 2499, "USD", "order_A")
    assert seen == {"path": "/v1/payments/pay_Z1", "auth": True}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(404, json={}),
        httpx.Response(200, json={"status": "captured", "amount": 100}),  # no currency
        httpx.Response(200, json={"status": "captured", "currency": "INR"}),  # no amount
        httpx.Response(200, text="no"),
    ],
)
async def test_a_payment_lookup_that_fails_or_is_malformed_is_a_calm_503(response: httpx.Response) -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: response)) as client:
        with pytest.raises(AppError) as failed:
            await RazorpayOrders("rzp_test_abcdef", SECRET, client).fetch_payment("pay_Z1")
    assert failed.value.status_code == 503


class NoLedger:
    """Any ledger call is a bug in these tests."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"unexpected ledger call: {name}")


@pytest.mark.anyio
async def test_without_payment_keys_buying_is_unavailable_and_never_touches_the_ledger() -> None:
    service = CreditService(NoLedger(), payments_enabled=True)  # type: ignore[arg-type]
    assert not service.can_buy
    user = CurrentUser(uuid.uuid4())
    with pytest.raises(AppError) as unavailable:
        await service.create_order(user, NewOrder(pack_id="pack_1", currency="INR"))
    assert unavailable.value.status_code == 503
    confirm = ConfirmPayment(
        razorpay_order_id="order_A12345", razorpay_payment_id="pay_B12345", razorpay_signature="ab" * 16
    )
    with pytest.raises(AppError) as no_keys:
        await service.confirm(user, confirm)
    assert no_keys.value.status_code == 503
    with pytest.raises(AppError):
        await service.webhook(b"{}", "ab")


# ── an in-memory copy of the database rules ─────────────────────────────────────────────────────
@dataclass
class Order:
    owner: uuid.UUID
    pack: Pack
    currency: str
    paid: bool = False
    refunded_minor: int = 0
    credits_taken: int = 0

    @property
    def price(self) -> int:
        return self.pack.prices[self.currency]


@dataclass
class FakeLedger:
    """Mirrors credits_apply / credit_order_mark_paid_checked / credit_order_refund_checked: refs are unique, only a
    spend is refused below zero, a refund may leave a debt, amounts and currencies must match the order."""

    rows: list[tuple[uuid.UUID, int, str, str]] = field(default_factory=list)
    orders: dict[str, Order] = field(default_factory=dict)
    refunds: set[str] = field(default_factory=set)
    events: list[tuple[str, str]] = field(default_factory=list)
    packs_read: int = 0

    def seed(self, owner: uuid.UUID, credits: int) -> None:
        self.rows.append((owner, credits, "signup", "signup"))

    async def balance(self, owner: uuid.UUID) -> int:
        return sum(d for o, d, _, _ in self.rows if o == owner)

    async def history(self, owner: uuid.UUID, limit: int = 20) -> list[Any]:
        return []

    async def packs(self) -> list[Pack]:
        self.packs_read += 1
        return PACKS

    async def create_pack_order(self, owner: uuid.UUID, order_id: str, pack: Pack, currency: str) -> None:
        self.orders[order_id] = Order(owner, pack, currency)

    async def order_owner(self, order_id: str) -> uuid.UUID | None:
        return self.orders[order_id].owner if order_id in self.orders else None

    async def spend(self, owner: uuid.UUID, ref: str) -> None:
        if await self.balance(owner) - 1 < 0:
            raise AppError(
                ErrorCode.INSUFFICIENT_CREDITS, "You are out of reports. Your case is saved.", status_code=402
            )
        self.rows.append((owner, -1, "analysis", ref))

    async def mark_paid(
        self, order_id: str, payment_id: str, amount_minor: int, currency: str
    ) -> PaidOrder | None:
        order = self.orders.get(order_id)
        if order is None:
            return None
        if currency != order.currency or amount_minor != order.price:
            raise AppError(
                ErrorCode.PAYMENT_INVALID, "That payment does not match the order.", status_code=400
            )
        if order.paid:
            return PaidOrder(order.owner, order.pack.credits, False)
        order.paid = True
        self.rows.append((order.owner, order.pack.credits, "purchase", f"order:{order_id}"))
        return PaidOrder(order.owner, order.pack.credits, True)

    async def refund_order(
        self, order_id: str, refund_id: str, amount_minor: int, currency: str
    ) -> Refunded | None:
        order = self.orders.get(order_id)
        if order is None or not order.paid or currency != order.currency:
            return None
        if refund_id in self.refunds:
            return Refunded(order.owner, 0, False)
        self.refunds.add(refund_id)
        order.refunded_minor = min(order.refunded_minor + amount_minor, order.price)
        take = max(order.pack.credits * order.refunded_minor // order.price - order.credits_taken, 0)
        order.credits_taken += take
        if take:
            self.rows.append((order.owner, -take, "refund", f"payment_refund:{refund_id}"))
        return Refunded(order.owner, take, True)

    async def record_event(
        self, event_id: str, kind: str, order_id: str | None, payment_id: str | None
    ) -> bool:
        new = (event_id, kind) not in self.events
        self.events.append((event_id, kind))
        return new


class FakeRazorpay:
    def __init__(self) -> None:
        self.created: list[tuple[int, str]] = []
        self.payments: dict[str, PaymentInfo] = {}
        self.lookups = 0

    async def create_order(self, amount_minor: int, currency: str, receipt: str) -> str:
        self.created.append((amount_minor, currency))
        return f"order_UNIT{len(self.created):06d}"

    async def fetch_payment(self, payment_id: str) -> PaymentInfo:
        self.lookups += 1
        return self.payments.get(payment_id) or PaymentInfo("failed", 0, "INR", None)


def shop(*, enabled: bool = True) -> tuple[CreditService, FakeLedger, FakeRazorpay, CurrentUser]:
    ledger, razor, user = FakeLedger(), FakeRazorpay(), CurrentUser(uuid.uuid4())
    ledger.seed(user.user_id, 1)
    service = CreditService(
        ledger,  # type: ignore[arg-type]
        payments_enabled=enabled,
        key_id="rzp_test_abcdef",
        key_secret=SECRET,
        webhook_secret=WEBHOOK,
        orders=razor,
    )
    return service, ledger, razor, user


def confirm_body(order_id: str, payment_id: str) -> ConfirmPayment:
    return ConfirmPayment(
        razorpay_order_id=order_id,
        razorpay_payment_id=payment_id,
        razorpay_signature=mac(SECRET, f"{order_id}|{payment_id}".encode()),
    )


def hook(
    event: str,
    order_id: str,
    payment_id: str,
    amount: int,
    refund: tuple[str, int] | None = None,
    currency: str = "INR",
) -> bytes:
    entity = {"id": payment_id, "order_id": order_id, "amount": amount, "currency": currency}
    payload: dict[str, Any] = {"payment": {"entity": entity}}
    if refund:
        payload["refund"] = {"entity": {"id": refund[0], "amount": refund[1], "payment_id": payment_id}}
    return json.dumps({"event": event, "payload": payload}).encode()


async def send(service: CreditService, raw: bytes, event_id: str | None = None) -> bool:
    return await service.webhook(raw, mac(WEBHOOK, raw), event_id)


async def bought(
    service: CreditService,
    razor: FakeRazorpay,
    user: CurrentUser,
    pack_id: str = "pack_5",
    currency: str = "INR",
) -> tuple[str, str]:
    """An order that Razorpay reports as captured; nothing is credited yet."""
    order = await service.create_order(user, NewOrder(pack_id=pack_id, currency=currency))  # type: ignore[arg-type]
    payment = f"pay_{uuid.uuid4().hex[:14]}"
    razor.payments[payment] = PaymentInfo("captured", order.amount_minor, order.currency, order.order_id)
    return order.order_id, payment


# ── the buy switch, the packs and the two price lists ───────────────────────────────────────────
@pytest.mark.anyio
async def test_the_buy_switch_off_refuses_new_orders_without_calling_razorpay_but_still_lists_the_plans() -> (
    None
):
    service, _, razor, user = shop(enabled=False)
    assert not service.can_buy
    summary = await service.summary(user)
    assert summary.can_buy is False and [p.id for p in summary.packs] == ["pack_1", "pack_5", "pack_20"]
    with pytest.raises(AppError) as refused:
        await service.create_order(user, NewOrder(pack_id="pack_1", currency="INR"))
    assert refused.value.status_code == 503 and razor.created == []


@pytest.mark.anyio
async def test_the_summary_lists_both_price_lists_from_the_ledger() -> None:
    service, _, _, user = shop()
    summary = await service.summary(user)
    got = [(p.id, p.credits, p.label, p.prices.INR, p.prices.USD) for p in summary.packs]
    assert got == [
        ("pack_1", 1, "Single", 9900, 699),
        ("pack_5", 5, "Family", 44900, 2499),
        ("pack_20", 20, "Care", 149900, 7999),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("pack_id", "currency", "amount", "credits"),
    [
        ("pack_1", "INR", 9900, 1),
        ("pack_5", "INR", 44900, 5),
        ("pack_20", "INR", 149900, 20),
        ("pack_1", "USD", 699, 1),
        ("pack_5", "USD", 2499, 5),
        ("pack_20", "USD", 7999, 20),
    ],
)
async def test_each_of_the_six_prices_is_the_amount_razorpay_is_asked_for(
    pack_id: str, currency: str, amount: int, credits: int
) -> None:
    service, ledger, razor, user = shop()
    order = await service.create_order(user, NewOrder(pack_id=pack_id, currency=currency))  # type: ignore[arg-type]
    assert (order.amount_minor, order.currency, order.quantity) == (amount, currency, credits)
    assert order.key_id == "rzp_test_abcdef"
    assert razor.created == [
        (amount, currency)
    ]  # the pack's own price, never converted from the other currency
    assert ledger.orders[order.order_id].currency == currency


@pytest.mark.anyio
async def test_an_unknown_pack_is_refused_calmly_and_creates_nothing() -> None:
    service, ledger, razor, user = shop()
    with pytest.raises(AppError) as refused:
        await service.create_order(user, NewOrder(pack_id="pack_999", currency="INR"))
    assert refused.value.status_code == 422 and razor.created == [] and ledger.orders == {}


def test_a_pack_id_is_a_short_slug_and_the_currency_is_inr_or_usd() -> None:
    for bad in ("", "PACK", "pack 1", "a" * 31, "pack-1"):
        with pytest.raises(ValueError):
            NewOrder(pack_id=bad, currency="INR")
    for bad_currency in ("EUR", "inr", "", "GBP"):
        with pytest.raises(ValueError):
            NewOrder(pack_id="pack_1", currency=bad_currency)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        NewOrder(pack_id="pack_1")  # type: ignore[call-arg]  # a currency is always chosen


@pytest.mark.anyio
async def test_the_summary_never_shows_a_negative_balance() -> None:
    service, ledger, _, user = shop()
    ledger.rows.append((user.user_id, -7, "refund", "payment_refund:x"))
    assert await ledger.balance(user.user_id) == -6
    assert (await service.summary(user)).balance == 0


# ── the browser's confirmation: never trusted on its own ────────────────────────────────────────
@pytest.mark.anyio
@pytest.mark.parametrize("currency", ["INR", "USD"])
async def test_confirm_adds_credits_only_when_razorpay_says_captured_and_only_once(currency: str) -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user, currency=currency)
    paid = await service.confirm(user, confirm_body(order_id, payment))
    assert (paid.balance, paid.added) == (6, 5)
    again = await service.confirm(user, confirm_body(order_id, payment))
    assert (again.balance, again.added) == (6, 0)
    assert await ledger.balance(user.user_id) == 6


@pytest.mark.anyio
@pytest.mark.parametrize("status", ["created", "authorized", "failed", "refunded"])
async def test_confirm_adds_nothing_when_the_payment_is_not_captured(status: str) -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user)
    razor.payments[payment] = PaymentInfo(status, 44900, "INR", order_id)
    with pytest.raises(AppError) as refused:
        await service.confirm(user, confirm_body(order_id, payment))
    assert refused.value.status_code == 400 and await ledger.balance(user.user_id) == 1


@pytest.mark.anyio
async def test_confirm_adds_nothing_for_a_wrong_signature_another_persons_order_or_another_orders_payment() -> (
    None
):
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user)
    forged = ConfirmPayment(
        razorpay_order_id=order_id, razorpay_payment_id=payment, razorpay_signature="0" * 64
    )
    with pytest.raises(AppError):
        await service.confirm(user, forged)
    assert razor.lookups == 0  # a bad signature is refused before Razorpay is asked anything
    with pytest.raises(AppError):
        await service.confirm(CurrentUser(uuid.uuid4()), confirm_body(order_id, payment))
    razor.payments[payment] = PaymentInfo("captured", 44900, "INR", "order_SOMEONEELSE")
    with pytest.raises(AppError):
        await service.confirm(user, confirm_body(order_id, payment))
    assert await ledger.balance(user.user_id) == 1


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("pack_id", "ordered", "paid_amount", "paid_currency"),
    [
        ("pack_5", "INR", 100, "INR"),  # a smaller amount
        ("pack_5", "INR", 2499, "USD"),  # the USD price, in the other currency
        ("pack_5", "INR", 44900, "USD"),  # the right number, the wrong currency
        ("pack_5", "USD", 2499, "INR"),  # the USD number paid as rupees
        ("pack_5", "USD", 44900, "USD"),  # the INR number paid as dollars
    ],
)
async def test_confirm_refuses_a_wrong_amount_or_a_wrong_currency(
    pack_id: str, ordered: str, paid_amount: int, paid_currency: str
) -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user, pack_id, ordered)
    razor.payments[payment] = PaymentInfo("captured", paid_amount, paid_currency, order_id)
    with pytest.raises(AppError) as refused:
        await service.confirm(user, confirm_body(order_id, payment))
    assert refused.value.status_code == 400 and await ledger.balance(user.user_id) == 1
    assert ledger.orders[order_id].paid is False


@pytest.mark.anyio
async def test_confirm_still_works_after_the_switch_is_turned_off_for_a_payment_already_made() -> None:
    on, ledger, razor, user = shop()
    order_id, payment = await bought(on, razor, user)
    off = CreditService(
        ledger,  # type: ignore[arg-type]
        payments_enabled=False,
        key_id="rzp_test_abcdef",
        key_secret=SECRET,
        webhook_secret=WEBHOOK,
        orders=razor,
    )
    assert not off.can_buy
    assert (await off.confirm(user, confirm_body(order_id, payment))).added == 5


# ── the signed webhook ──────────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_a_forged_or_unsigned_webhook_changes_nothing() -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user)
    raw = hook("payment.captured", order_id, payment, 44900)
    assert await service.webhook(raw, "0" * 64) is False
    assert await service.webhook(raw, None) is False
    assert await service.webhook(b"not json", mac(WEBHOOK, b"not json")) is False
    assert await ledger.balance(user.user_id) == 1 and ledger.events == []


@pytest.mark.anyio
@pytest.mark.parametrize(("currency", "amount"), [("INR", 44900), ("USD", 2499)])
async def test_a_captured_notice_and_the_browser_confirmation_credit_once_in_either_order(
    currency: str, amount: int
) -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user, currency=currency)
    raw = hook("payment.captured", order_id, payment, amount, currency=currency)
    assert await send(service, raw, "evt_1") and await send(service, raw, "evt_1")
    assert await ledger.balance(user.user_id) == 6
    assert (await service.confirm(user, confirm_body(order_id, payment))).added == 0
    assert await send(service, hook("order.paid", order_id, payment, amount, currency=currency), "evt_2")
    assert await ledger.balance(user.user_id) == 6


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("amount", "currency"),
    [(100, "INR"), (2499, "INR"), (44900, "USD"), (2499, "EUR"), (44900, "")],
)
async def test_a_notice_with_the_wrong_amount_or_currency_adds_nothing_but_is_acknowledged(
    amount: int, currency: str
) -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user)  # an INR order of 44900 paise
    # acknowledged (200), so Razorpay does not retry something that can never succeed
    assert await send(
        service, hook("payment.captured", order_id, payment, amount, currency=currency), "evt_x"
    )
    assert await ledger.balance(user.user_id) == 1 and ledger.orders[order_id].paid is False


@pytest.mark.anyio
async def test_a_notice_for_an_unknown_order_is_acknowledged_and_ignored() -> None:
    service, ledger, _, user = shop()
    assert await send(service, hook("payment.captured", "order_NOPE12", "pay_X12345", 9900), "evt_x") is True
    assert await ledger.balance(user.user_id) == 1


@pytest.mark.anyio
async def test_a_failed_or_cancelled_payment_adds_nothing_and_is_only_recorded() -> None:
    service, ledger, razor, user = shop()
    order_id, _ = await bought(service, razor, user)
    assert await send(service, hook("payment.failed", order_id, "pay_FAILED12", 44900), "evt_f") is True
    assert await ledger.balance(user.user_id) == 1 and ledger.orders[order_id].paid is False
    assert ledger.events == [("evt_f", "payment.failed")]


@pytest.mark.anyio
async def test_events_the_service_does_not_handle_are_acknowledged_without_a_trace() -> None:
    service, ledger, _, _ = shop()
    assert await send(service, json.dumps({"event": "settlement.processed", "payload": {}}).encode()) is True
    assert ledger.events == []


@pytest.mark.anyio
async def test_a_notice_without_an_event_id_is_recorded_under_a_hash_of_its_body() -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user)
    await send(service, hook("payment.captured", order_id, payment, 44900))
    assert len(ledger.events) == 1 and ledger.events[0][0].startswith("body:")


# ── refunds and debt (INR and USD) ──────────────────────────────────────────────────────────────
PRICE = {"INR": 44900, "USD": 2499}


async def paid_and_spent(
    service: CreditService, ledger: FakeLedger, razor: FakeRazorpay, user: CurrentUser, currency: str = "INR"
) -> tuple[str, str]:
    order_id, payment = await bought(service, razor, user, currency=currency)
    await send(
        service, hook("payment.captured", order_id, payment, PRICE[currency], currency=currency), "evt_pay"
    )
    for i in range(6):
        await ledger.spend(user.user_id, f"run:{i}")
    assert await ledger.balance(user.user_id) == 0
    return order_id, payment


@pytest.mark.anyio
@pytest.mark.parametrize("currency", ["INR", "USD"])
async def test_a_refund_takes_the_credits_back_once_and_can_leave_a_debt(currency: str) -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await paid_and_spent(service, ledger, razor, user, currency)
    raw = hook("refund.processed", order_id, payment, PRICE[currency], ("rfnd_1", PRICE[currency]), currency)
    assert await send(service, raw, "evt_r1") and await send(service, raw, "evt_r1b")
    assert await ledger.balance(user.user_id) == -5  # a debt, once
    assert (await service.summary(user)).balance == 0  # the person sees 0
    with pytest.raises(AppError) as blocked:
        await ledger.spend(user.user_id, "run:new")  # new reports are blocked
    assert blocked.value.status_code == 402


@pytest.mark.anyio
@pytest.mark.parametrize("currency", ["INR", "USD"])
async def test_a_purchase_pays_the_debt_first_and_spending_resumes_when_it_is_positive(currency: str) -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await paid_and_spent(service, ledger, razor, user, currency)
    raw = hook("refund.processed", order_id, payment, PRICE[currency], ("rfnd_1", PRICE[currency]), currency)
    await send(service, raw, "evt_r1")
    small, small_pay = await bought(service, razor, user, "pack_1", currency)
    await service.confirm(user, confirm_body(small, small_pay))
    assert await ledger.balance(user.user_id) == -4
    with pytest.raises(AppError):
        await ledger.spend(user.user_id, "run:still-blocked")
    big, big_pay = await bought(service, razor, user, "pack_5", currency)
    await service.confirm(user, confirm_body(big, big_pay))
    assert await ledger.balance(user.user_id) == 1  # -4 + 5
    await ledger.spend(user.user_id, "run:ok-again")
    assert await ledger.balance(user.user_id) == 0


@pytest.mark.anyio
async def test_partial_and_repeated_inr_refunds_add_up_and_never_take_more_than_the_order() -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user)
    await send(service, hook("payment.captured", order_id, payment, 44900), "evt_pay")
    steps = [
        ("r1", 8980, 5),
        ("r2", 8980, 4),
        ("r2", 8980, 4),
        ("r3", 4000, 4),
        ("r4", 999999, 1),
        ("r5", 100, 1),
    ]
    for refund_id, amount, expected_balance in steps:  # r2 arrives twice: the second one changes nothing
        raw = hook("refund.processed", order_id, payment, 44900, (refund_id, amount))
        await send(service, raw, f"evt_{refund_id}")
        assert await ledger.balance(user.user_id) == expected_balance, refund_id
    assert ledger.orders[order_id].credits_taken == 5  # never more than the order's reports


@pytest.mark.anyio
async def test_partial_and_repeated_usd_refunds_add_up_and_never_take_more_than_the_order() -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user, currency="USD")
    await send(service, hook("payment.captured", order_id, payment, 2499, currency="USD"), "evt_pay")
    # $5.00 -> 1 report; the same refund again -> nothing; $3.00 more -> still 1; $4.00 more -> 2; the rest -> 5
    steps = [("u1", 500, 5), ("u1", 500, 5), ("u2", 300, 5), ("u3", 400, 4), ("u4", 999999, 1), ("u5", 50, 1)]
    for refund_id, amount, expected_balance in steps:
        raw = hook("refund.processed", order_id, payment, 2499, (refund_id, amount), "USD")
        await send(service, raw, f"evt_{refund_id}")
        assert await ledger.balance(user.user_id) == expected_balance, (refund_id, amount)
    assert ledger.orders[order_id].credits_taken == 5


@pytest.mark.anyio
async def test_a_refund_in_the_wrong_currency_takes_nothing() -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user, currency="USD")
    await send(service, hook("payment.captured", order_id, payment, 2499, currency="USD"), "evt_pay")
    raw = hook("refund.processed", order_id, payment, 2499, ("rfnd_wrong", 2499), "INR")
    assert await send(service, raw, "evt_wrong") is True
    assert await ledger.balance(user.user_id) == 6


@pytest.mark.anyio
async def test_a_refund_for_an_unpaid_or_unknown_order_takes_nothing() -> None:
    service, ledger, razor, user = shop()
    order_id, payment = await bought(service, razor, user)  # created, never paid
    await send(service, hook("refund.processed", order_id, payment, 44900, ("rfnd_x", 44900)), "evt_a")
    await send(service, hook("refund.processed", "order_NOPE12", "pay_X12345", 100, ("rfnd_y", 100)), "evt_b")
    assert await ledger.balance(user.user_id) == 1


# ── calm messages and no secrets in logs ────────────────────────────────────────────────────────
CODE_LIKE = re.compile(
    r"[A-Z]{2,}_[A-Z_]{2,}|\b[A-Z]{2}\d{3}\b|\berr(or)?[:_ ]\d+|rzp_|order_|pay_|Traceback|SQL"
)


@pytest.mark.anyio
async def test_every_refusal_a_person_can_trigger_is_a_calm_sentence_without_codes_or_ids() -> None:
    service, _, razor, user = shop()
    order_id, payment = await bought(service, razor, user)
    off, _, _, off_user = shop(enabled=False)
    forged = ConfirmPayment(
        razorpay_order_id=order_id, razorpay_payment_id=payment, razorpay_signature="0" * 64
    )
    razor.payments["pay_WRONGCUR1"] = PaymentInfo("captured", 44900, "USD", order_id)
    attempts = [
        service.create_order(user, NewOrder(pack_id="pack_999", currency="INR")),
        off.create_order(off_user, NewOrder(pack_id="pack_1", currency="USD")),
        service.confirm(user, forged),
        service.confirm(CurrentUser(uuid.uuid4()), confirm_body(order_id, payment)),
        service.confirm(user, confirm_body(order_id, "pay_NEVERPAID1")),
        service.confirm(user, confirm_body(order_id, "pay_WRONGCUR1")),
    ]
    messages = []
    for attempt in attempts:
        with pytest.raises(AppError) as refused:
            await attempt
        messages.append(refused.value.message)
    messages.append(await _currency_refusal_message())  # Razorpay refusing a USD order
    assert len(messages) == 7
    for message in messages:
        assert message.endswith(".") and not CODE_LIKE.search(message), message


async def _currency_refusal_message() -> str:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(400, json={}))
    ) as client:
        with pytest.raises(AppError) as refused:
            await RazorpayOrders("rzp_test_abcdef", SECRET, client).create_order(699, "USD", "r")
    return refused.value.message


@pytest.mark.anyio
async def test_a_whole_purchase_and_refund_logs_no_secret_and_no_signature(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    service, _, razor, user = shop()
    order_id, payment = await bought(service, razor, user, currency="USD")
    good = confirm_body(order_id, payment)
    bad = ConfirmPayment(razorpay_order_id=order_id, razorpay_payment_id=payment, razorpay_signature="0" * 64)
    with pytest.raises(AppError):
        await service.confirm(user, bad)
    await service.confirm(user, good)
    raw = hook("refund.processed", order_id, payment, 2499, ("rfnd_1", 2499), "USD")
    await send(service, raw, "evt_1")
    await service.webhook(raw, "f" * 64)
    seen = caplog.text
    for secret in (
        SECRET.get_secret_value(),
        WEBHOOK.get_secret_value(),
        good.razorpay_signature,
        mac(WEBHOOK, raw),
    ):
        assert secret not in seen
