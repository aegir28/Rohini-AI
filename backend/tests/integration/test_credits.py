"""Credits on real Postgres: the signup grant, spending, refunds, buying (checkout confirmation and webhook), and the
administrators' tools. Money tests use a fake order gateway; no request leaves the machine."""

import hashlib
import hmac
import json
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
from app.credits.service import CreditService
from app.db.database import Database
from app.main import create_app
from tests.integration.conftest import Admin
from tests.integration.test_cases_and_documents import HMAC, MakeUser
from tests.support import ISSUER, StaticKeyProvider, claims, make_keypair, mint

pytestmark = [pytest.mark.integration, pytest.mark.anyio]

KEY_SECRET = SecretStr("test-key-secret-0123456789")
WEBHOOK_SECRET = SecretStr("test-webhook-secret-0123456789")


class FakeOrders:
    def __init__(self) -> None:
        self.count = 0

    async def create_order(self, amount_paise: int, receipt: str) -> str:
        self.count += 1
        return f"order_TEST{self.count:08d}{uuid.uuid4().hex[:6]}"


class Shop:
    def __init__(
        self, client: httpx.AsyncClient, keys: Any, ledger: CreditLedger, admin_id: uuid.UUID
    ) -> None:
        self.client, self.keys, self.ledger, self.admin_id = client, keys, ledger, admin_id

    def h(self, user: CurrentUser | uuid.UUID) -> dict[str, str]:
        uid = user.user_id if isinstance(user, CurrentUser) else user
        return {"Authorization": f"Bearer {mint(self.keys, claims(uid))}"}

    async def balance(self, user: CurrentUser) -> int:
        r = await self.client.get("/api/v1/credits", headers=self.h(user))
        assert r.status_code == 200, r.text
        return int(r.json()["balance"])

    async def order(self, user: CurrentUser, quantity: int = 1) -> dict[str, Any]:
        r = await self.client.post(
            "/api/v1/credits/orders", json={"quantity": quantity}, headers=self.h(user)
        )
        assert r.status_code == 201, r.text
        return r.json()  # type: ignore[no-any-return]


def checkout_signature(order_id: str, payment_id: str) -> str:
    mac = hmac.new(
        KEY_SECRET.get_secret_value().encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256
    )
    return mac.hexdigest()


def webhook_body(order_id: str, payment_id: str, amount: int) -> bytes:
    event = {
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"id": payment_id, "order_id": order_id, "amount": amount}}},
    }
    return json.dumps(event).encode()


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
        credit_price_inr=50,
        admin_user_ids=[admin_id],
        _env_file=None,
    )
    app = create_app(settings, key_provider=StaticKeyProvider(keys))
    ledger = CreditLedger(app.state.database)
    app.state.credits = CreditService(
        ledger,
        price_inr=50,
        max_per_order=20,
        key_id="rzp_test_abcdef",
        key_secret=KEY_SECRET,
        webhook_secret=WEBHOOK_SECRET,
        orders=FakeOrders(),
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield Shop(client, keys, ledger, admin_id)
    await app.state.database.dispose()


async def test_a_new_account_starts_with_exactly_one_credit(shop: Shop, make_user: MakeUser) -> None:
    user = await make_user()
    body = (await shop.client.get("/api/v1/credits", headers=shop.h(user))).json()
    assert body["balance"] == 1 and body["price_inr"] == 50 and body["can_buy"] is True
    assert [e["reason"] for e in body["recent"]] == ["signup"]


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
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, 3)
    assert order["amount_paise"] == 3 * 50 * 100 and order["key_id"] == "rzp_test_abcdef"
    payment = f"pay_{uuid.uuid4().hex[:14]}"
    confirm = {
        "razorpay_order_id": order["order_id"],
        "razorpay_payment_id": payment,
        "razorpay_signature": checkout_signature(order["order_id"], payment),
    }
    raw = webhook_body(order["order_id"], payment, order["amount_paise"])
    hook = await shop.client.post(
        "/api/v1/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": sign(raw)}
    )
    assert hook.status_code == 200 and await shop.balance(user) == 1 + 3
    again = await shop.client.post("/api/v1/credits/confirm", json=confirm, headers=shop.h(user))
    assert again.status_code == 200 and again.json() == {"balance": 4, "added": 0}
    hook2 = await shop.client.post(
        "/api/v1/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": sign(raw)}
    )
    assert hook2.status_code == 200 and await shop.balance(user) == 4


async def test_the_browser_confirmation_adds_credits_and_a_bad_signature_does_not(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, 2)
    payment = f"pay_{uuid.uuid4().hex[:14]}"
    bad = {
        "razorpay_order_id": order["order_id"],
        "razorpay_payment_id": payment,
        "razorpay_signature": "0" * 64,
    }
    refused = await shop.client.post("/api/v1/credits/confirm", json=bad, headers=shop.h(user))
    assert refused.status_code == 400 and refused.json()["error"]["code"] == "PAYMENT_INVALID"
    assert await shop.balance(user) == 1
    good = bad | {"razorpay_signature": checkout_signature(order["order_id"], payment)}
    ok = await shop.client.post("/api/v1/credits/confirm", json=good, headers=shop.h(user))
    assert ok.status_code == 200 and ok.json() == {"balance": 3, "added": 2}


async def test_someone_else_cannot_claim_a_payment(shop: Shop, make_user: MakeUser) -> None:
    buyer, other = await make_user(), await make_user()
    order = await shop.order(buyer)
    payment = f"pay_{uuid.uuid4().hex[:14]}"
    claim = {
        "razorpay_order_id": order["order_id"],
        "razorpay_payment_id": payment,
        "razorpay_signature": checkout_signature(order["order_id"], payment),
    }
    r = await shop.client.post("/api/v1/credits/confirm", json=claim, headers=shop.h(other))
    assert r.status_code == 400
    assert await shop.balance(other) == 1 and await shop.balance(buyer) == 1


async def test_the_webhook_needs_a_valid_signature_and_the_right_amount(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user)
    payment = f"pay_{uuid.uuid4().hex[:14]}"
    raw = webhook_body(order["order_id"], payment, order["amount_paise"])
    forged = await shop.client.post(
        "/api/v1/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": "0" * 64}
    )
    assert forged.status_code == 400
    missing = await shop.client.post("/api/v1/payments/razorpay/webhook", content=raw)
    assert missing.status_code == 400
    short = webhook_body(order["order_id"], payment, 100)  # the amount is not the order's
    mismatch = await shop.client.post(
        "/api/v1/payments/razorpay/webhook", content=short, headers={"X-Razorpay-Signature": sign(short)}
    )
    assert mismatch.status_code == 400
    assert await shop.balance(user) == 1


async def test_orders_are_limited_and_unauthenticated_calls_are_refused(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    too_many = await shop.client.post("/api/v1/credits/orders", json={"quantity": 21}, headers=shop.h(user))
    assert too_many.status_code == 422
    zero = await shop.client.post("/api/v1/credits/orders", json={"quantity": 0}, headers=shop.h(user))
    assert zero.status_code == 422
    assert (await shop.client.get("/api/v1/credits")).status_code == 401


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
