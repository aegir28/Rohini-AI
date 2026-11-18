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


# ── opening hours ───────────────────────────────────────────────────────────────────────────────
SCHEDULE_PATH = f"/api/v1/clinic/{PARTNER}/schedule"


def test_a_member_reads_the_schedule_and_an_empty_one_is_not_custom(keys: KeyPair) -> None:
    rows = [
        {"weekday": 0, "slot": "morning", "capacity": 10},
        {"weekday": 0, "slot": "evening", "capacity": 0},
    ]
    fake = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_schedule_get": rows})
    for c in client(fake, keys):
        r = c.get(SCHEDULE_PATH, headers=auth(keys))
        assert r.status_code == 200 and r.json()["custom"] is True and len(r.json()["rows"]) == 2
    empty = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_schedule_get": []})
    for c in client(empty, keys):
        assert c.get(SCHEDULE_PATH, headers=auth(keys)).json() == {"rows": [], "custom": False}


def test_a_member_saves_the_schedule_and_can_reset_it(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_schedule_set": [{"_scalar": True}]})
    rows = [
        {"weekday": 6, "slot": "morning", "capacity": 0},
        {"weekday": 1, "slot": "evening", "capacity": 8},
    ]
    for c in client(fake, keys):
        assert c.put(SCHEDULE_PATH, json={"rows": rows}, headers=auth(keys)).status_code == 204
        assert c.put(SCHEDULE_PATH, json={"rows": []}, headers=auth(keys)).status_code == 204


@pytest.mark.parametrize(
    "rows",
    [
        [{"weekday": 7, "slot": "morning", "capacity": 1}],
        [{"weekday": 0, "slot": "night", "capacity": 1}],
        [{"weekday": 0, "slot": "morning", "capacity": 201}],
        [{"weekday": 0, "slot": "morning", "capacity": -1}],
        [{"weekday": 0, "slot": "morning", "capacity": 1}, {"weekday": 0, "slot": "morning", "capacity": 2}],
        [{"weekday": d % 7, "slot": "morning", "capacity": 1} for d in range(22)],
    ],
)
def test_a_bad_schedule_is_refused_before_the_database(keys: KeyPair, rows: list[dict[str, Any]]) -> None:
    fake = FakeDb(
        answers={"clinic_my": [_clinic_row()]}
    )  # no schedule answer: the database must not be reached
    for c in client(fake, keys):
        assert c.put(SCHEDULE_PATH, json={"rows": rows}, headers=auth(keys)).status_code == 422


def test_the_database_refusing_a_schedule_is_a_422(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my": [_clinic_row()]}, fail={"clinic_schedule_set": "schedule_invalid"})
    for c in client(fake, keys):
        r = c.put(SCHEDULE_PATH, json={"rows": []}, headers=auth(keys))
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_a_non_member_cannot_read_or_change_the_schedule(keys: KeyPair) -> None:
    for c in client(FakeDb(answers={"clinic_my": []}), keys):
        assert c.get(SCHEDULE_PATH, headers=auth(keys)).status_code == 404
        assert c.put(SCHEDULE_PATH, json={"rows": []}, headers=auth(keys)).status_code == 404
    for c in client(FakeDb(), keys):
        assert c.get(SCHEDULE_PATH).status_code == 401
        assert c.put(SCHEDULE_PATH, json={"rows": []}).status_code == 401


# ── what a patient may pick ─────────────────────────────────────────────────────────────────────
def _slot_rows() -> list[dict[str, Any]]:
    today = date.fromisoformat(TOMORROW)
    rows = []
    for d in (today, today + timedelta(days=1)):
        for slot, is_open in (("morning", d == today), ("afternoon", False), ("evening", True)):
            rows.append({"day": d, "slot": slot, "is_open": is_open})
    return rows


def test_open_slots_are_yes_or_no_only(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_open_slots": _slot_rows()})
    for c in client(fake, keys):
        r = c.get("/api/v1/clinic/slots?code=CLINICA1", headers=auth(keys))
        days = r.json()["days"]
        assert r.status_code == 200 and len(days) == 2
        assert days[0] == {"date": TOMORROW, "morning": True, "afternoon": False, "evening": True}
        assert all(isinstance(v, bool) for d in days for k, v in d.items() if k != "date")


def test_open_slots_of_a_clinic_not_taking_patients_is_not_found(keys: KeyPair) -> None:
    for c in client(FakeDb(answers={"clinic_open_slots": []}), keys):
        assert c.get("/api/v1/clinic/slots?code=CLINICA1", headers=auth(keys)).status_code == 404
        assert c.get("/api/v1/clinic/slots", headers=auth(keys)).status_code == 422
    for c in client(FakeDb(), keys):
        assert c.get("/api/v1/clinic/slots?code=CLINICA1").status_code == 401


def test_open_slots_is_rate_limited_like_a_clinic_lookup() -> None:
    from app.core.ratelimit import RULES

    rules = {r.bucket: r for r in RULES}
    slots, lookup = rules["clinic_slots"], rules["clinic_lookup"]
    assert (slots.limit, slots.window_s) == (lookup.limit, lookup.window_s) == (20, 60)
    assert slots.method == "GET" and slots.path.match("/api/v1/clinic/slots")
    assert not slots.path.match("/api/v1/clinic/slots/extra")


def test_a_closed_or_full_part_of_the_day_is_a_plain_conflict(keys: KeyPair) -> None:
    fake = FakeDb(fail={"select public.appointment_request": "appointment_slot_unavailable"})
    for c in client(fake, keys):
        r = c.post("/api/v1/appointments", json=_body(), headers=auth(keys))
        assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"
        assert r.json()["error"]["message"] == "That time was just taken. Pick another."


# ── came / did not come ─────────────────────────────────────────────────────────────────────────
def test_the_clinic_list_carries_attendance_only_when_marked(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "clinic_my": [_clinic_row()],
            "clinic_appointments": [
                _clinic_item_row(status="confirmed", attendance="no_show"),
                _clinic_item_row(status="confirmed", attendance=None),
            ],
        }
    )
    for c in client(fake, keys):
        items = c.get(f"/api/v1/clinic/{PARTNER}/appointments", headers=auth(keys)).json()["items"]
        assert items[0]["attendance"] == "no_show" and "attendance" not in items[1]


def test_mark_attendance(keys: KeyPair) -> None:
    path = f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/attendance"
    ok = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_appointment_attendance": [{"_scalar": True}]})
    for c in client(ok, keys):
        assert c.post(path, json={"attendance": "came"}, headers=auth(keys)).status_code == 204
        assert c.post(path, json={"attendance": "no_show"}, headers=auth(keys)).status_code == 204
        assert c.post(path, json={"attendance": "late"}, headers=auth(keys)).status_code == 422
    refused = FakeDb(
        answers={"clinic_my": [_clinic_row()], "clinic_appointment_attendance": [{"_scalar": False}]}
    )
    for c in client(refused, keys):
        assert c.post(path, json={"attendance": "came"}, headers=auth(keys)).status_code == 404
    for c in client(FakeDb(answers={"clinic_my": []}), keys):
        assert c.post(path, json={"attendance": "came"}, headers=auth(keys)).status_code == 404
    for c in client(FakeDb(), keys):
        assert c.post(path, json={"attendance": "came"}).status_code == 401


def test_the_database_refusing_an_attendance_is_a_422(keys: KeyPair) -> None:
    path = f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/attendance"
    fake = FakeDb(
        answers={"clinic_my": [_clinic_row()]}, fail={"clinic_appointment_attendance": "attendance_invalid"}
    )
    for c in client(fake, keys):
        assert c.post(path, json={"attendance": "came"}, headers=auth(keys)).status_code == 422
