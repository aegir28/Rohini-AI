"""Google Play Billing without a database or the network: a fake Google API and an in-memory copy of the ledger rules
(credit_play_purchase_apply / credit_play_purchase_void; the real SQL is in supabase/tests/database/29_google_play_billing).

Covers: a valid purchase, replay, wrong user, wrong package, wrong product, cancelled, pending, refund (voided), the
switch being off, the real client's calm failures, and that no token or key is ever logged."""

import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.credits.google_play import (
    CANCELLED,
    PENDING,
    PURCHASED,
    GooglePlayApi,
    PlayPurchase,
    VoidedPurchase,
    account_hash,
    token_hash,
)
from app.credits.ledger import Pack, PlayCredited, Refunded
from app.credits.service import CreditService
from app.schemas.credits import ConfirmPlayPurchase
from app.schemas.errors import ErrorCode

PACKS = [
    Pack("pack_1", 1, "Single", {"INR": 19900, "USD": 199}),
    Pack("pack_5", 5, "Family", {"INR": 79900, "USD": 799}),
    Pack("pack_20", 20, "Care", {"INR": 249900, "USD": 2499}),
]
PRODUCTS = {"pack_1": "rohini_single", "pack_5": "rohini_family", "pack_20": "rohini_care"}
TOKEN = "tok-AAAAAAAAAAAAAAAAAAAA.secret-purchase-token"
CRON = SecretStr("cron-secret-0123456789")


@dataclass
class Order:
    owner: uuid.UUID
    pack: Pack
    token: str
    refunded_credits: int = 0
    void_ids: set[str] = field(default_factory=set)


@dataclass
class FakeLedger:
    rows: list[tuple[uuid.UUID, int, str, str]] = field(default_factory=list)
    orders: dict[str, Order] = field(default_factory=dict)
    events: list[tuple[str, str]] = field(default_factory=list)

    def seed(self, owner: uuid.UUID, credits: int) -> None:
        self.rows.append((owner, credits, "signup", "signup"))

    async def balance(self, owner: uuid.UUID) -> int:
        return sum(d for o, d, _, _ in self.rows if o == owner)

    async def history(self, owner: uuid.UUID, limit: int = 20) -> list[Any]:
        return []

    async def packs(self) -> list[Pack]:
        return PACKS

    async def play_products(self) -> dict[str, str]:
        return PRODUCTS

    async def play_apply(
        self, owner: uuid.UUID, order_id: str, digest: str, pack_id: str, product_id: str
    ) -> PlayCredited:
        pack = next(p for p in PACKS if p.id == pack_id)
        existing = self.orders.get(order_id)
        if existing is not None:
            if existing.owner != owner or existing.token != digest:
                raise AppError(
                    ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400
                )
            return PlayCredited(owner, pack.credits, False)
        if any(o.token == digest for o in self.orders.values()):
            raise AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400)
        self.orders[order_id] = Order(owner, pack, digest)
        self.rows.append((owner, pack.credits, "purchase", f"play:{order_id}"))
        return PlayCredited(owner, pack.credits, True)

    async def play_void(self, order_id: str, void_id: str) -> Refunded | None:
        order = self.orders.get(order_id)
        if order is None:
            return None
        if void_id in order.void_ids:
            return Refunded(order.owner, 0, False)
        order.void_ids.add(void_id)
        take = max(order.pack.credits - order.refunded_credits, 0)
        order.refunded_credits += take
        if take:
            self.rows.append((order.owner, -take, "refund", f"payment_refund:{void_id}"))
        return Refunded(order.owner, take, True)

    async def play_event(self, event_id: str, kind: str, order_id: str | None, digest: str | None) -> bool:
        self.events.append((event_id, kind))
        return True


class FakeGoogle:
    """Google's side. `purchases` maps (product, token) to what Google says."""

    def __init__(self) -> None:
        self.purchases: dict[tuple[str, str], PlayPurchase] = {}
        self.consumed: list[tuple[str, str]] = []
        self.voided: list[VoidedPurchase] = []
        self.fail_consume = False

    def sell(
        self,
        user: CurrentUser,
        product: str = "rohini_family",
        token: str = TOKEN,
        *,
        order: str = "GPA.3333-1111-2222-33333",
        state: int = PURCHASED,
        package: str = "ai.rohini.app",
        account: str | None = None,
        quantity: int = 1,
    ) -> None:
        self.purchases[(product, token)] = PlayPurchase(
            package_name=package,
            product_id=product,
            purchase_state=state,
            order_id=order,
            obfuscated_account_id=account if account is not None else account_hash(user.user_id),
            consumed=False,
            quantity=quantity,
        )

    async def get_purchase(self, product_id: str, token: str) -> PlayPurchase:
        found = self.purchases.get((product_id, token))
        if found is None:
            raise AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400)
        return found

    async def consume(self, product_id: str, token: str) -> None:
        if self.fail_consume:
            raise AppError(ErrorCode.PAYMENTS_UNAVAILABLE, "x", status_code=503)
        self.consumed.append((product_id, token))

    async def voided_purchases(self, since_ms: int | None) -> list[VoidedPurchase]:
        return self.voided


def shop(*, enabled: bool = True) -> tuple[CreditService, FakeLedger, FakeGoogle, CurrentUser]:
    ledger, google, user = FakeLedger(), FakeGoogle(), CurrentUser(uuid.uuid4())
    ledger.seed(user.user_id, 1)
    service = CreditService(
        ledger,  # type: ignore[arg-type]
        google=google,
        google_enabled=enabled,
        google_package="ai.rohini.app",
        google_voided_token=CRON,
    )
    return service, ledger, google, user


def body(product: str = "rohini_family", token: str = TOKEN) -> ConfirmPlayPurchase:
    return ConfirmPlayPurchase(product_id=product, purchase_token=token)


# ── a valid purchase ────────────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_a_valid_purchase_adds_the_pack_once_then_consumes_it() -> None:
    service, ledger, google, user = shop()
    google.sell(user)
    done = await service.play_confirm(user, body())
    assert (done.status, done.added, done.balance, done.consumed) == ("credited", 5, 6, True)
    assert google.consumed == [("rohini_family", TOKEN)]
    assert [r for r in ledger.rows if r[2] == "purchase"] == [
        (user.user_id, 5, "purchase", "play:GPA.3333-1111-2222-33333")
    ]
    assert ("purchase:GPA.3333-1111-2222-33333", "purchase") in ledger.events


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("product", "credits"), [("rohini_single", 1), ("rohini_family", 5), ("rohini_care", 20)]
)
async def test_each_product_gives_its_pack(product: str, credits: int) -> None:
    service, _, google, user = shop()
    google.sell(user, product)
    assert (await service.play_confirm(user, body(product))).added == credits


@pytest.mark.anyio
async def test_the_summary_lists_the_product_mapping_and_the_account_id_but_no_price() -> None:
    service, _, _, user = shop()
    summary = await service.summary(user)
    assert summary.play is not None and summary.play.account_id == account_hash(user.user_id)
    assert {(p.pack_id, p.product_id, p.credits) for p in summary.play.products} == {
        ("pack_1", "rohini_single", 1),
        ("pack_5", "rohini_family", 5),
        ("pack_20", "rohini_care", 20),
    }
    assert len(summary.play.account_id) == 64


# ── a replay ────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_a_second_call_adds_nothing_and_still_finishes_a_missed_consume() -> None:
    service, ledger, google, user = shop()
    google.sell(user)
    google.fail_consume = True
    first = await service.play_confirm(user, body())
    assert (first.status, first.added, first.consumed) == (
        "credited",
        5,
        False,
    )  # credited; consume failed calmly
    google.fail_consume = False
    again = await service.play_confirm(user, body())
    assert (again.status, again.added, again.balance, again.consumed) == ("already_credited", 0, 6, True)
    assert len([r for r in ledger.rows if r[2] == "purchase"]) == 1
    assert google.consumed == [("rohini_family", TOKEN)]


@pytest.mark.anyio
async def test_one_token_cannot_credit_a_second_order() -> None:
    service, ledger, google, user = shop()
    google.sell(user)
    await service.play_confirm(user, body())
    google.sell(user, order="GPA.9999-0000-0000-99999")  # same token, a different order id
    with pytest.raises(AppError) as refused:
        await service.play_confirm(user, body())
    assert refused.value.status_code == 400
    assert await ledger.balance(user.user_id) == 6


# ── wrong user / package / product ──────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_a_purchase_bound_to_another_account_adds_nothing() -> None:
    service, ledger, google, user = shop()
    google.sell(user, account=account_hash(uuid.uuid4()))
    with pytest.raises(AppError) as refused:
        await service.play_confirm(user, body())
    assert refused.value.code == ErrorCode.PAYMENT_INVALID and refused.value.status_code == 400
    assert await ledger.balance(user.user_id) == 1 and google.consumed == []


@pytest.mark.anyio
async def test_a_purchase_with_no_account_id_adds_nothing() -> None:
    service, ledger, google, user = shop()
    google.sell(user)
    google.purchases[("rohini_family", TOKEN)] = PlayPurchase(
        "ai.rohini.app", "rohini_family", PURCHASED, "GPA.1", None, False, 1
    )
    with pytest.raises(AppError):
        await service.play_confirm(user, body())
    assert await ledger.balance(user.user_id) == 1


@pytest.mark.anyio
async def test_the_other_account_cannot_replay_a_purchase_that_was_already_credited() -> None:
    service, ledger, google, user = shop()
    thief = CurrentUser(uuid.uuid4())
    ledger.seed(thief.user_id, 1)
    google.sell(user)
    await service.play_confirm(user, body())
    google.sell(
        thief, account=account_hash(user.user_id)
    )  # Google still says it belongs to the first account
    with pytest.raises(AppError):
        await service.play_confirm(thief, body())
    assert await ledger.balance(thief.user_id) == 1


@pytest.mark.anyio
async def test_a_purchase_of_another_app_adds_nothing() -> None:
    service, ledger, google, user = shop()
    google.sell(user, package="com.someone.else")
    with pytest.raises(AppError) as refused:
        await service.play_confirm(user, body())
    assert refused.value.status_code == 400 and await ledger.balance(user.user_id) == 1


@pytest.mark.anyio
async def test_an_unknown_product_is_refused_before_google_is_asked() -> None:
    service, ledger, google, user = shop()
    google.sell(user, "rohini_free_gold")
    with pytest.raises(AppError) as refused:
        await service.play_confirm(user, body("rohini_free_gold"))
    assert refused.value.status_code == 400 and await ledger.balance(user.user_id) == 1


@pytest.mark.anyio
async def test_a_multi_quantity_purchase_is_not_credited() -> None:
    service, ledger, google, user = shop()
    google.sell(user, quantity=3)
    with pytest.raises(AppError):
        await service.play_confirm(user, body())
    assert await ledger.balance(user.user_id) == 1


# ── cancelled and pending ───────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
@pytest.mark.parametrize(("state", "status"), [(CANCELLED, "cancelled"), (PENDING, "pending")])
async def test_a_cancelled_or_pending_purchase_adds_nothing_and_is_not_consumed(
    state: int, status: str
) -> None:
    service, ledger, google, user = shop()
    google.sell(user, state=state)
    answer = await service.play_confirm(user, body())
    assert (answer.status, answer.added, answer.consumed) == (status, 0, False)
    assert await ledger.balance(user.user_id) == 1 and google.consumed == []


@pytest.mark.anyio
async def test_a_pending_purchase_is_credited_when_it_completes() -> None:
    service, _, google, user = shop()
    google.sell(user, state=PENDING)
    assert (await service.play_confirm(user, body())).status == "pending"
    google.sell(user, state=PURCHASED)
    assert (await service.play_confirm(user, body())).added == 5


# ── refunds (voided purchases) ──────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_a_voided_purchase_takes_its_reports_back_once_and_may_leave_a_debt() -> None:
    service, ledger, google, user = shop()
    google.sell(user)
    await service.play_confirm(user, body())
    ledger.rows.append((user.user_id, -6, "analysis", "run:1"))  # all spent
    google.voided = [VoidedPurchase("GPA.3333-1111-2222-33333", 1)]
    first = await service.play_check_voided(CRON.get_secret_value())
    assert (first.checked, first.reports_taken_back) == (1, 5)
    assert await ledger.balance(user.user_id) == -5  # a debt, shown to people as 0
    assert (await service.summary(user)).balance == 0
    second = await service.play_check_voided(CRON.get_secret_value())
    assert second.reports_taken_back == 0 and await ledger.balance(user.user_id) == -5
    # a later purchase pays the debt first
    google.sell(user, "rohini_single", "tok-BBBBBBBBBBBBBBBB", order="GPA.4444")
    await service.play_confirm(user, body("rohini_single", "tok-BBBBBBBBBBBBBBBB"))
    assert await ledger.balance(user.user_id) == -4


@pytest.mark.anyio
async def test_a_voided_order_we_never_sold_is_ignored() -> None:
    service, ledger, google, user = shop()
    google.voided = [VoidedPurchase("GPA.unknown", 1)]
    assert (await service.play_check_voided(CRON.get_secret_value())).reports_taken_back == 0
    assert await ledger.balance(user.user_id) == 1


@pytest.mark.anyio
async def test_the_voided_check_needs_the_shared_secret() -> None:
    service, _, _, _ = shop()
    for wrong in (None, "", "nope"):
        with pytest.raises(AppError) as refused:
            await service.play_check_voided(wrong)
        assert refused.value.status_code == 404
    unconfigured = CreditService(FakeLedger(), google=FakeGoogle(), google_enabled=True)  # type: ignore[arg-type]
    with pytest.raises(AppError) as off:
        await unconfigured.play_check_voided("anything")
    assert off.value.status_code == 503


# ── the switch ──────────────────────────────────────────────────────────────────────────────────
class NoLedger:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"unexpected ledger call: {name}")


@pytest.mark.anyio
async def test_when_the_switch_is_off_nothing_is_asked_nothing_is_added_and_the_summary_has_no_play_block() -> (
    None
):
    service, ledger, google, user = shop(enabled=False)
    google.sell(user)
    with pytest.raises(AppError) as off:
        await service.play_confirm(user, body())
    assert off.value.status_code == 503 and off.value.code == ErrorCode.PAYMENTS_UNAVAILABLE
    assert await ledger.balance(user.user_id) == 1 and google.consumed == []
    assert (await service.summary(user)).play is None


@pytest.mark.anyio
async def test_without_a_service_account_even_an_enabled_switch_is_unavailable() -> None:
    service = CreditService(NoLedger(), google_enabled=True)  # type: ignore[arg-type]
    assert not service.play_on
    with pytest.raises(AppError) as off:
        await service.play_confirm(CurrentUser(uuid.uuid4()), body())
    assert off.value.status_code == 503


def test_the_default_is_off() -> None:
    from app.core.config import Settings

    settings = Settings(_env_file=None)
    assert settings.google_billing_enabled is False
    assert settings.google_play_service_account_json is None
    assert settings.google_play_package_name == "ai.rohini.app"


# ── the real client (HTTP mocked) ───────────────────────────────────────────────────────────────
def service_account() -> SecretStr:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    return SecretStr(json.dumps({"client_email": "svc@proj.iam.gserviceaccount.com", "private_key": pem}))


def api(handler: Any) -> tuple[GooglePlayApi, httpx.AsyncClient]:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return GooglePlayApi("ai.rohini.app", service_account(), client), client


@pytest.mark.anyio
async def test_the_client_reads_a_purchase_with_a_bearer_token_and_never_logs_the_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "ya29.fake", "expires_in": 3600})
        return httpx.Response(
            200,
            json={
                "purchaseState": 0,
                "consumptionState": 0,
                "orderId": "GPA.1",
                "obfuscatedExternalAccountId": "abc",
                "quantity": 1,
            },
        )

    caplog.set_level(logging.DEBUG)
    gateway, client = api(handler)
    async with client:
        purchase = await gateway.get_purchase("rohini_single", TOKEN)
        await gateway.consume("rohini_single", TOKEN)
    assert purchase == PlayPurchase("ai.rohini.app", "rohini_single", 0, "GPA.1", "abc", False, 1)
    paths = [r.url.path for r in seen if r.url.host != "oauth2.googleapis.com"]
    assert paths[0].endswith("/applications/ai.rohini.app/purchases/products/rohini_single/tokens/" + TOKEN)
    assert paths[1].endswith(f"/tokens/{TOKEN}:consume")
    assert all(
        r.headers["authorization"] == "Bearer ya29.fake"
        for r in seen
        if r.url.host != "oauth2.googleapis.com"
    )
    assert TOKEN not in caplog.text and "ya29" not in caplog.text and "PRIVATE KEY" not in caplog.text


@pytest.mark.anyio
@pytest.mark.parametrize(("status", "expected"), [(404, 400), (410, 400), (500, 503), (403, 503)])
async def test_the_client_turns_google_failures_into_calm_errors(status: int, expected: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        return httpx.Response(status, json={"error": {"message": "secret detail"}})

    gateway, client = api(handler)
    async with client:
        with pytest.raises(AppError) as failed:
            await gateway.get_purchase("rohini_single", TOKEN)
    assert failed.value.status_code == expected and "secret" not in failed.value.message


@pytest.mark.anyio
async def test_the_client_lists_voided_purchases_across_pages() -> None:
    pages = iter(
        [
            {
                "voidedPurchases": [{"orderId": "GPA.A", "voidedTimeMillis": "5"}],
                "tokenPagination": {"nextPageToken": "n"},
            },
            {"voidedPurchases": [{"orderId": "GPA.B", "voidedTimeMillis": "6"}, {"voidedTimeMillis": "7"}]},
        ]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        return httpx.Response(200, json=next(pages))

    gateway, client = api(handler)
    async with client:
        found = await gateway.voided_purchases(1)
    assert [v.order_id for v in found] == ["GPA.A", "GPA.B"]


def test_a_bad_service_account_key_is_refused_at_start_without_echoing_it() -> None:
    with pytest.raises(RuntimeError) as bad:
        GooglePlayApi("ai.rohini.app", SecretStr("not json at all"))
    assert "not json" not in str(bad.value)


def test_hashes_are_stable_and_are_not_the_input() -> None:
    uid = uuid.UUID("11111111-2222-4333-8444-555555555555")
    assert account_hash(uid) == account_hash(str(uid)) and str(uid) not in account_hash(uid)
    assert token_hash(TOKEN) != TOKEN and len(token_hash(TOKEN)) == 64
