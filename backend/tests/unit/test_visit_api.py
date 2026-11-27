"""Visit Flow v2 routes: full request/response round trips against a fake database. The database's own rules (capacity, locks,
status machine) are tested in supabase/tests/database/37 to 39; here the wire contract, the flag, the roles, the error reasons
and the "no health detail anywhere" rules are checked."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.visit import CONSENT_VERSION
from tests.support import ISSUER, KeyPair, StaticKeyProvider, make_keypair
from tests.unit.test_clinic_api import ADMIN, CASE, PARTNER, RUN, USER, FakeDb, auth

BOOKING = uuid.UUID("77777777-7777-4777-8777-777777777777")
LINK = uuid.UUID("44444444-4444-4444-8444-444444444444")
MEMBER = uuid.UUID("88888888-8888-4888-8888-888888888888")
NOTICE = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
SLOT = (datetime.now(UTC) + timedelta(days=1)).replace(hour=5, minute=0, second=0, microsecond=0)
SLOT_TEXT = SLOT.astimezone(UTC).isoformat()
NOW = datetime.now(UTC)
V = "/api/v1"


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def client(fake: FakeDb, keys: KeyPair, *, enabled: bool = True) -> Iterator[TestClient]:
    settings = Settings(
        environment="test",
        supabase_jwt_issuer=ISSUER,
        admin_user_ids=[ADMIN],
        visit_flow_enabled=enabled,
        _env_file=None,
    )
    app = create_app(settings, database=fake, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c


def _role(role: str) -> dict[str, list[dict[str, Any]]]:
    return {"clinic_my_roles": [{"partner_id": PARTNER, "role": role}]}


def _create_body(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "code": "CLINICA1",
        "slot_start": SLOT_TEXT,
        "consent": True,
        "consent_version": CONSENT_VERSION,
        "share": {"brief": False, "contact": False},
        "patient": {"name": "Asha K", "age": 41, "sex": "female"},
    }
    body.update(over)
    return body


def _booking_row(**over: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": BOOKING,
        "clinic_label": "City Clinic",
        "clinic_phone": None,
        "slot_start": SLOT,
        "slot_end": SLOT + timedelta(minutes=15),
        "requested_start": None,
        "status": "requested",
        "reply_note": None,
        "expires_at": SLOT - timedelta(hours=1),
        "share_brief": False,
        "share_contact": False,
        "share_expires_at": None,
        "share_active": False,
        "link_id": None,
        "created_at": NOW,
    }
    row.update(over)
    return row


def _clinic_row(**over: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": BOOKING,
        "status": "requested",
        "slot_start": SLOT,
        "slot_end": SLOT + timedelta(minutes=15),
        "requested_start": None,
        "is_new_patient": True,
        "reply_note": None,
        "expires_at": SLOT - timedelta(hours=1),
        "answered_at": None,
        "created_at": NOW,
        "link_id": None,
        "patient_name": "Asha K",
        "patient_age": 41,
        "patient_sex": "female",
        "booked_for": "self",
        "patient_contact": None,
        "consent_version": CONSENT_VERSION,
        "share_brief": False,
        "share_contact": False,
        "share_expires_at": None,
        "patient_blocked": False,
    }
    row.update(over)
    return row


# ── the flag ────────────────────────────────────────────────────────────────────────────────────
def test_everything_is_404_while_the_flag_is_off(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys, enabled=False):
        h = auth(keys)
        assert c.get(f"{V}/visit/slots?code=CLINICA1", headers=h).status_code == 404
        assert c.get(f"{V}/visit/bookings", headers=h).status_code == 404
        assert c.get(f"{V}/notices", headers=h).status_code == 404
        assert c.get(f"{V}/clinic-roles", headers=h).status_code == 404
        assert c.get(f"{V}/clinic/{PARTNER}/visit/bookings", headers=h).status_code == 404
        assert c.get(f"{V}/admin/visit/booking-health", headers=h).status_code == 404


def test_the_flag_is_off_by_default() -> None:
    assert Settings(environment="test", _env_file=None).visit_flow_enabled is False


def test_every_route_needs_sign_in(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert c.get(f"{V}/visit/bookings").status_code == 401
        assert c.get(f"{V}/notices/unread-count").status_code == 401
        assert c.post(f"{V}/visit/bookings", json=_create_body()).status_code == 401


# ── slots ───────────────────────────────────────────────────────────────────────────────────────
def test_slots(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={"clinic_slots_list": [{"slot_start": SLOT, "slot_end": SLOT + timedelta(minutes=15)}]}
    )
    for c in client(fake, keys):
        r = c.get(f"{V}/visit/slots?code=CLINICA1&days=7", headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["timezone"] == "Asia/Kolkata" and len(body["slots"]) == 1
        assert set(body["slots"][0]) == {"start", "end"}, "a patient never sees how many are taken"


def test_slots_reject_a_bad_range(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert c.get(f"{V}/visit/slots?code=CLINICA1&days=0", headers=auth(keys)).status_code == 422
        assert c.get(f"{V}/visit/slots?code=CLINICA1&days=61", headers=auth(keys)).status_code == 422


# ── the patient asks ────────────────────────────────────────────────────────────────────────────
def test_create_a_booking(keys: KeyPair) -> None:
    fake = FakeDb(answers={"select public.visit_request": [{"_scalar": BOOKING}]})
    for c in client(fake, keys):
        r = c.post(f"{V}/visit/bookings", json=_create_body(), headers=auth(keys))
        assert r.status_code == 201 and r.json() == {"id": str(BOOKING)}


def test_create_with_a_brief_and_contact_shared(keys: KeyPair, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from app.services import visit as visit_service
    from tests.unit.test_doctor_brief import REPORT

    class Reader:
        def __init__(self, database: Any) -> None:
            del database

        async def load(self, *args: Any, **kwargs: Any) -> Any:
            return SimpleNamespace(case_report=REPORT)

    monkeypatch.setattr(visit_service, "ResultReader", Reader)
    fake = FakeDb(
        answers={
            "select public.visit_request": [{"_scalar": BOOKING}],
            "visit_brief_snapshot_set": [{"_scalar": True}],
        }
    )
    body = _create_body(
        share={"brief": True, "contact": True, "days": 14},
        patient={
            "name": "Asha K",
            "age": 41,
            "sex": "female",
            "contact": "+91 98000 11166",
            "booked_for": "self",
        },
        case_id=str(CASE),
        run_id=str(RUN),
    )
    for c in client(fake, keys):
        assert c.post(f"{V}/visit/bookings", json=body, headers=auth(keys)).status_code == 201


def test_a_stale_consent_version_is_refused_with_a_reason(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        r = c.post(f"{V}/visit/bookings", json=_create_body(consent_version="old.1"), headers=auth(keys))
        assert r.status_code == 422
        assert r.json()["error"]["details"]["reason"] == "consent_version_outdated"
        assert r.json()["error"]["details"]["current"] == CONSENT_VERSION


def test_consent_must_be_true_and_present(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert (
            c.post(f"{V}/visit/bookings", json=_create_body(consent=False), headers=auth(keys)).status_code
            == 422
        )
        missing = {k: v for k, v in _create_body().items() if k != "consent"}
        assert c.post(f"{V}/visit/bookings", json=missing, headers=auth(keys)).status_code == 422


@pytest.mark.parametrize(
    ("over", "reason"),
    [
        ({"share": {"brief": True, "contact": False}}, "share_invalid"),  # brief with no case
        ({"case_id": str(CASE)}, "share_invalid"),  # half a case
        (
            {"share": {"brief": False, "contact": True}, "patient": {"name": "A", "age": 3, "sex": "male"}},
            "details_invalid",
        ),  # contact shared but none given
    ],
)
def test_incoherent_choices_are_refused_with_a_reason(
    keys: KeyPair, over: dict[str, Any], reason: str
) -> None:
    for c in client(FakeDb(), keys):
        r = c.post(f"{V}/visit/bookings", json=_create_body(**over), headers=auth(keys))
        assert r.status_code == 422, r.text
        assert r.json()["error"]["details"]["reason"] == reason


@pytest.mark.parametrize(
    "bad",
    [
        {"slot_start": "2026-12-01T10:30:00"},  # no offset
        {"slot_start": "tomorrow"},
        {"patient": {"name": "", "age": 41, "sex": "female"}},
        {"patient": {"name": "A", "age": 200, "sex": "female"}},
        {"patient": {"name": "A", "age": 41, "sex": "F"}},
        {"patient": {"name": "A", "age": 41, "sex": "female", "contact": "call me"}},
        {"share": {"brief": False, "contact": False, "days": 90}},
        {"share": {"brief": False, "contact": False, "days": 0}},
        {"unknown_field": 1},
    ],
)
def test_bad_input_is_422(keys: KeyPair, bad: dict[str, Any]) -> None:
    for c in client(FakeDb(), keys):
        assert c.post(f"{V}/visit/bookings", json=_create_body(**bad), headers=auth(keys)).status_code == 422


def test_an_unknown_clinic_is_a_plain_404(keys: KeyPair) -> None:
    fake = FakeDb(answers={"select public.visit_request": [{"_scalar": None}]})
    for c in client(fake, keys):
        assert c.post(f"{V}/visit/bookings", json=_create_body(), headers=auth(keys)).status_code == 404


@pytest.mark.parametrize(
    ("db_word", "reason"),
    [
        ("slot_unavailable", "slot_unavailable"),
        ("too_many_pending", "too_many_pending"),
        ("too_many_requests", "too_many_requests"),
        ("already_requested_here", "already_requested_here"),
    ],
)
def test_the_databases_refusals_come_back_as_409_with_a_reason(
    keys: KeyPair, db_word: str, reason: str
) -> None:
    fake = FakeDb(fail={"select public.visit_request": db_word})
    for c in client(fake, keys):
        r = c.post(f"{V}/visit/bookings", json=_create_body(), headers=auth(keys))
        assert r.status_code == 409, r.text
        assert r.json()["error"]["details"]["reason"] == reason


def test_a_database_error_nobody_expected_is_not_leaked(keys: KeyPair) -> None:
    fake = FakeDb(fail={"select public.visit_request": "connection reset: secret detail Asha"})
    for c in client(fake, keys):
        r = c.post(f"{V}/visit/bookings", json=_create_body(), headers=auth(keys))
        assert r.status_code >= 500
        assert "Asha" not in r.text and "secret" not in r.text


def test_my_bookings_hold_no_null_and_hide_the_phone_until_confirmed(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "visit_my_list": [
                _booking_row(),
                _booking_row(
                    id=uuid.uuid4(),
                    status="confirmed",
                    clinic_phone="+919800011122",
                    reply_note="Come at 10:30",
                    share_brief=True,
                    share_active=True,
                    share_expires_at=SLOT + timedelta(days=30),
                    link_id=LINK,
                ),
            ]
        }
    )
    for c in client(fake, keys):
        r = c.get(f"{V}/visit/bookings", headers=auth(keys))
        assert r.status_code == 200, r.text
        waiting, confirmed = r.json()["items"]
        assert "clinic_phone" not in waiting and "reply" not in waiting and "link_id" not in waiting
        assert confirmed["clinic_phone"] == "+919800011122" and confirmed["reply"] == "Come at 10:30"
        assert "null" not in r.text


def test_cancel_and_respond(keys: KeyPair) -> None:
    ok = FakeDb(
        answers={"visit_patient_cancel": [{"_scalar": True}], "visit_patient_respond": [{"_scalar": True}]}
    )
    no = FakeDb(
        answers={"visit_patient_cancel": [{"_scalar": False}], "visit_patient_respond": [{"_scalar": False}]}
    )
    for c in client(ok, keys):
        assert c.post(f"{V}/visit/bookings/{BOOKING}/cancel", headers=auth(keys)).status_code == 204
        assert (
            c.post(
                f"{V}/visit/bookings/{BOOKING}/respond", json={"accept": True}, headers=auth(keys)
            ).status_code
            == 204
        )
    for c in client(no, keys):
        assert c.post(f"{V}/visit/bookings/{BOOKING}/cancel", headers=auth(keys)).status_code == 404
        assert (
            c.post(
                f"{V}/visit/bookings/{BOOKING}/respond", json={"accept": False}, headers=auth(keys)
            ).status_code
            == 404
        )


# ── the patient's shares ────────────────────────────────────────────────────────────────────────
def test_the_patient_sees_and_revokes_clinic_shares(keys: KeyPair) -> None:
    share = {
        "link_id": LINK,
        "clinic_label": "City Clinic",
        "booking_id": BOOKING,
        "booking_status": "confirmed",
        "created_at": NOW,
        "expires_at": NOW + timedelta(days=30),
        "revoked_at": None,
        "active": True,
        "view_count": 2,
        "last_viewed_at": NOW,
    }
    fake = FakeDb(
        answers={
            "visit_shares_list": [share],
            "visit_share_revoke": [{"revoked": True, "booking_id": BOOKING, "partner_id": PARTNER}],
        }
    )
    for c in client(fake, keys):
        listed = c.get(f"{V}/visit/shares", headers=auth(keys))
        assert listed.status_code == 200, listed.text
        item = listed.json()["items"][0]
        assert item["active"] is True and item["booking_status"] == "confirmed" and "revoked_at" not in item
        done = c.post(f"{V}/visit/shares/{LINK}/revoke", headers=auth(keys))
        assert done.status_code == 200, done.text
        assert done.json() == {"revoked": True, "booking_cancelled": True, "booking_id": str(BOOKING)}


def test_revoking_a_share_that_is_not_yours_or_already_revoked_is_404(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={"visit_share_revoke": [{"revoked": False, "booking_id": None, "partner_id": None}]}
    )
    for c in client(fake, keys):
        assert c.post(f"{V}/visit/shares/{LINK}/revoke", headers=auth(keys)).status_code == 404


def test_revoking_a_share_without_a_booking_cancels_nothing(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={"visit_share_revoke": [{"revoked": True, "booking_id": None, "partner_id": PARTNER}]}
    )
    for c in client(fake, keys):
        r = c.post(f"{V}/visit/shares/{LINK}/revoke", headers=auth(keys))
        assert r.json() == {"revoked": True, "booking_cancelled": False}


# ── notices ─────────────────────────────────────────────────────────────────────────────────────
def _notice(**over: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": NOTICE,
        "audience": "patient",
        "partner_id": None,
        "type": "confirmed",
        "title": "Appointment confirmed",
        "body": "City Clinic confirmed your request for 01 Dec, 10:30.",
        "target_kind": "booking",
        "target_id": BOOKING,
        "created_at": NOW,
        "read_at": None,
    }
    row.update(over)
    return row


def test_notices_list_with_deep_links_and_unread(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "notices_list": [
                _notice(),
                _notice(
                    id=uuid.uuid4(),
                    audience="clinic",
                    partner_id=PARTNER,
                    type="new_request",
                    title="New appointment request",
                    target_kind="clinic_request",
                    read_at=NOW,
                ),
            ],
            "notices_unread_count": [{"_scalar": 1}],
        }
    )
    for c in client(fake, keys):
        r = c.get(f"{V}/notices?audience=patient&limit=10", headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["unread"] == 1
        first, second = body["items"]
        assert first["deep_link"] == f"/appointments?booking={BOOKING}" and first["read"] is False
        assert (
            second["deep_link"] == f"/clinic?partner={PARTNER}&request={BOOKING}" and second["read"] is True
        )
        assert second["partner_id"] == str(PARTNER) and "partner_id" not in first


def test_notice_audience_is_checked(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        assert c.get(f"{V}/notices?audience=everyone", headers=auth(keys)).status_code == 422


def test_unread_count_and_mark_read(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "notices_unread_count": [{"_scalar": 3}],
            "notices_mark_read": [{"_scalar": 2}],
            "notices_mark_all_read": [{"_scalar": 3}],
        }
    )
    for c in client(fake, keys):
        h = auth(keys)
        assert c.get(f"{V}/notices/unread-count", headers=h).json() == {"count": 3}
        assert c.post(f"{V}/notices/read", json={"ids": [str(NOTICE)]}, headers=h).json() == {"count": 2}
        assert c.post(f"{V}/notices/read-all", headers=h).json() == {"count": 3}
        assert c.post(f"{V}/notices/read", json={"ids": []}, headers=h).status_code == 422
        assert c.post(f"{V}/notices/read", json={"ids": ["nope"]}, headers=h).status_code == 422


# ── the clinic: bookings and roles ──────────────────────────────────────────────────────────────
def test_a_non_member_is_answered_like_an_unknown_clinic(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my_roles": []})
    for c in client(fake, keys):
        h = auth(keys)
        assert c.get(f"{V}/clinic/{PARTNER}/visit/bookings", headers=h).status_code == 404
        assert c.post(f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/confirm", headers=h).status_code == 404
        assert c.get(f"{V}/clinic/{PARTNER}/members", headers=h).status_code == 404
        assert c.put(f"{V}/clinic/{PARTNER}/visit/settings", json=_settings(), headers=h).status_code == 404


def test_a_clinic_lists_its_bookings_with_the_details_block(keys: KeyPair) -> None:
    fake = FakeDb(
        answers=_role("staff")
        | {
            "visit_clinic_list": [
                _clinic_row(),
                _clinic_row(
                    id=uuid.uuid4(),
                    status="declined",
                    patient_name=None,
                    patient_age=None,
                    patient_sex=None,
                    booked_for=None,
                ),
                _clinic_row(
                    id=uuid.uuid4(),
                    status="confirmed",
                    patient_contact="+91 98000 11166",
                    share_contact=True,
                    share_brief=True,
                    link_id=LINK,
                    share_expires_at=SLOT + timedelta(days=30),
                ),
            ]
        }
    )
    for c in client(fake, keys):
        r = c.get(f"{V}/clinic/{PARTNER}/visit/bookings?status=requested&limit=50", headers=auth(keys))
        assert r.status_code == 200, r.text
        waiting, declined, confirmed = r.json()["items"]
        assert (
            waiting["patient_name"] == "Asha K"
            and waiting["patient_age"] == 41
            and "patient_contact" not in waiting
        )
        assert "patient_name" not in declined, "no details after a decline"
        assert confirmed["patient_contact"] == "+91 98000 11166" and confirmed["link_id"] == str(LINK)
        assert "null" not in r.text


def test_staff_can_confirm_decline_propose_cancel_and_mark_attendance(keys: KeyPair) -> None:
    fake = FakeDb(
        answers=_role("staff")
        | {
            "visit_clinic_decide": [{"_scalar": True}],
            "visit_clinic_propose": [{"_scalar": True}],
            "visit_clinic_cancel": [{"_scalar": True}],
            "visit_clinic_attendance": [{"_scalar": True}],
        }
    )
    base = f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}"
    for c in client(fake, keys):
        h = auth(keys)
        assert c.post(f"{base}/confirm", headers=h).status_code == 204
        assert c.post(f"{base}/decline", headers=h).status_code == 204, "no reason is required"
        assert c.post(f"{base}/decline", json={"note": "Fully booked"}, headers=h).status_code == 204
        assert c.post(f"{base}/propose", json={"slot_start": SLOT_TEXT}, headers=h).status_code == 204
        assert c.post(f"{base}/cancel", json={"note": "Doctor on leave"}, headers=h).status_code == 204
        assert c.post(f"{base}/attendance", json={"attendance": "came"}, headers=h).status_code == 204
        assert c.post(f"{base}/attendance", json={"attendance": "late"}, headers=h).status_code == 422
        assert c.post(f"{base}/propose", json={"slot_start": "10:30"}, headers=h).status_code == 422


def test_an_action_on_a_booking_that_is_not_waiting_is_404(keys: KeyPair) -> None:
    fake = FakeDb(answers=_role("doctor") | {"visit_clinic_decide": [{"_scalar": False}]})
    for c in client(fake, keys):
        r = c.post(f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/confirm", headers=auth(keys))
        assert r.status_code == 404


def test_proposing_a_slot_that_is_not_free_is_409_with_a_reason(keys: KeyPair) -> None:
    fake = FakeDb(answers=_role("owner"), fail={"select public.visit_clinic_propose": "slot_unavailable"})
    for c in client(fake, keys):
        r = c.post(
            f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/propose",
            json={"slot_start": SLOT_TEXT},
            headers=auth(keys),
        )
        assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "slot_unavailable"


def _settings(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "slot_minutes": 20,
        "capacity": 1,
        "horizon_days": 14,
        "min_notice_minutes": 60,
        "expiry_hours": 24,
    }
    body.update(over)
    return body


def test_roles_decide_who_may_set_up_bookings_and_block(keys: KeyPair) -> None:
    for role, allowed_ in (("owner", True), ("doctor", True), ("staff", False)):
        fake = FakeDb(
            answers=_role(role)
            | {
                "clinic_booking_settings_set": [{"_scalar": True}],
                "clinic_availability_set": [{"_scalar": True}],
                "clinic_patient_block": [{"_scalar": True}],
                "clinic_blocks_list": [],
            }
        )
        for c in client(fake, keys):
            h = auth(keys)
            want = 204 if allowed_ else 403
            assert (
                c.put(f"{V}/clinic/{PARTNER}/visit/settings", json=_settings(), headers=h).status_code == want
            )
            assert (
                c.put(
                    f"{V}/clinic/{PARTNER}/visit/availability",
                    json={"windows": [{"weekday": 0, "start": "10:00", "end": "13:00"}]},
                    headers=h,
                ).status_code
                == want
            )
            assert (
                c.post(
                    f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/block", json={"blocked": True}, headers=h
                ).status_code
                == want
            )
            assert c.get(f"{V}/clinic/{PARTNER}/visit/blocks", headers=h).status_code == (
                200 if allowed_ else 403
            )


def test_a_forbidden_answer_carries_a_reason(keys: KeyPair) -> None:
    fake = FakeDb(answers=_role("staff"))
    for c in client(fake, keys):
        r = c.put(f"{V}/clinic/{PARTNER}/visit/settings", json=_settings(), headers=auth(keys))
        assert r.status_code == 403 and r.json()["error"]["details"]["reason"] == "role_required"
        r = c.get(f"{V}/clinic/{PARTNER}/members", headers=auth(keys))
        assert r.status_code == 403 and r.json()["error"]["details"]["reason"] == "owner_required"


@pytest.mark.parametrize(
    "bad",
    [
        {"slot_minutes": 25},
        {"capacity": 0},
        {"capacity": 21},
        {"horizon_days": 61},
        {"expiry_hours": 0},
        {"expiry_hours": 169},
        {"min_notice_minutes": -1},
        {"timezone": "UTC"},
    ],
)
def test_booking_settings_are_checked(keys: KeyPair, bad: dict[str, Any]) -> None:
    for c in client(FakeDb(answers=_role("owner")), keys):
        r = c.put(f"{V}/clinic/{PARTNER}/visit/settings", json=_settings(**bad), headers=auth(keys))
        assert r.status_code == 422


@pytest.mark.parametrize("minutes", [10, 15, 20, 30, 45, 60])
def test_every_allowed_slot_length_is_accepted(keys: KeyPair, minutes: int) -> None:
    fake = FakeDb(answers=_role("owner") | {"clinic_booking_settings_set": [{"_scalar": True}]})
    for c in client(fake, keys):
        r = c.put(
            f"{V}/clinic/{PARTNER}/visit/settings", json=_settings(slot_minutes=minutes), headers=auth(keys)
        )
        assert r.status_code == 204


def test_availability_and_settings_and_closures_round_trip(keys: KeyPair) -> None:
    fake = FakeDb(
        answers=_role("staff")
        | {
            "clinic_booking_settings_get": [
                {
                    "slot_minutes": 20,
                    "capacity": 2,
                    "horizon_days": 14,
                    "min_notice_minutes": 60,
                    "expiry_hours": 24,
                    "timezone": "Asia/Kolkata",
                }
            ],
            "clinic_availability_get": [{"weekday": 0, "start_time": "10:00", "end_time": "13:00"}],
            "clinic_closures_get": [{"day": (NOW + timedelta(days=3)).date()}],
            "clinic_closure_set": [{"_scalar": 2}],
            "clinic_slots_for_clinic": [
                {"slot_start": SLOT, "slot_end": SLOT + timedelta(minutes=20), "held": 1, "capacity": 2}
            ],
        }
    )
    for c in client(fake, keys):
        h = auth(keys)
        s = c.get(f"{V}/clinic/{PARTNER}/visit/settings", headers=h)
        assert (
            s.status_code == 200 and s.json()["slot_minutes"] == 20 and s.json()["timezone"] == "Asia/Kolkata"
        )
        a = c.get(f"{V}/clinic/{PARTNER}/visit/availability", headers=h).json()
        assert a == {"windows": [{"weekday": 0, "start": "10:00", "end": "13:00"}]}
        assert len(c.get(f"{V}/clinic/{PARTNER}/visit/closures", headers=h).json()["days"]) == 1
        day = (NOW + timedelta(days=3)).date().isoformat()
        closed = c.put(f"{V}/clinic/{PARTNER}/visit/closures/{day}", json={"closed": True}, headers=h)
        assert closed.status_code == 200 and closed.json() == {"affected_bookings": 2}
        slots = c.get(f"{V}/clinic/{PARTNER}/visit/slots?days=7", headers=h).json()["slots"][0]
        assert slots["held"] == 1 and slots["capacity"] == 2


@pytest.mark.parametrize(
    "bad",
    [
        {"weekday": 7, "start": "10:00", "end": "11:00"},
        {"weekday": 0, "start": "25:00", "end": "26:00"},
        {"weekday": 0, "start": "10:0", "end": "11:00"},
    ],
)
def test_availability_windows_are_checked(keys: KeyPair, bad: dict[str, Any]) -> None:
    for c in client(FakeDb(answers=_role("owner")), keys):
        r = c.put(f"{V}/clinic/{PARTNER}/visit/availability", json={"windows": [bad]}, headers=auth(keys))
        assert r.status_code == 422


# ── members, roles, invites ─────────────────────────────────────────────────────────────────────
def test_only_an_owner_manages_members(keys: KeyPair) -> None:
    for role in ("doctor", "staff"):
        fake = FakeDb(answers=_role(role))
        for c in client(fake, keys):
            h = auth(keys)
            assert c.get(f"{V}/clinic/{PARTNER}/members", headers=h).status_code == 403
            assert c.get(f"{V}/clinic/{PARTNER}/invites", headers=h).status_code == 403
            body = {"email": "new@example.com", "role": "staff"}
            assert c.post(f"{V}/clinic/{PARTNER}/invites", json=body, headers=h).status_code == 403
            assert (
                c.put(
                    f"{V}/clinic/{PARTNER}/members/{MEMBER}/role", json={"role": "owner"}, headers=h
                ).status_code
                == 403
            )
            assert c.delete(f"{V}/clinic/{PARTNER}/members/{MEMBER}", headers=h).status_code == 403
            assert c.delete(f"{V}/clinic/{PARTNER}/invites/{BOOKING}", headers=h).status_code == 403


def test_an_owner_invites_lists_and_manages_members(keys: KeyPair) -> None:
    fake = FakeDb(
        answers=_role("owner")
        | {
            "clinic_member_invite": [{"_scalar": BOOKING}],
            "clinic_invites_list": [
                {
                    "id": BOOKING,
                    "email": "new@example.com",
                    "role": "staff",
                    "status": "pending",
                    "created_at": NOW,
                    "expires_at": NOW + timedelta(days=14),
                }
            ],
            "clinic_members_list": [
                {
                    "user_id": USER,
                    "email": "me@example.com",
                    "role": "owner",
                    "created_at": NOW,
                    "is_me": True,
                }
            ],
            "clinic_member_set_role": [{"_scalar": True}],
            "clinic_member_remove": [{"_scalar": True}],
            "clinic_invite_revoke": [{"_scalar": True}],
        }
    )
    for c in client(fake, keys):
        h = auth(keys)
        made = c.post(
            f"{V}/clinic/{PARTNER}/invites", json={"email": " New@Example.com ", "role": "doctor"}, headers=h
        )
        assert made.status_code == 201 and made.json() == {"id": str(BOOKING)}
        assert (
            c.get(f"{V}/clinic/{PARTNER}/invites", headers=h).json()["invites"][0]["email"]
            == "new@example.com"
        )
        assert c.get(f"{V}/clinic/{PARTNER}/members", headers=h).json()["members"][0]["is_me"] is True
        assert (
            c.put(
                f"{V}/clinic/{PARTNER}/members/{MEMBER}/role", json={"role": "doctor"}, headers=h
            ).status_code
            == 204
        )
        assert c.delete(f"{V}/clinic/{PARTNER}/members/{MEMBER}", headers=h).status_code == 204
        assert c.delete(f"{V}/clinic/{PARTNER}/invites/{BOOKING}", headers=h).status_code == 204
        assert (
            c.post(
                f"{V}/clinic/{PARTNER}/invites", json={"email": "bad", "role": "staff"}, headers=h
            ).status_code
            == 422
        )
        assert (
            c.post(
                f"{V}/clinic/{PARTNER}/invites", json={"email": "a@b.co", "role": "admin"}, headers=h
            ).status_code
            == 422
        )


def test_the_last_owner_is_protected(keys: KeyPair) -> None:
    fake = FakeDb(answers=_role("owner"), fail={"select public.clinic_member_remove": "clinic_last_owner"})
    for c in client(fake, keys):
        r = c.delete(f"{V}/clinic/{PARTNER}/members/{MEMBER}", headers=auth(keys))
        assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "last_owner"


def test_an_invited_person_sees_and_answers_their_invite(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "clinic_my_invites": [
                {
                    "id": BOOKING,
                    "clinic_label": "City Clinic",
                    "role": "staff",
                    "expires_at": NOW + timedelta(days=14),
                }
            ],
            "clinic_invite_respond": [{"_scalar": True}],
            "clinic_my_roles": [
                {"partner_id": PARTNER, "role": "owner"},
                {"partner_id": uuid.uuid4(), "role": "staff"},
            ],
        }
    )
    for c in client(fake, keys):
        h = auth(keys)
        assert c.get(f"{V}/clinic-invites", headers=h).json()["invites"][0]["clinic_label"] == "City Clinic"
        assert (
            c.post(f"{V}/clinic-invites/{BOOKING}/respond", json={"accept": True}, headers=h).status_code
            == 204
        )
        assert len(c.get(f"{V}/clinic-roles", headers=h).json()["roles"]) == 2


def test_responding_to_an_invite_that_is_not_yours_is_404(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_invite_respond": [{"_scalar": False}]})
    for c in client(fake, keys):
        r = c.post(f"{V}/clinic-invites/{BOOKING}/respond", json={"accept": True}, headers=auth(keys))
        assert r.status_code == 404


# ── blocks ──────────────────────────────────────────────────────────────────────────────────────
def test_a_doctor_lists_and_lifts_blocks(keys: KeyPair) -> None:
    fake = FakeDb(
        answers=_role("doctor")
        | {
            "clinic_blocks_list": [
                {"id": BOOKING, "booking_id": BOOKING, "patient_name": "Asha K", "blocked_at": NOW}
            ],
            "clinic_patient_block": [{"_scalar": True}],
        }
    )
    for c in client(fake, keys):
        h = auth(keys)
        listed = c.get(f"{V}/clinic/{PARTNER}/visit/blocks", headers=h)
        assert listed.status_code == 200 and listed.json()["items"][0]["patient_name"] == "Asha K"
        lift = c.post(
            f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/block", json={"blocked": False}, headers=h
        )
        assert lift.status_code == 204


# ── the owner ───────────────────────────────────────────────────────────────────────────────────
def test_booking_health_is_for_the_administrator_only(keys: KeyPair) -> None:
    row = {
        "partner_id": PARTNER,
        "clinic_label": "City Clinic",
        "requests": 10,
        "answered_within_24h": 7,
        "unanswered": 2,
        "confirmed": 5,
        "declined": 1,
        "cancelled": 1,
        "expired": 2,
        "completed": 3,
        "no_show": 1,
    }
    fake = FakeDb(answers={"admin_booking_health": [row]})
    for c in client(fake, keys):
        assert c.get(f"{V}/admin/visit/booking-health", headers=auth(keys)).status_code == 404
        r = c.get(f"{V}/admin/visit/booking-health?days=7", headers=auth(keys, ADMIN))
        assert r.status_code == 200, r.text
        body = r.json()
        assert (
            body["days"] == 7
            and body["clinics"][0]["answered_within_24h"] == 7
            and body["clinics"][0]["expired"] == 2
        )
        assert set(body["clinics"][0]) == {
            "partner_id",
            "clinic_label",
            "requests",
            "answered_within_24h",
            "unanswered",
            "confirmed",
            "declined",
            "cancelled",
            "expired",
            "completed",
            "no_show",
        }, "counts only: nothing about any patient"


def test_a_database_error_text_is_never_returned(keys: KeyPair) -> None:
    fake = FakeDb(answers=_role("owner"), fail={"select public.clinic_closure_set": "boom Asha K knee"})
    for c in client(fake, keys):
        day = (NOW + timedelta(days=2)).date().isoformat()
        r = c.put(f"{V}/clinic/{PARTNER}/visit/closures/{day}", json={"closed": True}, headers=auth(keys))
        assert r.status_code >= 500 and "Asha" not in r.text and "knee" not in r.text
