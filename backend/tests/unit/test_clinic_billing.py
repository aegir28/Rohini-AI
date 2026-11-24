"""Clinic billing: Google Play subscription states, the notice endpoint, the owner's manual invoices and the clinic's own
view. A fake database answers each SQL function by name (the real SQL is tested in
supabase/tests/database/35_clinic_billing.test.sql); a fake Google answers what Google would say."""

import base64
import json
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.exc import DBAPIError

from app.audit.writer import AuditAction
from app.billing.service import BillingService, clinic_account_hash, map_state
from app.core.config import Settings
from app.core.errors import AppError
from app.credits.google_play import PlaySubscription, token_hash
from app.db.database import SystemOperation
from app.main import create_app
from tests.support import ISSUER, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
ADMIN = uuid.UUID("99999999-9999-4999-8999-999999999999")
PARTNER = uuid.UUID("55555555-5555-4555-8555-555555555555")
INVOICE = uuid.UUID("77777777-7777-4777-8777-777777777777")
PRODUCT = "clinic_monthly_test"
RTDN = "rtdn-secret-for-tests"
TOKEN = "purchase-token-for-tests-0123456789"


class Rows:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def scalar_one(self) -> Any:
        return self._rows[0]["_scalar"]

    def scalar(self) -> Any:
        return self._rows[0]["_scalar"] if self._rows else None

    def mappings(self) -> "Rows":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self._rows

    def first(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def one(self) -> dict[str, Any]:
        return self._rows[0]


@dataclass
class FakeDb:
    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    fail: dict[str, str] = field(default_factory=dict)
    calls: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def named(self, name: str) -> list[dict[str, Any]]:
        return [p for sql, p in self.calls if name in sql]

    def _conn(self) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql = str(statement)
                db.calls.append((sql, params or {}))
                for name in sorted(db.answers.keys() | db.fail.keys(), key=len, reverse=True):
                    if name in sql:
                        if name in db.fail:
                            raise DBAPIError(sql, params, Exception(db.fail[name]))
                        return Rows(db.answers[name])
                raise AssertionError(f"no fake answer configured for: {sql}")

        return Conn()

    @asynccontextmanager
    async def user_session(self, user: Any) -> Any:
        yield self._conn()

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        assert operation == SystemOperation.BILLING
        yield self._conn()


@dataclass
class FakeAudit:
    events: list[tuple[AuditAction, dict[str, Any]]] = field(default_factory=list)

    async def record_completed(self, action: AuditAction, **kwargs: Any) -> None:
        self.events.append((action, kwargs))

    async def record(self, action: AuditAction, **kwargs: Any) -> None:
        self.events.append((action, kwargs))


@dataclass
class FakeGoogle:
    sub: PlaySubscription | None = None
    reachable: bool = True
    acknowledged: list[tuple[str, str]] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)

    async def get_subscription(self, token: str) -> PlaySubscription:
        self.asked.append(token)
        if not self.reachable:
            raise AppError("PAYMENTS_UNAVAILABLE", "x", status_code=503)  # type: ignore[arg-type]
        assert self.sub is not None
        return self.sub

    async def acknowledge_subscription(self, product_id: str, token: str) -> None:
        self.acknowledged.append((product_id, token))


def _sub(state: str = "SUBSCRIPTION_STATE_ACTIVE", **kw: Any) -> PlaySubscription:
    base: dict[str, Any] = {
        "product_id": PRODUCT,
        "state": state,
        "expiry_time": (datetime.now(UTC) + timedelta(days=30)).isoformat().replace("+00:00", "Z"),
        "auto_renewing": True,
        "acknowledged": False,
        "latest_order_id": "GPA.1234",
        "obfuscated_account_id": clinic_account_hash(PARTNER),
    }
    base.update(kw)
    return PlaySubscription(**base)


def _service(
    db: FakeDb, google: FakeGoogle | None = None, *, enabled: bool = True, audit: FakeAudit | None = None
) -> BillingService:
    return BillingService(
        db,  # type: ignore[arg-type]
        audit,
        enabled=enabled,
        product_id=PRODUCT,
        rtdn_token=SecretStr(RTDN),
        play=google,
    )


def _apply_row(status: str = "active", changed: bool = True) -> dict[str, Any]:
    return {"o_partner": PARTNER, "o_status": status, "o_changed": changed}


def _notice(
    token: str = TOKEN, kind: int = 2, message_id: str = "m-1", package: str = "ai.rohini.app"
) -> bytes:
    data = {
        "version": "1.0",
        "packageName": package,
        "eventTimeMillis": "1",
        "subscriptionNotification": {
            "version": "1.0",
            "notificationType": kind,
            "purchaseToken": token,
            "subscriptionId": PRODUCT,
        },
    }
    body = {
        "message": {"data": base64.b64encode(json.dumps(data).encode()).decode(), "messageId": message_id},
        "subscription": "x",
    }
    return json.dumps(body).encode()


def _plan_db(**extra: list[dict[str, Any]]) -> FakeDb:
    return FakeDb(
        answers={
            "billing_play_partner": [{"_scalar": PARTNER}],
            "billing_play_apply": [_apply_row()],
            "billing_event_record": [{"_scalar": True}],
            "clinic_billing_plan": [
                {
                    "monthly_price_inr": 1999,
                    "paid_through": None,
                    "grace_ends_at": None,
                    "grace_days": 7,
                    "gst_rate_bp": 1800,
                    "tax_confirmed": False,
                }
            ],
            "clinic_my()": [
                {"subscription_status": "trial", "trial_ends_at": datetime.now(UTC) + timedelta(days=5)}
            ],
            "clinic_billing_invoices": [],
            **extra,
        }
    )


# ── Google's states map onto ours ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("google", "ours"),
    [
        ("SUBSCRIPTION_STATE_ACTIVE", "active"),
        ("SUBSCRIPTION_STATE_CANCELED", "canceling"),
        ("SUBSCRIPTION_STATE_IN_GRACE_PERIOD", "grace"),
        ("SUBSCRIPTION_STATE_ON_HOLD", "on_hold"),
        ("SUBSCRIPTION_STATE_PAUSED", "paused"),
        ("SUBSCRIPTION_STATE_EXPIRED", "expired"),
        ("SUBSCRIPTION_STATE_PENDING", "pending"),
        ("SUBSCRIPTION_STATE_SOMETHING_NEW", None),
    ],
)
def test_state_mapping(google: str, ours: str | None) -> None:
    assert map_state(google) == ours


def test_account_hash_is_one_way_and_per_clinic() -> None:
    a, b = clinic_account_hash(PARTNER), clinic_account_hash(uuid.uuid4())
    assert len(a) == 64 and a != b and str(PARTNER) not in a


# ── the app reports a purchase ──────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_confirm_records_the_state_and_acknowledges() -> None:
    db, google, audit = _plan_db(), FakeGoogle(_sub()), FakeAudit()
    status = await _service(db, google, audit=audit).confirm_play(_user(), PARTNER, PRODUCT, TOKEN)  # type: ignore[arg-type]
    assert status == "active"
    applied = db.named("billing_play_apply")[0]
    assert applied["s"] == "active" and applied["p"] == PARTNER and applied["f"] is False
    assert applied["t"] == token_hash(TOKEN) and TOKEN not in json.dumps(applied, default=str), (
        "only a hash is stored"
    )
    assert google.acknowledged == [(PRODUCT, TOKEN)], "an unacknowledged paid subscription is acknowledged"
    assert [a for a, _ in audit.events] == [AuditAction.BILLING_PAYMENT_RECORD]
    assert TOKEN not in json.dumps([m for _, m in audit.events], default=str)


@pytest.mark.anyio
async def test_confirm_does_not_acknowledge_twice_or_an_unpaid_state() -> None:
    db = _plan_db()
    google = FakeGoogle(_sub(acknowledged=True))
    await _service(db, google).confirm_play(_user(), PARTNER, PRODUCT, TOKEN)  # type: ignore[arg-type]
    assert google.acknowledged == []
    google = FakeGoogle(_sub("SUBSCRIPTION_STATE_PENDING"))
    await _service(_plan_db(), google).confirm_play(_user(), PARTNER, PRODUCT, TOKEN)  # type: ignore[arg-type]
    assert google.acknowledged == []


@pytest.mark.anyio
async def test_confirm_is_unavailable_while_the_switch_is_off() -> None:
    google = FakeGoogle(_sub())
    with pytest.raises(AppError) as err:
        await _service(_plan_db(), google, enabled=False).confirm_play(_user(), PARTNER, PRODUCT, TOKEN)  # type: ignore[arg-type]
    assert err.value.status_code == 503 and google.asked == []


@pytest.mark.anyio
async def test_confirm_refuses_a_non_member() -> None:
    db = _plan_db(clinic_billing_plan=[])
    with pytest.raises(AppError) as err:
        await _service(db, FakeGoogle(_sub())).confirm_play(_user(), PARTNER, PRODUCT, TOKEN)  # type: ignore[arg-type]
    assert err.value.status_code == 404


@pytest.mark.anyio
@pytest.mark.parametrize(
    "bad",
    [
        {"product_id": "someone_elses_product"},
        {"obfuscated_account_id": None},
        {"obfuscated_account_id": clinic_account_hash(uuid.uuid4())},
    ],
)
async def test_confirm_refuses_a_purchase_that_is_not_this_clinics(bad: dict[str, Any]) -> None:
    db = _plan_db()
    if bad.get("obfuscated_account_id", "x") not in (None, clinic_account_hash(PARTNER)):
        db.answers["billing_play_partner"] = [{"_scalar": uuid.uuid4()}]  # the hash belongs to another clinic
    with pytest.raises(AppError) as err:
        await _service(db, FakeGoogle(_sub(**bad))).confirm_play(_user(), PARTNER, PRODUCT, TOKEN)  # type: ignore[arg-type]
    assert err.value.status_code == 400 and db.named("billing_play_apply") == []


@pytest.mark.anyio
async def test_a_token_already_used_by_another_clinic_is_refused() -> None:
    db = _plan_db()
    del db.answers["billing_play_apply"]
    db.fail["billing_play_apply"] = "play_token_other_clinic"
    with pytest.raises(AppError) as err:
        await _service(db, FakeGoogle(_sub())).confirm_play(_user(), PARTNER, PRODUCT, TOKEN)  # type: ignore[arg-type]
    assert err.value.status_code == 400


# ── Google's real-time notices ──────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_notice_with_a_wrong_secret_is_not_found_and_asks_nobody() -> None:
    google = FakeGoogle(_sub())
    for bad in (None, "", "nope"):
        with pytest.raises(AppError) as err:
            await _service(_plan_db(), google).rtdn(bad, _notice())
        assert err.value.status_code == 404
    assert google.asked == []


@pytest.mark.anyio
async def test_notice_rereads_google_and_never_trusts_its_own_content() -> None:
    db, google = _plan_db(), FakeGoogle(_sub("SUBSCRIPTION_STATE_IN_GRACE_PERIOD", acknowledged=True))
    assert await _service(db, google).rtdn(RTDN, _notice(kind=6))
    assert google.asked == [TOKEN]
    assert db.named("billing_play_apply")[0]["s"] == "grace", "the state is Google's, not the notice's"
    assert db.named("billing_event_record")[0]["e"] == "rtdn:m-1"


@pytest.mark.anyio
async def test_a_replayed_notice_is_harmless() -> None:
    db, google = _plan_db(), FakeGoogle(_sub(acknowledged=True))
    service = _service(db, google)
    assert await service.rtdn(RTDN, _notice()) and await service.rtdn(RTDN, _notice())
    states = [c["s"] for c in db.named("billing_play_apply")]
    assert states == ["active", "active"], (
        "stating the same fact twice; the database function changes nothing the second time"
    )


@pytest.mark.anyio
async def test_a_revocation_notice_ends_access_at_once() -> None:
    db, google = _plan_db(), FakeGoogle(_sub(acknowledged=True))
    await _service(db, google).rtdn(RTDN, _notice(kind=12))
    assert db.named("billing_play_apply")[0]["f"] is True


@pytest.mark.anyio
async def test_each_state_is_sent_to_the_database() -> None:
    for google_state, ours in [
        ("SUBSCRIPTION_STATE_CANCELED", "canceling"),
        ("SUBSCRIPTION_STATE_ON_HOLD", "on_hold"),
        ("SUBSCRIPTION_STATE_EXPIRED", "expired"),
    ]:
        db = _plan_db()
        await _service(db, FakeGoogle(_sub(google_state, acknowledged=True))).rtdn(RTDN, _notice())
        assert db.named("billing_play_apply")[0]["s"] == ours


@pytest.mark.anyio
async def test_notices_that_are_not_ours_are_acknowledged_and_ignored() -> None:
    google = FakeGoogle(_sub())
    db = _plan_db()
    service = _service(db, google)
    assert await service.rtdn(RTDN, b"not json")
    assert await service.rtdn(RTDN, _notice(package="another.app"))
    other = {
        "message": {
            "data": base64.b64encode(
                json.dumps({"packageName": "ai.rohini.app", "testNotification": {}}).encode()
            ).decode()
        }
    }
    assert await service.rtdn(RTDN, json.dumps(other).encode())
    assert google.asked == [] and db.named("billing_play_apply") == []


@pytest.mark.anyio
async def test_unreachable_google_answers_503_so_pubsub_retries() -> None:
    with pytest.raises(AppError) as err:
        await _service(_plan_db(), FakeGoogle(reachable=False)).rtdn(RTDN, _notice())
    assert err.value.status_code == 503


@pytest.mark.anyio
async def test_a_notice_for_the_wrong_product_changes_nothing_but_is_acknowledged() -> None:
    db = _plan_db()
    assert await _service(db, FakeGoogle(_sub(product_id="other_product"))).rtdn(RTDN, _notice())
    assert db.named("billing_play_apply") == []


@pytest.mark.anyio
async def test_notices_still_work_when_new_subscriptions_are_switched_off() -> None:
    db = _plan_db()
    assert await _service(db, FakeGoogle(_sub(acknowledged=True)), enabled=False).rtdn(RTDN, _notice())
    assert db.named("billing_play_apply")


# ── manual invoices and the accountant's record ────────────────────────────────────────────────
def _invoice_row(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": INVOICE,
        "partner_id": PARTNER,
        "partner_code": "CLINICA1",
        "invoice_number": "RAI/2026-27/00001",
        "period_months": 1,
        "base_amount_paise": 199900,
        "gst_rate_bp": 1800,
        "gst_amount_paise": 35982,
        "total_paise": 235882,
        "currency": "INR",
        "sac_code": "TO_CONFIRM",
        "tax_confirmed": False,
        "buyer_name": "Clinic A",
        "buyer_gstin": None,
        "status": "issued",
        "created_at": datetime(2026, 11, 25, tzinfo=UTC),
        "paid_at": None,
        "payment_provider": None,
        "provider_payment_id": None,
        "refunded_paise": 0,
    }
    base.update(kw)
    return base


def test_csv_lists_amounts_in_rupees_flags_unconfirmed_tax_and_neutralises_formulas() -> None:
    import asyncio

    row = _invoice_row(buyer_name='=HYPERLINK("http://x")')
    db = FakeDb(answers={"admin_invoice_list": [row]})
    text = asyncio.run(_service(db).invoices_csv())
    lines = text.strip().split("\n")
    assert lines[0].startswith("invoice_number,date,clinic_code")
    assert "1999.00,18,359.82,2358.82" in lines[1]
    assert "NO (accountant to confirm)" in lines[1]
    assert "'=HYPERLINK" in lines[1] and ",=HYPERLINK" not in lines[1]


@pytest.mark.anyio
async def test_manual_payment_records_once_and_audits_without_the_reference() -> None:
    audit = FakeAudit()
    db = FakeDb(
        answers={
            "admin_invoice_get": [_invoice_row()],
            "billing_payment_apply": [
                {"o_partner": PARTNER, "o_new": True, "o_paid_through": None, "o_invoice_number": "x"}
            ],
        }
    )
    await _service(db, audit=audit).mark_paid_manually(ADMIN, INVOICE, "UPI-REF-1")
    assert (
        db.named("billing_payment_apply")[0]["p"] == "manual"
        and db.named("billing_payment_apply")[0]["a"] == 235882
    )
    assert [a for a, _ in audit.events] == [AuditAction.BILLING_PAYMENT_RECORD]
    assert "UPI-REF-1" not in json.dumps([m for _, m in audit.events], default=str)


@pytest.mark.anyio
async def test_a_wrong_amount_or_settled_invoice_is_refused() -> None:
    for marker, code in (("amount_mismatch", 400), ("invoice_already_paid", 400), ("invoice_void", 400)):
        db = FakeDb(answers={"admin_invoice_get": [_invoice_row()]}, fail={"billing_payment_apply": marker})
        with pytest.raises(AppError) as err:
            await _service(db).mark_paid_manually(ADMIN, INVOICE, "UPI-REF-1")
        assert err.value.status_code in (code, 409)


# ── over HTTP ───────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def _client(
    db: FakeDb, keys: KeyPair, service: BillingService, *, admin: bool = False
) -> Iterator[TestClient]:
    settings = Settings(
        environment="test",
        supabase_jwt_issuer=ISSUER,
        admin_user_ids=[USER] if admin else [],
        _env_file=None,
    )
    app = create_app(settings, database=db, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    app.state.billing = service
    with TestClient(app) as c:
        yield c


def _auth(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


def test_owner_routes_are_not_found_for_everyone_else(keys: KeyPair) -> None:
    db = FakeDb()
    for c in _client(db, keys, _service(db)):
        for method, path in (
            ("get", "/api/v1/admin/billing/settings"),
            ("get", "/api/v1/admin/billing/invoices"),
            ("get", "/api/v1/admin/billing/invoices.csv"),
            ("post", "/api/v1/admin/billing/sweep"),
            ("post", f"/api/v1/admin/partners/{PARTNER}/invoices"),
        ):
            r = (
                getattr(c, method)(path, headers=_auth(keys))
                if method == "get"
                else c.post(path, headers=_auth(keys), json={})
            )
            assert r.status_code == 404, path
        assert c.get("/api/v1/admin/billing/settings").status_code == 401


def test_owner_creates_an_invoice(keys: KeyPair) -> None:
    db = FakeDb(
        answers={
            "admin_invoice_create": [{"o_id": INVOICE, "o_invoice_number": "n", "o_total_paise": 1}],
            "admin_invoice_get": [_invoice_row()],
        }
    )
    audit = FakeAudit()
    for c in _client(db, keys, _service(db, audit=audit), admin=True):
        r = c.post(
            f"/api/v1/admin/partners/{PARTNER}/invoices",
            headers=_auth(keys),
            json={"months": 1, "buyer_name": "Clinic A"},
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert (
            body["total_paise"] == 235882
            and body["tax_confirmed"] is False
            and "payment_link_url" not in body
        )
        assert body["invoice_number"].startswith("RAI/")
    assert [a for a, _ in audit.events] == [AuditAction.BILLING_INVOICE_CREATE]


def test_owner_settings_show_placeholders_and_the_switch(keys: KeyPair) -> None:
    row = {
        "default_monthly_price_inr": 1999,
        "gst_rate_bp": 1800,
        "sac_code": "TO_CONFIRM",
        "invoice_prefix": "RAI",
        "grace_days": 7,
        "tax_confirmed": False,
    }
    db = FakeDb(
        answers={"admin_billing_settings_get": [row], "admin_billing_settings_set": [{"_scalar": True}]}
    )
    for c in _client(db, keys, _service(db, enabled=False), admin=True):
        r = c.get("/api/v1/admin/billing/settings", headers=_auth(keys))
        assert (
            r.status_code == 200
            and r.json()["play_available"] is False
            and r.json()["tax_confirmed"] is False
        )
        put = c.put(
            "/api/v1/admin/billing/settings", headers=_auth(keys), json={**row, "tax_confirmed": True}
        )
        assert put.status_code == 200
        assert db.named("admin_billing_settings_set")[0]["t"] is True


def test_owner_csv_download(keys: KeyPair) -> None:
    db = FakeDb(answers={"admin_invoice_list": [_invoice_row()]})
    for c in _client(db, keys, _service(db), admin=True):
        r = c.get("/api/v1/admin/billing/invoices.csv", headers=_auth(keys))
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
        assert "RAI/2026-27/00001" in r.text


def test_clinic_sees_its_own_plan_and_the_play_ids_only_while_on(keys: KeyPair) -> None:
    db = _plan_db()
    for c in _client(db, keys, _service(db, FakeGoogle(_sub()))):
        r = c.get(f"/api/v1/clinic/{PARTNER}/billing", headers=_auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["subscription_status"] == "trial" and "trial_ends_at" in body
        assert body["play_product_id"] == PRODUCT and body["play_account_id"] == clinic_account_hash(PARTNER)
        assert body["manage_url"].startswith("https://play.google.com/store/account/subscriptions")
        assert "monthly_price_inr" not in body and "price" not in json.dumps(body).lower().replace(
            "play_product", ""
        )
    for c in _client(db, keys, _service(db, FakeGoogle(_sub()), enabled=False)):
        body = c.get(f"/api/v1/clinic/{PARTNER}/billing", headers=_auth(keys)).json()
        assert "play_product_id" not in body and "play_account_id" not in body


def test_a_non_member_gets_not_found(keys: KeyPair) -> None:
    db = _plan_db(clinic_billing_plan=[])
    for c in _client(db, keys, _service(db, FakeGoogle(_sub()))):
        assert c.get(f"/api/v1/clinic/{PARTNER}/billing", headers=_auth(keys)).status_code == 404
        r = c.post(
            f"/api/v1/clinic/{PARTNER}/billing/play/confirm",
            headers=_auth(keys),
            json={"product_id": PRODUCT, "purchase_token": TOKEN},
        )
        assert r.status_code == 404


def test_confirm_over_http(keys: KeyPair) -> None:
    db = _plan_db()
    for c in _client(db, keys, _service(db, FakeGoogle(_sub(acknowledged=True)))):
        r = c.post(
            f"/api/v1/clinic/{PARTNER}/billing/play/confirm",
            headers=_auth(keys),
            json={"product_id": PRODUCT, "purchase_token": TOKEN},
        )
        assert r.status_code == 200 and r.json() == {"subscription_status": "active"}


def test_rtdn_over_http_needs_the_secret_and_no_login(keys: KeyPair) -> None:
    db = _plan_db()
    google = FakeGoogle(_sub(acknowledged=True))
    for c in _client(db, keys, _service(db, google)):
        assert c.post("/api/v1/payments/google-play/clinic-rtdn", content=_notice()).status_code == 404
        assert (
            c.post("/api/v1/payments/google-play/clinic-rtdn?token=wrong", content=_notice()).status_code
            == 404
        )
        ok = c.post(f"/api/v1/payments/google-play/clinic-rtdn?token={RTDN}", content=_notice())
        assert ok.status_code == 200 and google.asked == [TOKEN]


def test_sweep_reports_what_moved(keys: KeyPair) -> None:
    audit = FakeAudit()
    db = FakeDb(answers={"admin_billing_sweep": [{"o_past_due": 2, "o_cancelled": 1}]})
    for c in _client(db, keys, _service(db, audit=audit), admin=True):
        r = c.post("/api/v1/admin/billing/sweep", headers=_auth(keys))
        assert r.status_code == 200 and r.json() == {"moved_to_past_due": 2, "cancelled": 1}
    assert [a for a, _ in audit.events] == [AuditAction.BILLING_SWEEP]


def _user() -> Any:
    from app.auth.dependencies import CurrentUser

    return CurrentUser(USER)
