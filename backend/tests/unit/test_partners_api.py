"""/partners (an account's own check/redeem) and /admin/partners (administrators only): full request/response
round trip."""

import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.db.database import SystemOperation
from app.main import create_app
from tests.support import ISSUER, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
ADMIN = uuid.UUID("99999999-9999-4999-8999-999999999999")
PARTNER_ID = uuid.UUID("55555555-5555-4555-8555-555555555555")


class Rows:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def one(self) -> dict[str, Any]:
        return self._rows[0]

    def scalar(self) -> Any:
        return self._rows[0]["_scalar"] if self._rows else None

    def scalar_one(self) -> Any:
        return self._rows[0]["_scalar"]

    def mappings(self) -> "Rows":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self._rows

    def first(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None


@dataclass
class FakeDb:
    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    fail: dict[str, str] = field(default_factory=dict)

    def _match(self, sql: str) -> str:
        for name in self.answers.keys() | self.fail.keys():
            if name in sql:
                return name
        raise AssertionError(f"no fake answer configured for: {sql}")

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql = str(statement)
                name = db._match(sql)
                if name in db.fail:
                    raise DBAPIError(sql, params, Exception(db.fail[name]))
                return Rows(db.answers[name])

        yield Conn()


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def _row(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": PARTNER_ID,
        "code": "APOLLO2026",
        "label": "Apollo Hospitals",
        "bonus_credits": 3,
        "active": True,
        "created_at": datetime.now(UTC),
        "redemptions": 0,
        "subscription_tier": "solo_doctor",
        "subscription_status": "trial",
        "monthly_price_inr": None,
        "trial_ends_at": datetime.now(UTC),
        "featured": False,
        "hidden": False,
        "phone_verified": True,
        "recent_reports": 0,
    }
    base.update(overrides)
    return base


def client(fake: FakeDb, keys: KeyPair, *, admin: bool = False) -> Iterator[TestClient]:
    settings = Settings(
        environment="test",
        supabase_jwt_issuer=ISSUER,
        admin_user_ids=[ADMIN] if admin else [],
        _env_file=None,
    )
    app = create_app(settings, database=fake, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c


def auth(keys: KeyPair, user: uuid.UUID = USER) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(user))}"}


# ── an account's own check/redeem ───────────────────────────────────────────────────────────────
def test_check_returns_the_offer(keys: KeyPair) -> None:
    fake = FakeDb(answers={"partner_code_check": [{"label": "Apollo Hospitals", "bonus_credits": 3}]})
    for c in client(fake, keys):
        r = c.post("/api/v1/partners/check", json={"code": "apollo2026"}, headers=auth(keys))
        assert r.status_code == 200, r.text
        assert r.json() == {"offer": {"label": "Apollo Hospitals", "bonus_credits": 3}}


def test_check_an_unknown_code_returns_no_offer_not_an_error(keys: KeyPair) -> None:
    fake = FakeDb(answers={"partner_code_check": []})
    for c in client(fake, keys):
        r = c.post("/api/v1/partners/check", json={"code": "nosuch1"}, headers=auth(keys))
        assert r.status_code == 200, r.text
        assert r.json() == {}


def test_check_needs_sign_in(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys):
        r = c.post("/api/v1/partners/check", json={"code": "apollo2026"})
        assert r.status_code == 401


def test_redeem_returns_the_bonus_and_balance(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "partner_redeem": [{"label": "Apollo Hospitals", "bonus_credits": 3}],
            "credits_balance": [{"_scalar": 4}],
        }
    )
    for c in client(fake, keys):
        r = c.post("/api/v1/partners/redeem", json={"code": "apollo2026"}, headers=auth(keys))
        assert r.status_code == 200, r.text
        assert r.json() == {"label": "Apollo Hospitals", "bonus_credits": 3, "balance": 4}


def test_redeem_a_second_code_is_a_clear_conflict(keys: KeyPair) -> None:
    fake = FakeDb(fail={"partner_redeem": "partner_already_used"})
    for c in client(fake, keys):
        r = c.post("/api/v1/partners/redeem", json={"code": "apollo2026"}, headers=auth(keys))
        assert r.status_code == 409, r.text
        assert r.json()["error"]["code"] == "PARTNER_CODE_ALREADY_USED"


def test_redeem_an_invalid_code_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(fail={"partner_redeem": "partner_code_invalid"})
    for c in client(fake, keys):
        r = c.post("/api/v1/partners/redeem", json={"code": "nosuch1"}, headers=auth(keys))
        assert r.status_code == 404, r.text
        assert r.json()["error"]["code"] == "PARTNER_CODE_INVALID"


def test_redeem_rejects_a_code_shape_that_is_too_short(keys: KeyPair) -> None:
    fake = FakeDb()  # no answers configured: a database call here would raise AssertionError
    for c in client(fake, keys):
        r = c.post("/api/v1/partners/redeem", json={"code": "ab"}, headers=auth(keys))
        assert r.status_code == 422


# ── administration ──────────────────────────────────────────────────────────────────────────────
def test_admin_create_a_partner(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_create": [_row()]})
    for c in client(fake, keys, admin=True):
        r = c.post(
            "/api/v1/admin/partners",
            json={"code": "apollo2026", "label": "Apollo Hospitals", "bonus_credits": 3},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["code"] == "APOLLO2026" and body["redemptions"] == 0


def test_admin_create_opens_a_free_trial_never_a_bill(keys: KeyPair) -> None:
    # A new partner always starts unfeatured and unbilled, whatever tier it is on — see migration
    # 20261119000001: billing is a deliberate, later step, never implied by creation.
    fake = FakeDb(answers={"admin_partner_create": [_row(subscription_tier="hospital")]})
    for c in client(fake, keys, admin=True):
        r = c.post(
            "/api/v1/admin/partners",
            json={
                "code": "apollo2026",
                "label": "Apollo",
                "bonus_credits": 3,
                "subscription_tier": "hospital",
            },
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["subscription_status"] == "trial"
        assert body["featured"] is False
        assert "monthly_price_inr" not in body  # absent, never null (ADR 0001): a trial has no price


def test_admin_routes_are_hidden_from_a_non_administrator(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys, admin=True):
        r = c.get("/api/v1/admin/partners", headers=auth(keys, USER))  # USER is not the configured admin
        assert r.status_code == 404


def test_admin_list_never_carries_an_owner_identifier(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_list": [_row(redemptions=5)]})
    for c in client(fake, keys, admin=True):
        r = c.get("/api/v1/admin/partners", headers=auth(keys, ADMIN))
        assert r.status_code == 200, r.text
        body = r.json()["partners"]
        assert len(body) == 1 and body[0]["redemptions"] == 5
        assert "owner_user_id" not in body[0] and "user_id" not in body[0]


def test_admin_set_active(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_set_active": [{"_scalar": False}]})
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/active", json={"active": False}, headers=auth(keys, ADMIN)
        )
        assert r.status_code == 200, r.text
        assert r.json() == {"active": False}


def test_admin_set_active_on_an_unknown_partner_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_set_active": []})
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/active", json={"active": True}, headers=auth(keys, ADMIN)
        )
        assert r.status_code == 404


def test_admin_set_limits_caps_a_code(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_set_limits": [{"_scalar": True}]})
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/limits",
            json={"max_redemptions": 50, "expires_at": "2027-03-31T00:00:00Z"},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 204, r.text
        bad = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/limits",
            json={"max_redemptions": 0},
            headers=auth(keys, ADMIN),
        )
        assert bad.status_code == 422  # a cap of zero is not a cap; use the active switch


def test_admin_set_limits_on_an_unknown_partner_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_set_limits": [{"_scalar": False}]})
    for c in client(fake, keys, admin=True):
        r = c.put(f"/api/v1/admin/partners/{PARTNER_ID}/limits", json={}, headers=auth(keys, ADMIN))
        assert r.status_code == 404


def test_admin_set_limits_is_for_administrators_only(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_set_limits": [{"_scalar": True}]})
    for c in client(fake, keys, admin=False):
        r = c.put(f"/api/v1/admin/partners/{PARTNER_ID}/limits", json={}, headers=auth(keys, ADMIN))
        assert r.status_code == 404


def test_admin_set_subscription_moves_a_partner_onto_a_paid_tier(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_set_subscription": [{"_scalar": True}]})
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/subscription",
            json={
                "subscription_tier": "hospital",
                "monthly_price_inr": 14999,
                "subscription_status": "active",
            },
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 200, r.text
        assert r.json() == {
            "subscription_tier": "hospital",
            "monthly_price_inr": 14999,
            "subscription_status": "active",
        }


def test_admin_set_subscription_on_an_unknown_partner_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_set_subscription": [{"_scalar": False}]})
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/subscription",
            json={"subscription_tier": "hospital", "monthly_price_inr": 14999},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 404


def test_admin_set_subscription_is_hidden_from_a_non_administrator(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/subscription",
            json={"subscription_tier": "hospital", "monthly_price_inr": 14999},
            headers=auth(keys, USER),
        )
        assert r.status_code == 404


# ── nearby discovery and leads ──────────────────────────────────────────────────────────────────
def test_nearby_never_returns_a_featured_flag(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "partners_nearby": [
                {
                    "id": PARTNER_ID,
                    "code": "NARAYANABGLR",
                    "label": "Narayana Health",
                    "kind": "hospital",
                    "city": "Bengaluru",
                    "specialty": "Orthopaedics",
                    "phone": None,
                    "booking_url": None,
                    "featured": True,
                    "distance_km": 4.2,
                }
            ]
        }
    )
    for c in client(fake, keys):
        r = c.get("/api/v1/partners/nearby?lat=12.9716&lng=77.5946&radius_km=25", headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()["partners"]
        assert len(body) == 1 and body[0]["code"] == "NARAYANABGLR"
        assert "featured" not in body[0], "no paid ranking and no featured flag for patients"
        assert body[0]["distance_km"] == 4.2


def test_nearby_needs_sign_in(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys):
        r = c.get("/api/v1/partners/nearby?lat=12.9716&lng=77.5946")
        assert r.status_code == 401


def test_nearby_rejects_an_out_of_range_coordinate(keys: KeyPair) -> None:
    fake = FakeDb()  # no answers configured: a database call here would raise AssertionError
    for c in client(fake, keys):
        r = c.get("/api/v1/partners/nearby?lat=999&lng=77.5946", headers=auth(keys))
        assert r.status_code == 422


def test_record_lead(keys: KeyPair) -> None:
    fake = FakeDb(answers={"partner_lead_record": [{"_scalar": True}]})
    for c in client(fake, keys):
        r = c.post(f"/api/v1/partners/{PARTNER_ID}/lead", json={"action": "called"}, headers=auth(keys))
        assert r.status_code == 204, r.text


def test_record_lead_rejects_an_unknown_action(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys):
        r = c.post(f"/api/v1/partners/{PARTNER_ID}/lead", json={"action": "bogus"}, headers=auth(keys))
        assert r.status_code == 422


def test_admin_leads_summary_is_aggregate_only(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "admin_partner_leads_summary": [
                {
                    "partner_id": PARTNER_ID,
                    "code": "APOLLOBGLR",
                    "label": "Apollo Bengaluru",
                    "featured": False,
                    "subscription_tier": "hospital",
                    "subscription_status": "active",
                    "monthly_price_inr": 14999,
                    "viewed": 10,
                    "called": 4,
                    "directions": 2,
                    "booked": 1,
                }
            ]
        }
    )
    for c in client(fake, keys, admin=True):
        r = c.get("/api/v1/admin/partners/leads", headers=auth(keys, ADMIN))
        assert r.status_code == 200, r.text
        body = r.json()["leads"]
        assert len(body) == 1 and body[0]["called"] == 4 and body[0]["booked"] == 1
        assert "owner_user_id" not in body[0]


def test_admin_leads_summary_is_hidden_from_a_non_administrator(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys, admin=True):
        r = c.get("/api/v1/admin/partners/leads", headers=auth(keys, USER))
        assert r.status_code == 404


def test_admin_create_accepts_the_discovery_fields(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_create": [_row(code="APOLLOBGLR", label="Apollo Bengaluru")]})
    for c in client(fake, keys, admin=True):
        r = c.post(
            "/api/v1/admin/partners",
            json={
                "code": "apollobglr",
                "label": "Apollo Bengaluru",
                "bonus_credits": 2,
                "kind": "hospital",
                "city": "Bengaluru",
                "lat": 12.9716,
                "lng": 77.5946,
                "specialty": "Cardiology",
                "phone": "+91 9900011122",
                "booking_url": "https://apollo.example.com/book",
                "subscription_tier": "hospital",
                "trial_days": 30,
            },
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 201, r.text
        assert r.json()["code"] == "APOLLOBGLR"


def test_admin_create_rejects_a_booking_url_that_is_not_https(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys, admin=True):
        r = c.post(
            "/api/v1/admin/partners",
            json={"code": "apollobglr", "label": "Apollo", "booking_url": "http://insecure.example.com"},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 422


# ── patient reports, and what an administrator does about them ─────────────────────────────────
def test_report_a_listing(keys: KeyPair) -> None:
    fake = FakeDb(answers={"partner_report_record": [{"_scalar": True}]})
    for c in client(fake, keys):
        r = c.post(f"/api/v1/partners/{PARTNER_ID}/report", json={"reason": "no_answer"}, headers=auth(keys))
        assert r.status_code == 204, r.text


def test_report_answers_the_same_for_a_listing_that_is_not_there(keys: KeyPair) -> None:
    fake = FakeDb(answers={"partner_report_record": [{"_scalar": False}]})
    for c in client(fake, keys):
        r = c.post(f"/api/v1/partners/{PARTNER_ID}/report", json={"reason": "closed"}, headers=auth(keys))
        assert r.status_code == 204, r.text  # never says whether the listing exists


def test_report_rejects_an_unknown_reason_and_needs_sign_in(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        bad = c.post(f"/api/v1/partners/{PARTNER_ID}/report", json={"reason": "rude"}, headers=auth(keys))
        assert bad.status_code == 422
        assert c.post(f"/api/v1/partners/{PARTNER_ID}/report", json={"reason": "closed"}).status_code == 401


def test_admin_list_shows_what_needs_a_look(keys: KeyPair) -> None:
    row = _row(hidden=True, phone_verified=False, recent_reports=3)
    fake = FakeDb(answers={"admin_partner_list": [row]})
    for c in client(fake, keys, admin=True):
        body = c.get("/api/v1/admin/partners", headers=auth(keys, ADMIN)).json()["partners"][0]
        assert body["hidden"] is True and body["phone_verified"] is False and body["recent_reports"] == 3


def test_admin_clears_reports_and_confirms_a_phone(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "admin_partner_clear_reports": [{"_scalar": True}],
            "admin_partner_set_phone_verified": [{"_scalar": True}],
        }
    )
    for c in client(fake, keys, admin=True):
        r = c.delete(f"/api/v1/admin/partners/{PARTNER_ID}/reports", headers=auth(keys, ADMIN))
        assert r.status_code == 204, r.text
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/phone-verified",
            json={"verified": True},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 204, r.text


def test_admin_report_tools_are_hidden_from_a_non_administrator(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys, admin=True):
        assert (
            c.delete(f"/api/v1/admin/partners/{PARTNER_ID}/reports", headers=auth(keys, USER)).status_code
            == 404
        )
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER_ID}/phone-verified",
            json={"verified": True},
            headers=auth(keys, USER),
        )
        assert r.status_code == 404
