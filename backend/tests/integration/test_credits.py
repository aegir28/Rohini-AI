"""Credits on real Postgres: the signup grant, spending, refunds, buying packs (checkout confirmation and webhook),
payment refunds and debt, the buy switch, and the administrators' tools. Money tests use a fake Razorpay gateway; no
request leaves the machine."""

import hashlib
import hmac
import json
import re
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.core.errors import AppError
from app.credits.ledger import CreditLedger
from app.credits.razorpay import PaymentInfo, currency_unavailable
from app.credits.service import CreditService
from app.db.database import Database
from app.main import create_app
from tests.integration.conftest import Admin
from tests.integration.test_cases_and_documents import HMAC, MakeUser
from tests.support import ISSUER, StaticKeyProvider, claims, make_keypair, mint

pytestmark = [pytest.mark.integration, pytest.mark.anyio]

KEY_SECRET = SecretStr("test-key-secret-0123456789")
WEBHOOK_SECRET = SecretStr("test-webhook-secret-0123456789")
HOOK = "/api/v1/payments/razorpay/webhook"
# The packs the migrations install (the final prices): id -> (reports, {currency: price in minor units})
PACKS = {
    "pack_1": (1, {"INR": 9900, "USD": 699}),
    "pack_5": (5, {"INR": 44900, "USD": 2499}),
    "pack_20": (20, {"INR": 149900, "USD": 7999}),
}
CODE_LIKE = re.compile(r"[A-Z]{2,}_[A-Z_]{2,}|\b[A-Z]{2}\d{3}\b|rzp_|order_|pay_|Traceback|SQL")


class FakeOrders:
    """Razorpay's side: creates orders and says what became of a payment."""

    def __init__(self) -> None:
        self.count = 0
        self.payments: dict[str, PaymentInfo] = {}
        self.refuse_usd = False  # as when international payments are not enabled on the Razorpay account

    async def create_order(self, amount_minor: int, currency: str, receipt: str) -> str:
        if self.refuse_usd and currency == "USD":
            raise currency_unavailable()
        self.count += 1
        return f"order_TEST{self.count:08d}{uuid.uuid4().hex[:6]}"

    async def fetch_payment(self, payment_id: str) -> PaymentInfo:
        return self.payments.get(payment_id) or PaymentInfo("failed", 0, "INR", None)


class Shop:
    def __init__(
        self,
        client: httpx.AsyncClient,
        keys: Any,
        ledger: CreditLedger,
        admin_id: uuid.UUID,
        app: Any,
        razorpay: FakeOrders,
    ) -> None:
        self.client, self.keys, self.ledger, self.admin_id = client, keys, ledger, admin_id
        self.app, self.razorpay = app, razorpay

    def service(self, *, enabled: bool = True) -> CreditService:
        return CreditService(
            self.ledger,
            payments_enabled=enabled,
            key_id="rzp_test_abcdef",
            key_secret=KEY_SECRET,
            webhook_secret=WEBHOOK_SECRET,
            orders=self.razorpay,
        )

    def h(self, user: CurrentUser | uuid.UUID) -> dict[str, str]:
        uid = user.user_id if isinstance(user, CurrentUser) else user
        return {"Authorization": f"Bearer {mint(self.keys, claims(uid))}"}

    async def balance(self, user: CurrentUser) -> int:
        """What the person sees (never negative)."""
        r = await self.client.get("/api/v1/credits", headers=self.h(user))
        assert r.status_code == 200, r.text
        return int(r.json()["balance"])

    async def raw_balance(self, user: CurrentUser) -> int:
        """What the ledger holds (negative after a refund of spent credits)."""
        return await self.ledger.balance(user.user_id)

    async def order(
        self, user: CurrentUser, pack_id: str = "pack_5", currency: str = "INR"
    ) -> dict[str, Any]:
        r = await self.client.post(
            "/api/v1/credits/orders", json={"pack_id": pack_id, "currency": currency}, headers=self.h(user)
        )
        assert r.status_code == 201, r.text
        return r.json()  # type: ignore[no-any-return]

    def capture(self, order: dict[str, Any]) -> str:
        """Razorpay reports a payment for this order as captured; returns its id."""
        payment = f"pay_{uuid.uuid4().hex[:14]}"
        self.razorpay.payments[payment] = PaymentInfo(
            "captured", order["amount_minor"], order["currency"], order["order_id"]
        )
        return payment

    async def hook(
        self,
        event: str,
        order_id: str,
        payment_id: str,
        amount: int,
        *,
        refund: tuple[str, int] | None = None,
        event_id: str | None = None,
        currency: str = "INR",
    ) -> httpx.Response:
        raw = webhook_body(event, order_id, payment_id, amount, refund, currency)
        headers = {"X-Razorpay-Signature": sign(raw)}
        if event_id:
            headers["X-Razorpay-Event-Id"] = event_id
        return await self.client.post(HOOK, content=raw, headers=headers)

    async def pay(
        self, user: CurrentUser, pack_id: str = "pack_5", currency: str = "INR"
    ) -> tuple[dict[str, Any], str]:
        """A whole purchase: order, captured payment, signed webhook."""
        order = await self.order(user, pack_id, currency)
        payment = self.capture(order)
        done = await self.hook(
            "payment.captured", order["order_id"], payment, order["amount_minor"], currency=currency
        )
        assert done.status_code == 200
        return order, payment

    async def confirm(self, user: CurrentUser, order: dict[str, Any], payment: str) -> httpx.Response:
        body = {
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": payment,
            "razorpay_signature": checkout_signature(order["order_id"], payment),
        }
        return await self.client.post("/api/v1/credits/confirm", json=body, headers=self.h(user))


def checkout_signature(order_id: str, payment_id: str) -> str:
    mac = hmac.new(
        KEY_SECRET.get_secret_value().encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256
    )
    return mac.hexdigest()


def webhook_body(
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


def sign(raw: bytes) -> str:
    return hmac.new(WEBHOOK_SECRET.get_secret_value().encode(), raw, hashlib.sha256).hexdigest()


@pytest.fixture
async def shop(app_database_url: SecretStr, system_database_url: SecretStr) -> AsyncIterator[Shop]:
    keys = make_keypair("credits-key")
    admin_id = uuid.uuid4()
    settings = Settings(
        environment="test",
        database_url=app_database_url,
        system_database_url=system_database_url,
        supabase_jwt_issuer=ISSUER,
        audit_ip_hmac_secret=HMAC,
        admin_user_ids=[admin_id],
        _env_file=None,
    )
    app = create_app(settings, key_provider=StaticKeyProvider(keys))
    ledger = CreditLedger(app.state.database)
    razorpay = FakeOrders()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        store = Shop(client, keys, ledger, admin_id, app, razorpay)
        app.state.credits = store.service()
        yield store
    await app.state.database.dispose()


async def test_a_new_account_starts_with_exactly_one_credit(shop: Shop, make_user: MakeUser) -> None:
    user = await make_user()
    body = (await shop.client.get("/api/v1/credits", headers=shop.h(user))).json()
    assert body["balance"] == 1 and body["can_buy"] is True
    assert [e["reason"] for e in body["recent"]] == ["signup"]


async def test_the_packs_on_sale_come_from_the_database(
    shop: Shop, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    body = (await shop.client.get("/api/v1/credits", headers=shop.h(user))).json()
    assert {p["id"]: (p["credits"], p["prices"]) for p in body["packs"]} == PACKS
    assert [p["label"] for p in body["packs"]] == ["Single", "Family", "Care"]
    assert "price_inr" not in body and "max_per_order" not in body
    # change a price in credit_settings and the next order uses it: nothing is hard-coded
    packs = [{"id": "starter", "credits": 2, "label": "Two", "prices": {"INR": 19900, "USD": 999}}]
    try:
        await admin("update public.credit_settings set packs = cast(:p as jsonb)", {"p": json.dumps(packs)})
        inr = await shop.order(user, "starter", "INR")
        assert (inr["amount_minor"], inr["currency"], inr["quantity"]) == (19900, "INR", 2)
        usd = await shop.order(user, "starter", "USD")
        assert (usd["amount_minor"], usd["currency"], usd["quantity"]) == (999, "USD", 2)
        gone = await shop.client.post(
            "/api/v1/credits/orders", json={"pack_id": "pack_5", "currency": "INR"}, headers=shop.h(user)
        )
        assert gone.status_code == 422
    finally:
        defaults = [
            {"id": k, "credits": c, "label": label, "prices": prices}
            for (k, (c, prices)), label in zip(PACKS.items(), ["Single", "Family", "Care"], strict=True)
        ]
        await admin(
            "update public.credit_settings set packs = cast(:p as jsonb)", {"p": json.dumps(defaults)}
        )


async def test_spending_the_credit_once_then_the_next_start_is_refused(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    first, second = uuid.uuid4(), uuid.uuid4()
    assert await shop.ledger.spend(user.user_id, first, 1) == 0
    assert await shop.ledger.spend(user.user_id, first, 1) == 0  # the same run is never charged twice
    with pytest.raises(AppError) as refused:
        await shop.ledger.spend(user.user_id, second, 1)
    assert refused.value.status_code == 402 and refused.value.code == "INSUFFICIENT_CREDITS"
    assert await shop.balance(user) == 0


async def test_a_failed_run_gets_its_credit_back_exactly_once(shop: Shop, make_user: MakeUser) -> None:
    user = await make_user()
    run = uuid.uuid4()
    await shop.ledger.spend(user.user_id, run, 1)
    assert await shop.ledger.refund_run(run) == 1
    assert await shop.ledger.refund_run(run) == 0
    assert await shop.ledger.refund_run(uuid.uuid4()) == 0  # a run that was never charged
    assert await shop.balance(user) == 1


async def test_a_paid_order_adds_credits_once_whichever_notice_arrives_first(
    shop: Shop, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5")
    assert order["amount_minor"] == 44900 and order["quantity"] == 5 and order["key_id"] == "rzp_test_abcdef"
    payment = shop.capture(order)
    hook = await shop.hook("payment.captured", order["order_id"], payment, 44900, event_id="evt_cap_1")
    assert hook.status_code == 200 and await shop.balance(user) == 1 + 5
    again = await shop.confirm(user, order, payment)
    assert again.status_code == 200 and again.json() == {"balance": 6, "added": 0}
    hook2 = await shop.hook("payment.captured", order["order_id"], payment, 44900, event_id="evt_cap_1")
    assert hook2.status_code == 200 and await shop.balance(user) == 6
    purchases = await admin(
        "select count(*) as n from public.credit_ledger where owner_user_id = :o and reason = 'purchase'",
        {"o": user.user_id},
    )
    assert purchases[0]["n"] == 1  # one ledger row, however many notices
    events = await admin(
        "select count(*) as n from public.credit_payment_events where event_id = 'evt_cap_1'", {}
    )
    assert events[0]["n"] == 1  # the repeated notice is one audit row


async def test_the_browser_confirmation_adds_credits_and_a_bad_signature_does_not(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_1")
    payment = shop.capture(order)
    bad = {
        "razorpay_order_id": order["order_id"],
        "razorpay_payment_id": payment,
        "razorpay_signature": "0" * 64,
    }
    refused = await shop.client.post("/api/v1/credits/confirm", json=bad, headers=shop.h(user))
    assert refused.status_code == 400 and refused.json()["error"]["code"] == "PAYMENT_INVALID"
    assert not CODE_LIKE.search(refused.json()["error"]["message"])
    assert await shop.balance(user) == 1
    ok = await shop.confirm(user, order, payment)
    assert ok.status_code == 200 and ok.json() == {"balance": 2, "added": 1}


async def test_the_browser_alone_can_never_add_credits_the_payment_must_be_captured(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5")
    payment = f"pay_{uuid.uuid4().hex[:14]}"
    # Razorpay has not captured anything (unknown payment): a correctly signed confirmation adds nothing
    nothing = await shop.confirm(user, order, payment)
    assert nothing.status_code == 400 and await shop.balance(user) == 1
    # authorized but not captured yet: still nothing
    shop.razorpay.payments[payment] = PaymentInfo("authorized", 44900, "INR", order["order_id"])
    waiting = await shop.confirm(user, order, payment)
    assert waiting.status_code == 400 and await shop.balance(user) == 1
    # a captured payment for ANOTHER order cannot be used for this one
    shop.razorpay.payments[payment] = PaymentInfo("captured", 44900, "INR", "order_SOMEONEELSE")
    wrong = await shop.confirm(user, order, payment)
    assert wrong.status_code == 400 and await shop.balance(user) == 1
    # captured for a smaller amount: refused
    shop.razorpay.payments[payment] = PaymentInfo("captured", 100, "INR", order["order_id"])
    small = await shop.confirm(user, order, payment)
    assert small.status_code == 400 and await shop.balance(user) == 1
    # once Razorpay says captured for the right amount, it counts
    shop.razorpay.payments[payment] = PaymentInfo("captured", 44900, "INR", order["order_id"])
    ok = await shop.confirm(user, order, payment)
    assert ok.status_code == 200 and ok.json() == {"balance": 6, "added": 5}


async def test_someone_else_cannot_claim_a_payment(shop: Shop, make_user: MakeUser) -> None:
    buyer, other = await make_user(), await make_user()
    order = await shop.order(buyer)
    payment = shop.capture(order)
    r = await shop.confirm(other, order, payment)
    assert r.status_code == 400
    assert await shop.balance(other) == 1 and await shop.balance(buyer) == 1


async def test_the_webhook_needs_a_valid_signature_and_the_right_amount(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user)
    payment = shop.capture(order)
    raw = webhook_body("payment.captured", order["order_id"], payment, order["amount_minor"])
    forged = await shop.client.post(HOOK, content=raw, headers={"X-Razorpay-Signature": "0" * 64})
    assert forged.status_code == 400
    missing = await shop.client.post(HOOK, content=raw)
    assert missing.status_code == 400
    # the amount is not the order's: nothing is added, and the notice is acknowledged (a retry could never succeed)
    mismatch = await shop.hook("payment.captured", order["order_id"], payment, 100)
    assert mismatch.status_code == 200
    assert await shop.balance(user) == 1


async def test_a_failed_or_cancelled_payment_adds_nothing_and_is_recorded(
    shop: Shop, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    order = await shop.order(user)
    failed = await shop.hook(
        "payment.failed", order["order_id"], "pay_FAILED000001", 44900, event_id="evt_fail_1"
    )
    assert failed.status_code == 200
    again = await shop.hook(
        "payment.failed", order["order_id"], "pay_FAILED000001", 44900, event_id="evt_fail_1"
    )
    assert again.status_code == 200
    assert await shop.balance(user) == 1
    rows = await admin(
        "select count(*) as n from public.credit_payment_events"
        " where event_id = 'evt_fail_1' and event_type = 'payment.failed'",
        {},
    )
    assert rows[0]["n"] == 1
    status = await admin(
        "select status from public.credit_orders where provider_order_id = :o", {"o": order["order_id"]}
    )
    assert status[0]["status"] == "created"  # never became paid


async def test_a_refund_takes_the_credits_back_once_and_a_purchase_pays_off_the_debt(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order, payment = await shop.pay(user, "pack_5")
    assert await shop.raw_balance(user) == 6
    for _ in range(6):
        await shop.ledger.spend(user.user_id, uuid.uuid4(), 1)
    assert await shop.raw_balance(user) == 0
    refund = ("rfnd_" + uuid.uuid4().hex[:12], 44900)
    first = await shop.hook(
        "refund.processed", order["order_id"], payment, 44900, refund=refund, event_id="evt_ref_1"
    )
    assert first.status_code == 200
    again = await shop.hook(
        "refund.processed", order["order_id"], payment, 44900, refund=refund, event_id="evt_ref_1b"
    )
    assert again.status_code == 200
    assert await shop.raw_balance(user) == -5  # a debt, taken once
    assert await shop.balance(user) == 0  # the person sees 0
    with pytest.raises(AppError) as blocked:  # new reviews are blocked
        await shop.ledger.spend(user.user_id, uuid.uuid4(), 1)
    assert blocked.value.status_code == 402
    await shop.pay(user, "pack_1")  # -5 + 1: the debt is paid first
    assert await shop.raw_balance(user) == -4 and await shop.balance(user) == 0
    with pytest.raises(AppError):
        await shop.ledger.spend(user.user_id, uuid.uuid4(), 1)
    await shop.pay(user, "pack_20")
    assert await shop.raw_balance(user) == 16
    assert await shop.ledger.spend(user.user_id, uuid.uuid4(), 1) == 15


async def test_partial_refunds_add_up_and_never_exceed_the_order(shop: Shop, make_user: MakeUser) -> None:
    user = await make_user()
    order, payment = await shop.pay(user, "pack_5")
    for refund_id, amount, expected in [
        ("rA", 4500, 5),
        ("rB", 4500, 4),
        ("rC", 2000, 4),
        ("rD", 999999, 1),
        ("rE", 50, 1),
    ]:
        refund = (f"rfnd_{uuid.uuid4().hex[:8]}{refund_id}", amount)
        done = await shop.hook("refund.processed", order["order_id"], payment, 44900, refund=refund)
        assert done.status_code == 200
        assert await shop.raw_balance(user) == expected, refund_id


async def test_a_refund_for_an_unknown_or_unpaid_order_changes_nothing(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    unpaid = await shop.order(user, "pack_1")  # created, never paid
    r1 = await shop.hook(
        "refund.processed", unpaid["order_id"], "pay_X0000000001", 9900, refund=("rfnd_unpaid01", 9900)
    )
    r2 = await shop.hook(
        "refund.processed", "order_DOESNOTEXIST", "pay_X0000000002", 100, refund=("rfnd_unknown01", 100)
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert await shop.raw_balance(user) == 1


async def test_the_buy_switch_stops_new_orders_but_not_payments_already_made(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5")
    payment = shop.capture(order)
    shop.app.state.credits = shop.service(enabled=False)  # the build/server turns buying off
    summary = (await shop.client.get("/api/v1/credits", headers=shop.h(user))).json()
    assert summary["can_buy"] is False and len(summary["packs"]) == 3  # the plans can still be shown
    off = await shop.client.post(
        "/api/v1/credits/orders", json={"pack_id": "pack_1", "currency": "INR"}, headers=shop.h(user)
    )
    assert off.status_code == 503 and off.json()["error"]["code"] == "PAYMENTS_UNAVAILABLE"
    assert not CODE_LIKE.search(off.json()["error"]["message"])
    # the payment made before the switch still counts, by notice or by confirmation
    done = await shop.hook("payment.captured", order["order_id"], payment, 44900)
    assert done.status_code == 200 and await shop.balance(user) == 6
    again = await shop.confirm(user, order, payment)
    assert again.status_code == 200 and again.json() == {"balance": 6, "added": 0}


async def test_orders_need_a_known_pack_and_unauthenticated_calls_are_refused(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    unknown = await shop.client.post(
        "/api/v1/credits/orders", json={"pack_id": "pack_999", "currency": "INR"}, headers=shop.h(user)
    )
    assert unknown.status_code == 422 and not CODE_LIKE.search(unknown.json()["error"]["message"])
    for body in (
        {"pack_id": "BAD ID", "currency": "INR"},
        {"pack_id": "", "currency": "INR"},
        {"pack_id": "pack_1"},  # no currency chosen
        {"pack_id": "pack_1", "currency": "EUR"},
        {"pack_id": "pack_1", "currency": "inr"},
        {"quantity": 3},
        {},
    ):
        r = await shop.client.post("/api/v1/credits/orders", json=body, headers=shop.h(user))
        assert r.status_code == 422, body
    assert (await shop.client.get("/api/v1/credits")).status_code == 401
    anonymous = await shop.client.post(
        "/api/v1/credits/orders", json={"pack_id": "pack_1", "currency": "INR"}
    )
    assert anonymous.status_code == 401


async def test_a_balance_is_private_to_its_owner(shop: Shop, make_user: MakeUser, admin: Admin) -> None:
    a, b = await make_user(), await make_user()
    await shop.ledger.spend(a.user_id, uuid.uuid4(), 1)
    assert (await shop.balance(a), await shop.balance(b)) == (0, 1)
    # a signed-in person cannot write the ledger directly, only read their own rows
    rows = await admin(
        "select count(*) as n from public.credit_ledger where owner_user_id = :o", {"o": b.user_id}
    )
    assert rows[0]["n"] == 1


async def test_only_an_administrator_can_grant_and_a_grant_applies_once(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    body = {"account_id": str(user.user_id), "credits": 5, "note": "launch gift", "reference": "gift-0001"}
    denied = await shop.client.post("/api/v1/admin/credits/grant", json=body, headers=shop.h(user))
    assert denied.status_code == 404, denied.text
    first = await shop.client.post("/api/v1/admin/credits/grant", json=body, headers=shop.h(shop.admin_id))
    assert first.status_code == 200, first.text
    again = await shop.client.post("/api/v1/admin/credits/grant", json=body, headers=shop.h(shop.admin_id))
    assert again.status_code == 200
    assert await shop.balance(user) == 1 + 5


async def test_an_admin_adjustment_cannot_take_the_balance_below_zero(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    body = {"account_id": str(user.user_id), "credits": -5, "note": "correction", "reference": "adjust-0001"}
    r = await shop.client.post("/api/v1/admin/credits/grant", json=body, headers=shop.h(shop.admin_id))
    assert r.status_code == 402  # a spend-like row is still refused below zero
    assert await shop.raw_balance(user) == 1


async def test_the_signup_grant_can_be_changed_by_an_administrator_only(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    assert (await shop.client.get("/api/v1/admin/credits/settings", headers=shop.h(user))).status_code == 404
    got = await shop.client.get("/api/v1/admin/credits/settings", headers=shop.h(shop.admin_id))
    assert got.json() == {"signup_credits": 1}


async def test_many_starts_at_once_spend_the_credit_only_once(shop: Shop, make_user: MakeUser) -> None:
    import asyncio

    user = await make_user()
    results = await asyncio.gather(
        *(shop.ledger.spend(user.user_id, uuid.uuid4(), 1) for _ in range(6)), return_exceptions=True
    )
    assert sum(1 for r in results if not isinstance(r, Exception)) == 1
    assert all(isinstance(r, AppError) and r.status_code == 402 for r in results if isinstance(r, Exception))
    assert await shop.balance(user) == 0


async def test_the_same_refund_arriving_at_once_is_taken_back_once(shop: Shop, make_user: MakeUser) -> None:
    import asyncio

    user = await make_user()
    order, payment = await shop.pay(user, "pack_5")
    refund = ("rfnd_" + uuid.uuid4().hex[:12], 44900)
    results = await asyncio.gather(
        *(shop.hook("refund.processed", order["order_id"], payment, 44900, refund=refund) for _ in range(5))
    )
    assert all(r.status_code == 200 for r in results)
    assert await shop.raw_balance(user) == 1  # 6 - 5, once


# ── Charging at the start of an analysis ────────────────────────────────────────────────────────
async def test_an_analysis_costs_a_credit_and_a_failed_one_is_given_back(
    database: Database, make_user: MakeUser
) -> None:
    from app.orchestration.starter import AnalysisStarter
    from app.orchestration.store import PostgresOrchestrationStore
    from app.orchestration.workflows import WorkflowRegistry
    from tests.integration.conftest import insert_case

    class Quiet:
        async def start(self, message: Any) -> None:
            return None

    ledger = CreditLedger(database)
    store = PostgresOrchestrationStore(database, ledger.refund_run)
    starter = AnalysisStarter(database, store, Quiet(), WorkflowRegistry.from_file(), ledger, 1)
    user = await make_user()
    case_id = (await insert_case(database, user, with_document=True))["case"]

    run, created = await starter.start(user, case_id, "charge-key-0001")
    assert created and await ledger.balance(user.user_id) == 0
    assert await starter.start(user, case_id, "charge-key-0001") == (run, False)  # a retry is free
    assert await ledger.balance(user.user_id) == 0

    await store.finish_run(run, "failed", {"code": "x", "title": "x", "body": "x"}, [])
    assert await ledger.balance(user.user_id) == 1  # it did not finish, so it did not cost

    second, _ = await starter.start(user, case_id, "charge-key-0002")
    await store.finish_run(second, "complete", None, [])
    with pytest.raises(AppError) as refused:
        await starter.start(user, case_id, "charge-key-0003")
    assert refused.value.status_code == 402
    assert await ledger.balance(user.user_id) == 0


async def test_a_person_in_debt_cannot_start_an_analysis_until_a_purchase_clears_it(
    shop: Shop, database: Database, make_user: MakeUser
) -> None:
    from app.orchestration.starter import AnalysisStarter
    from app.orchestration.store import PostgresOrchestrationStore
    from app.orchestration.workflows import WorkflowRegistry
    from tests.integration.conftest import insert_case

    class Quiet:
        async def start(self, message: Any) -> None:
            return None

    store = PostgresOrchestrationStore(database, shop.ledger.refund_run)
    starter = AnalysisStarter(database, store, Quiet(), WorkflowRegistry.from_file(), shop.ledger, 1)
    user = await make_user()
    case_id = (await insert_case(database, user, with_document=True))["case"]
    order, payment = await shop.pay(user, "pack_1")  # 1 + 1 = 2
    await shop.ledger.spend(user.user_id, uuid.uuid4(), 2)  # spent
    refund = ("rfnd_" + uuid.uuid4().hex[:12], 9900)
    await shop.hook("refund.processed", order["order_id"], payment, 9900, refund=refund)
    assert await shop.raw_balance(user) == -1
    with pytest.raises(AppError) as blocked:
        await starter.start(user, case_id, "debt-key-0001")
    assert blocked.value.status_code == 402
    assert await shop.balance(user) == 0
    await shop.pay(user, "pack_5")  # -1 + 5 = 4
    _, created = await starter.start(user, case_id, "debt-key-0002")
    assert created and await shop.raw_balance(user) == 3


# ── two currencies ──────────────────────────────────────────────────────────────────────────────
async def test_a_usd_purchase_is_priced_from_the_pack_and_credits_once(
    shop: Shop, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5", "USD")
    assert (order["amount_minor"], order["currency"], order["quantity"]) == (2499, "USD", 5)
    rows = await admin(
        "select currency, amount_paise from public.credit_orders where provider_order_id = :o",
        {"o": order["order_id"]},
    )
    assert (rows[0]["currency"], rows[0]["amount_paise"]) == ("USD", 2499)
    payment = shop.capture(order)
    done = await shop.hook("payment.captured", order["order_id"], payment, 2499, currency="USD")
    assert done.status_code == 200 and await shop.balance(user) == 6
    again = await shop.confirm(user, order, payment)
    assert again.status_code == 200 and again.json() == {"balance": 6, "added": 0}


async def test_a_payment_in_the_wrong_currency_or_amount_adds_nothing(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5", "USD")  # $24.99
    for amount, currency in ((2499, "INR"), (44900, "USD"), (44900, "INR"), (100, "USD")):
        hook = await shop.hook(
            "payment.captured", order["order_id"], "pay_MIX0000001", amount, currency=currency
        )
        assert hook.status_code == 200, (amount, currency)  # acknowledged, so Razorpay does not retry
        assert await shop.balance(user) == 1, (amount, currency)
        payment = f"pay_{uuid.uuid4().hex[:14]}"
        shop.razorpay.payments[payment] = PaymentInfo("captured", amount, currency, order["order_id"])
        refused = await shop.confirm(user, order, payment)
        assert refused.status_code == 400 and await shop.balance(user) == 1, (amount, currency)


async def test_usd_refunds_add_up_repeat_safely_and_can_leave_a_debt(shop: Shop, make_user: MakeUser) -> None:
    user = await make_user()
    order, payment = await shop.pay(user, "pack_5", "USD")
    assert await shop.raw_balance(user) == 6
    tag = uuid.uuid4().hex[:8]
    steps = [("u1", 500, 5), ("u1", 500, 5), ("u2", 300, 5), ("u3", 400, 4)]  # u1 arrives twice
    for refund_id, amount, expected in steps:
        refund = (f"rfnd_{tag}_{refund_id}", amount)
        done = await shop.hook(
            "refund.processed", order["order_id"], payment, 2499, refund=refund, currency="USD"
        )
        assert done.status_code == 200
        assert await shop.raw_balance(user) == expected, (refund_id, amount)
    for _ in range(4):
        await shop.ledger.spend(user.user_id, uuid.uuid4(), 1)
    rest = (f"rfnd_{tag}_rest", 999999)
    await shop.hook("refund.processed", order["order_id"], payment, 2499, refund=rest, currency="USD")
    assert await shop.raw_balance(user) == -3 and await shop.balance(user) == 0
    with pytest.raises(AppError) as blocked:
        await shop.ledger.spend(user.user_id, uuid.uuid4(), 1)
    assert blocked.value.status_code == 402
    await shop.pay(user, "pack_1", "USD")  # -3 + 1
    assert await shop.raw_balance(user) == -2
    await shop.pay(user, "pack_5", "INR")  # -2 + 5, bought in the other currency: the debt is in reports
    assert await shop.raw_balance(user) == 3
    assert await shop.ledger.spend(user.user_id, uuid.uuid4(), 1) == 2


async def test_a_refund_in_another_currency_than_the_order_takes_nothing(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order, payment = await shop.pay(user, "pack_5", "USD")
    wrong = await shop.hook(
        "refund.processed",
        order["order_id"],
        payment,
        2499,
        refund=(f"rfnd_{uuid.uuid4().hex[:10]}", 2499),
        currency="INR",
    )
    assert wrong.status_code == 200 and await shop.raw_balance(user) == 6


async def test_when_razorpay_refuses_usd_the_person_gets_a_plain_message_and_no_order(
    shop: Shop, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    shop.razorpay.refuse_usd = True
    r = await shop.client.post(
        "/api/v1/credits/orders", json={"pack_id": "pack_1", "currency": "USD"}, headers=shop.h(user)
    )
    assert r.status_code == 503 and r.json()["error"]["code"] == "PAYMENTS_CURRENCY_UNAVAILABLE"
    assert r.json()["error"]["message"] == "Payments in this currency are not available right now."
    rows = await admin(
        "select count(*) as n from public.credit_orders where owner_user_id = :o", {"o": user.user_id}
    )
    assert rows[0]["n"] == 0
    ok = await shop.client.post(
        "/api/v1/credits/orders", json={"pack_id": "pack_1", "currency": "INR"}, headers=shop.h(user)
    )
    assert ok.status_code == 201  # rupees still work


async def test_the_database_refuses_an_order_whose_amount_is_not_the_packs_price(
    shop: Shop, make_user: MakeUser
) -> None:
    from app.credits.ledger import Pack

    user = await make_user()
    cheat = Pack("pack_5", 5, "Family", {"INR": 100, "USD": 2499})  # a wrong price for the pack
    with pytest.raises(AppError) as refused:
        await shop.ledger.create_pack_order(user.user_id, "order_cheat0000001", cheat, "INR")
    assert refused.value.status_code == 422
    more = Pack("pack_5", 50, "Family", {"INR": 44900, "USD": 2499})  # more reports than the pack gives
    with pytest.raises(AppError):
        await shop.ledger.create_pack_order(user.user_id, "order_cheat0000002", more, "INR")
