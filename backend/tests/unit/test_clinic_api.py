"""/clinic (a clinic's members, and a patient sending a case) and the admin call that adds a member: full
request/response round trip against a fake database."""

import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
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
PARTNER = uuid.UUID("55555555-5555-4555-8555-555555555555")
OTHER = uuid.UUID("66666666-6666-4666-8666-666666666666")
CASE = uuid.UUID("22222222-2222-4222-8222-222222222222")
RUN = uuid.UUID("33333333-3333-4333-8333-333333333333")
LINK = uuid.UUID("44444444-4444-4444-8444-444444444444")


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


@dataclass
class FakeDb:
    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    fail: dict[str, str] = field(default_factory=dict)

    def _match(self, sql: str) -> str:
        for name in self.answers.keys() | self.fail.keys():
            if name in sql:
                return name
        raise AssertionError(f"no fake answer configured for: {sql}")

    def _conn(self) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql = str(statement)
                name = db._match(sql)
                if name in db.fail:
                    raise DBAPIError(sql, params, Exception(db.fail[name]))
                return Rows(db.answers[name])

        return Conn()

    @asynccontextmanager
    async def user_session(self, user: Any) -> Any:
        yield self._conn()

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        yield self._conn()


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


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


def _clinic_row(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": PARTNER,
        "code": "CLINICA1",
        "label": "City Clinic",
        "kind": "clinic",
        "subscription_tier": "clinic",
        "subscription_status": "trial",
        "monthly_price_inr": None,
        "trial_ends_at": datetime.now(UTC) + timedelta(days=9, hours=12),
        "accepting": True,
    }
    base.update(overrides)
    return base


# ── a member's workspace ────────────────────────────────────────────────────────────────────────
def test_my_clinics_shows_the_trial_days_left_and_never_a_null(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my": [_clinic_row()]})
    for c in client(fake, keys):
        r = c.get("/api/v1/clinic/me", headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()["clinics"][0]
        assert body["label"] == "City Clinic" and body["subscription_status"] == "trial"
        assert body["trial_days_left"] == 10 and body["accepting"] is True
        assert "monthly_price_inr" not in body  # absent, never null: nothing is priced during the trial


def test_my_clinics_is_empty_for_an_ordinary_account(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my": []})
    for c in client(fake, keys):
        r = c.get("/api/v1/clinic/me", headers=auth(keys))
        assert r.status_code == 200 and r.json() == {"clinics": []}


def test_a_paid_clinic_carries_its_price_and_no_trial_days(keys: KeyPair) -> None:
    row = _clinic_row(subscription_status="active", monthly_price_inr=1999, trial_ends_at=None)
    fake = FakeDb(answers={"clinic_my": [row]})
    for c in client(fake, keys):
        body = c.get("/api/v1/clinic/me", headers=auth(keys)).json()["clinics"][0]
        assert body["monthly_price_inr"] == 1999 and "trial_days_left" not in body


def test_clinic_routes_need_sign_in(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert c.get("/api/v1/clinic/me").status_code == 401
        assert c.get("/api/v1/clinic/lookup?code=CLINICA1").status_code == 401
        assert c.get(f"/api/v1/clinic/{PARTNER}/inbox").status_code == 401


def test_stats_for_a_member(keys: KeyPair) -> None:
    row = {
        "received": 12,
        "opened": 9,
        "estimated_minutes_saved": 18,
        "nearby_viewed": 40,
        "nearby_called": 5,
        "nearby_directions": 3,
        "nearby_booked": 1,
    }
    fake = FakeDb(answers={"clinic_stats": [row]})
    for c in client(fake, keys):
        r = c.get(f"/api/v1/clinic/{PARTNER}/stats", headers=auth(keys))
        assert r.status_code == 200, r.text
        assert r.json()["estimated_minutes_saved"] == 18 and r.json()["received"] == 12


def test_stats_for_a_non_member_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_stats": []})
    for c in client(fake, keys):
        assert c.get(f"/api/v1/clinic/{PARTNER}/stats", headers=auth(keys)).status_code == 404


def test_inbox_lists_cases_newest_first(keys: KeyPair) -> None:
    now = datetime.now(UTC)
    fake = FakeDb(
        answers={
            "clinic_my": [_clinic_row()],
            "clinic_inbox(": [
                {
                    "id": LINK,
                    "received_at": now,
                    "opened": True,
                    "last_opened_at": now,
                    "patient_label": None,
                },
                {
                    "id": OTHER,
                    "received_at": now,
                    "opened": False,
                    "last_opened_at": None,
                    "patient_label": None,
                },
            ],
        }
    )
    for c in client(fake, keys):
        r = c.get(f"/api/v1/clinic/{PARTNER}/inbox", headers=auth(keys))
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert [i["opened"] for i in items] == [True, False]
        assert "last_opened_at" not in items[1]
        assert set(items[0]) == {
            "id",
            "received_at",
            "opened",
            "last_opened_at",
        }  # no patient detail in the list


def test_inbox_of_a_clinic_you_do_not_belong_to_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my": [_clinic_row(id=OTHER)], "clinic_inbox(": []})
    for c in client(fake, keys):
        assert c.get(f"/api/v1/clinic/{PARTNER}/inbox", headers=auth(keys)).status_code == 404


def test_open_a_case_from_the_inbox(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_inbox_open": [{"case_report": {"headline": "x"}}]})
    for c in client(fake, keys):
        r = c.get(f"/api/v1/clinic/{PARTNER}/inbox/{LINK}", headers=auth(keys))
        assert r.status_code == 200, r.text
        assert r.json() == {"case_report": {"headline": "x"}}  # no owner, case or run id


def test_open_a_case_that_is_not_yours_to_open_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_inbox_open": []})
    for c in client(fake, keys):
        assert c.get(f"/api/v1/clinic/{PARTNER}/inbox/{LINK}", headers=auth(keys)).status_code == 404


# ── a patient scanning the clinic's QR code ─────────────────────────────────────────────────────
def test_lookup_names_a_clinic_that_is_taking_cases(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_lookup": [{"label": "City Clinic", "kind": "clinic", "city": None}]})
    for c in client(fake, keys):
        r = c.get("/api/v1/clinic/lookup?code=clinica1", headers=auth(keys))
        assert r.status_code == 200, r.text
        assert r.json() == {"label": "City Clinic", "kind": "clinic"}


def test_lookup_of_an_unknown_or_closed_clinic_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_lookup": []})
    for c in client(fake, keys):
        assert c.get("/api/v1/clinic/lookup?code=NOSUCH1", headers=auth(keys)).status_code == 404


def test_send_a_case(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_send_case": [{"_scalar": True}]})
    for c in client(fake, keys):
        body = {"code": "CLINICA1", "case_id": str(CASE), "run_id": str(RUN), "consent": True}
        assert c.post("/api/v1/clinic/send", json=body, headers=auth(keys)).status_code == 204


def test_send_to_a_clinic_that_is_not_taking_cases_is_not_found_and_never_says_why(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_send_case": [{"_scalar": False}]})
    for c in client(fake, keys):
        body = {"code": "CLINICA1", "case_id": str(CASE), "run_id": str(RUN), "consent": True}
        r = c.post("/api/v1/clinic/send", json=body, headers=auth(keys))
        assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_send_a_case_that_is_not_finished_is_a_conflict(keys: KeyPair) -> None:
    fake = FakeDb(fail={"clinic_send_case": "run_not_shareable"})
    for c in client(fake, keys):
        body = {"code": "CLINICA1", "case_id": str(CASE), "run_id": str(RUN), "consent": True}
        r = c.post("/api/v1/clinic/send", json=body, headers=auth(keys))
        assert r.status_code == 409 and r.json()["error"]["code"] == "SHARE_LINK_NOT_READY"


def test_send_rejects_a_malformed_id_before_touching_the_database(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        body = {"code": "CLINICA1", "case_id": "not-a-uuid", "run_id": str(RUN)}
        assert c.post("/api/v1/clinic/send", json=body, headers=auth(keys)).status_code == 422


def test_send_rejects_a_malformed_code_before_touching_the_database(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):  # no answers configured: a database call would raise
        body = {"code": "x", "case_id": str(CASE), "run_id": str(RUN)}
        assert c.post("/api/v1/clinic/send", json=body, headers=auth(keys)).status_code == 422


# ── administration ──────────────────────────────────────────────────────────────────────────────
def test_admin_adds_a_member_by_email(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_member_add": [{"_scalar": True}]})
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER}/members",
            json={"email": "doc@clinic.example"},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 204, r.text


def test_admin_add_member_for_an_unknown_account_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_member_add": [{"_scalar": False}]})
    for c in client(fake, keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER}/members",
            json={"email": "nobody@example.com"},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 404


def test_admin_add_member_is_hidden_from_a_non_administrator(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys, admin=True):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER}/members",
            json={"email": "doc@clinic.example"},
            headers=auth(keys, USER),
        )
        assert r.status_code == 404


def test_admin_cannot_put_a_partner_back_on_a_free_trial(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys, admin=True):  # refused before any database call
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER}/subscription",
            json={"subscription_tier": "clinic", "monthly_price_inr": 1999, "subscription_status": "trial"},
            headers=auth(keys, ADMIN),
        )
        assert r.status_code == 422


def test_a_label_the_patient_typed_reaches_the_clinic_inbox(keys: KeyPair) -> None:
    now = datetime.now(UTC)
    row = {
        "id": LINK,
        "received_at": now,
        "opened": False,
        "last_opened_at": None,
        "patient_label": "Asha, ends 1122",
    }
    fake = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_inbox(": [row]})
    for c in client(fake, keys):
        item = c.get(f"/api/v1/clinic/{PARTNER}/inbox", headers=auth(keys)).json()["items"][0]
        assert item["patient_label"] == "Asha, ends 1122"


def test_sending_needs_explicit_consent(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):  # refused before any database call
        base = {"code": "CLINICA1", "case_id": str(CASE), "run_id": str(RUN)}
        assert c.post("/api/v1/clinic/send", json=base, headers=auth(keys)).status_code == 422
        no = {**base, "consent": False}
        assert c.post("/api/v1/clinic/send", json=no, headers=auth(keys)).status_code == 422


def test_send_accepts_a_label_and_rejects_an_overlong_one(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_send_case": [{"_scalar": True}]})
    for c in client(fake, keys):
        base = {"code": "CLINICA1", "case_id": str(CASE), "run_id": str(RUN), "consent": True}
        ok = c.post("/api/v1/clinic/send", json={**base, "label": "Asha K"}, headers=auth(keys))
        assert ok.status_code == 204, ok.text
        long = c.post("/api/v1/clinic/send", json={**base, "label": "x" * 81}, headers=auth(keys))
        assert long.status_code == 422
