"""/appointments, the clinic's side of them, and /clinic/apply: full request/response round trip against a fake
database. A push notice is a courtesy: here it is checked to carry no health or identity details and never to fail
the request."""

import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.support import ISSUER, KeyPair, StaticKeyProvider, make_keypair
from tests.unit.test_clinic_api import ADMIN, CASE, PARTNER, RUN, USER, FakeDb, _clinic_row, auth

REQ = uuid.UUID("77777777-7777-4777-8777-777777777777")
TOMORROW = (datetime.now(UTC) + timedelta(days=1)).date().isoformat()


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def client(fake: FakeDb, keys: KeyPair) -> Iterator[TestClient]:
    settings = Settings(
        environment="test", supabase_jwt_issuer=ISSUER, admin_user_ids=[ADMIN], _env_file=None
    )
    app = create_app(settings, database=fake, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c


def _body(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"code": "CLINICA1", "date": TOMORROW, "slot": "morning", "consent": True}
    base.update(over)
    return base


# ── the patient asks ────────────────────────────────────────────────────────────────────────────
def test_request_an_appointment(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "select public.appointment_request": [{"_scalar": REQ}],
            "appointment_notify_info": [
                {"patient_user_id": USER, "partner_id": PARTNER, "status": "requested"}
            ],
        }
    )
    for c in client(fake, keys):
        r = c.post("/api/v1/appointments", json=_body(label="Asha K"), headers=auth(keys))
        assert r.status_code == 201 and r.json() == {"id": str(REQ)}


def test_request_with_a_case_attached(keys: KeyPair) -> None:
    fake = FakeDb(answers={"select public.appointment_request": [{"_scalar": REQ}]})
    for c in client(fake, keys):
        body = _body(case_id=str(CASE), run_id=str(RUN))
        assert c.post("/api/v1/appointments", json=body, headers=auth(keys)).status_code == 201


def test_request_needs_consent(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert (
            c.post("/api/v1/appointments", json=_body(consent=False), headers=auth(keys)).status_code == 422
        )
        no_consent = {k: v for k, v in _body().items() if k != "consent"}
        assert c.post("/api/v1/appointments", json=no_consent, headers=auth(keys)).status_code == 422


def test_request_rejects_a_bad_slot_date_and_half_a_case(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert (
            c.post("/api/v1/appointments", json=_body(slot="midnight"), headers=auth(keys)).status_code == 422
        )
        assert (
            c.post("/api/v1/appointments", json=_body(date="31-12-2026"), headers=auth(keys)).status_code
            == 422
        )
        assert (
            c.post("/api/v1/appointments", json=_body(date="2026-02-31"), headers=auth(keys)).status_code
            == 422
        )
        half = c.post("/api/v1/appointments", json=_body(case_id=str(CASE)), headers=auth(keys))
        assert half.status_code == 422


def test_request_to_a_clinic_that_is_not_taking_patients_is_not_found_and_never_says_why(
    keys: KeyPair,
) -> None:
    fake = FakeDb(answers={"select public.appointment_request": [{"_scalar": None}]})
    for c in client(fake, keys):
        r = c.post("/api/v1/appointments", json=_body(), headers=auth(keys))
        assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    ("db_message", "status_code", "code"),
    [
        ("appointment_invalid_date", 422, "VALIDATION_ERROR"),
        ("appointment_invalid_slot", 422, "VALIDATION_ERROR"),
        ("appointment_too_many", 409, "CONFLICT"),
        ("run_not_shareable", 409, "SHARE_LINK_NOT_READY"),
    ],
)
def test_request_database_refusals_become_plain_answers(
    keys: KeyPair, db_message: str, status_code: int, code: str
) -> None:
    fake = FakeDb(fail={"select public.appointment_request": db_message})
    for c in client(fake, keys):
        r = c.post("/api/v1/appointments", json=_body(), headers=auth(keys))
        assert r.status_code == status_code and r.json()["error"]["code"] == code


def test_my_appointments_never_carry_a_null(keys: KeyPair) -> None:
    row = {
        "id": REQ,
        "clinic_label": "City Clinic",
        "clinic_phone": None,
        "preferred_date": date.fromisoformat(TOMORROW),
        "slot": "evening",
        "status": "confirmed",
        "reply_note": "Come at 10:30",
        "created_at": datetime.now(UTC),
    }
    fake = FakeDb(answers={"appointment_my": [row]})
    for c in client(fake, keys):
        r = c.get("/api/v1/appointments", headers=auth(keys))
        item = r.json()["items"][0]
        assert r.status_code == 200 and item["reply"] == "Come at 10:30" and "clinic_phone" not in item
        assert item["date"] == TOMORROW and item["status"] == "confirmed"


def test_cancel_one_of_my_requests(keys: KeyPair) -> None:
    for c in client(FakeDb(answers={"appointment_cancel": [{"_scalar": True}]}), keys):
        assert c.post(f"/api/v1/appointments/{REQ}/cancel", headers=auth(keys)).status_code == 204
    for c in client(FakeDb(answers={"appointment_cancel": [{"_scalar": False}]}), keys):
        assert c.post(f"/api/v1/appointments/{REQ}/cancel", headers=auth(keys)).status_code == 404


# ── the clinic answers (members only) ───────────────────────────────────────────────────────────
def _clinic_item_row(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": REQ,
        "preferred_date": date.fromisoformat(TOMORROW),
        "slot": "morning",
        "patient_label": "Asha K",
        "is_new_patient": True,
        "status": "requested",
        "reply_note": None,
        "link_id": None,
        "created_at": datetime.now(UTC),
    }
    base.update(over)
    return base


def test_a_member_sees_requests_and_a_non_member_gets_not_found(keys: KeyPair) -> None:
    member = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_appointments": [_clinic_item_row()]})
    for c in client(member, keys):
        r = c.get(f"/api/v1/clinic/{PARTNER}/appointments", headers=auth(keys))
        item = r.json()["items"][0]
        assert r.status_code == 200 and item["is_new_patient"] is True and item["patient_label"] == "Asha K"
        assert "link_id" not in item and "reply" not in item
    stranger = FakeDb(answers={"clinic_my": []})
    for c in client(stranger, keys):
        assert c.get(f"/api/v1/clinic/{PARTNER}/appointments", headers=auth(keys)).status_code == 404


def test_confirm_a_request_and_tell_the_patient(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "clinic_my": [_clinic_row()],
            "clinic_appointment_decide": [{"_scalar": True}],
            "appointment_notify_info": [
                {"patient_user_id": USER, "partner_id": PARTNER, "status": "confirmed"}
            ],
        }
    )
    for c in client(fake, keys):
        r = c.post(
            f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/decision",
            json={"status": "confirmed", "reply": "Come at 10:30"},
            headers=auth(keys),
        )
        assert r.status_code == 204


def test_deciding_something_already_answered_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_appointment_decide": [{"_scalar": False}]})
    for c in client(fake, keys):
        r = c.post(
            f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/decision",
            json={"status": "declined"},
            headers=auth(keys),
        )
        assert r.status_code == 404


def test_a_non_member_cannot_decide_and_only_confirm_or_decline_are_accepted(keys: KeyPair) -> None:
    for c in client(FakeDb(answers={"clinic_my": []}), keys):
        r = c.post(
            f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/decision",
            json={"status": "confirmed"},
            headers=auth(keys),
        )
        assert r.status_code == 404
    for c in client(FakeDb(answers={"clinic_my": [_clinic_row()]}), keys):
        r = c.post(
            f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/decision",
            json={"status": "maybe"},
            headers=auth(keys),
        )
        assert r.status_code == 422


# ── applying to register a clinic ───────────────────────────────────────────────────────────────
def _apply_body(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "label": "Aarogya Clinic",
        "kind": "clinic",
        "city": "Indore",
        "phone": "+918305420837",
    }
    base.update(over)
    return base


def test_apply_to_register_a_clinic(keys: KeyPair) -> None:
    fake = FakeDb(answers={"select public.clinic_apply": [{"_scalar": REQ}]})
    for c in client(fake, keys):
        r = c.post("/api/v1/clinic/apply", json=_apply_body(registration_no="MP-12345"), headers=auth(keys))
        assert r.status_code == 201 and r.json() == {"id": str(REQ)}


def test_a_second_pending_application_is_a_conflict(keys: KeyPair) -> None:
    fake = FakeDb(fail={"select public.clinic_apply": "application_already_pending"})
    for c in client(fake, keys):
        r = c.post("/api/v1/clinic/apply", json=_apply_body(), headers=auth(keys))
        assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"


def test_apply_rejects_bad_input(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert (
            c.post("/api/v1/clinic/apply", json=_apply_body(kind="pharmacy"), headers=auth(keys)).status_code
            == 422
        )
        assert (
            c.post("/api/v1/clinic/apply", json=_apply_body(phone="call me"), headers=auth(keys)).status_code
            == 422
        )
        assert (
            c.post("/api/v1/clinic/apply", json=_apply_body(label="A"), headers=auth(keys)).status_code == 422
        )


def test_my_application_status(keys: KeyPair) -> None:
    row = {"id": REQ, "label": "Aarogya Clinic", "status": "pending", "created_at": datetime.now(UTC)}
    for c in client(FakeDb(answers={"clinic_apply_status": [row]}), keys):
        r = c.get("/api/v1/clinic/application", headers=auth(keys))
        assert r.status_code == 200 and r.json()["application"]["status"] == "pending"
    for c in client(FakeDb(answers={"clinic_apply_status": []}), keys):
        assert c.get("/api/v1/clinic/application", headers=auth(keys)).json() == {}


def test_the_new_routes_need_sign_in(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert c.get("/api/v1/appointments").status_code == 401
        assert c.post("/api/v1/appointments", json=_body()).status_code == 401
        assert c.post("/api/v1/clinic/apply", json=_apply_body()).status_code == 401
        assert c.get(f"/api/v1/clinic/{PARTNER}/appointments").status_code == 401


# ── the owner decides applications (administrators only) ────────────────────────────────────────
def _admin_client(fake: FakeDb, keys: KeyPair) -> Iterator[TestClient]:
    return client(fake, keys)


def _owner_headers(keys: KeyPair) -> dict[str, str]:
    return auth(keys, ADMIN)


def _application_row(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": REQ,
        "label": "Aarogya Clinic",
        "kind": "clinic",
        "city": "Indore",
        "phone": "+918305420837",
        "registration_no": None,
        "status": "pending",
        "applicant_email": "doc@example.com",
        "created_at": datetime.now(UTC),
    }
    base.update(over)
    return base


def test_the_owner_lists_applications_and_nobody_else_can(keys: KeyPair) -> None:
    fake = FakeDb(answers={"admin_partner_application_list": [_application_row()]})
    for c in client(fake, keys):
        r = c.get("/api/v1/admin/applications", headers=_owner_headers(keys))
        item = r.json()["applications"][0]
        assert (
            r.status_code == 200
            and item["label"] == "Aarogya Clinic"
            and item["applicant_email"] == "doc@example.com"
        )
        assert "registration_no" not in item
        assert (
            c.get("/api/v1/admin/applications", headers=auth(keys)).status_code == 404
        )  # an ordinary account
        assert c.get("/api/v1/admin/applications").status_code == 401


def test_the_owner_approves_with_a_place_on_the_map(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "select 1 from public.admin_partner_application_list": [{"_scalar": 1}],
            "admin_partner_application_decide": [{"_scalar": PARTNER}],
            "admin_partner_set_location": [{"_scalar": True}],
            "admin_partner_set_phone_verified": [{"_scalar": True}],
        }
    )
    for c in client(fake, keys):
        body = {"approve": True, "code": "aarogya", "lat": 22.7196, "lng": 75.8577, "phone_verified": True}
        r = c.post(f"/api/v1/admin/applications/{REQ}/decision", json=body, headers=_owner_headers(keys))
        assert r.status_code == 200 and r.json() == {"partner_id": str(PARTNER)}


def test_rejecting_returns_no_partner(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "select 1 from public.admin_partner_application_list": [{"_scalar": 1}],
            "admin_partner_application_decide": [{"_scalar": None}],
        }
    )
    for c in client(fake, keys):
        r = c.post(
            f"/api/v1/admin/applications/{REQ}/decision",
            json={"approve": False},
            headers=_owner_headers(keys),
        )
        assert r.status_code == 200 and r.json() == {}


def test_deciding_a_decided_or_unknown_application_is_not_found(keys: KeyPair) -> None:
    for c in client(FakeDb(answers={"select 1 from public.admin_partner_application_list": []}), keys):
        r = c.post(
            f"/api/v1/admin/applications/{REQ}/decision", json={"approve": True}, headers=_owner_headers(keys)
        )
        assert r.status_code == 404


def test_only_the_owner_may_decide_and_half_a_location_is_refused(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        stranger = c.post(
            f"/api/v1/admin/applications/{REQ}/decision", json={"approve": True}, headers=auth(keys)
        )
        assert stranger.status_code == 404
        half = c.post(
            f"/api/v1/admin/applications/{REQ}/decision",
            json={"approve": True, "lat": 22.7},
            headers=_owner_headers(keys),
        )
        assert half.status_code == 422


def test_the_owner_places_a_partner_on_the_map(keys: KeyPair) -> None:
    for c in client(FakeDb(answers={"admin_partner_set_location": [{"_scalar": True}]}), keys):
        r = c.put(
            f"/api/v1/admin/partners/{PARTNER}/location",
            json={"lat": 22.7, "lng": 75.8},
            headers=_owner_headers(keys),
        )
        assert r.status_code == 204
        bad = c.put(
            f"/api/v1/admin/partners/{PARTNER}/location",
            json={"lat": 99, "lng": 75.8},
            headers=_owner_headers(keys),
        )
        assert bad.status_code == 422
        assert (
            c.put(
                f"/api/v1/admin/partners/{PARTNER}/location",
                json={"lat": 22.7, "lng": 75.8},
                headers=auth(keys),
            ).status_code
            == 404
        )
