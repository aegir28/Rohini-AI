"""Visit Flow gaps: the stored brief snapshot, the clinic profile, notice params, reschedule, the address on the nearby
list and the confirmed booking. Wire contract and refusals against a fake database; the SQL itself is proven by
supabase/tests/database/40_visit_gaps.test.sql."""

import json
import uuid
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services import visit as visit_service
from app.services.doctor_brief import build_doctor_brief
from tests.support import ISSUER, KeyPair, StaticKeyProvider, make_keypair
from tests.unit.test_clinic_api import ADMIN, CASE, PARTNER, RUN, FakeDb, auth
from tests.unit.test_doctor_brief import REPORT
from tests.unit.test_visit_api import (
    BOOKING,
    SLOT,
    SLOT_TEXT,
    V,
    _booking_row,
    _create_body,
    _notice,
    _role,
)


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


class Recording(FakeDb):
    """A fake database that also remembers every statement and its parameters."""

    def __init__(self, **kw: Any) -> None:
        super().__init__(**kw)
        self.log: list[tuple[str, dict[str, Any]]] = []

    def _conn(self) -> Any:
        inner = super()._conn()
        log = self.log

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Any:
                if "workflow_runs" not in str(statement):  # the app's own background watchdog
                    log.append((str(statement), dict(params or {})))
                return await inner.execute(statement, params)

        return Conn()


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


class FakeReader:
    """Stands in for the owner-scoped result reader: the patient's finished run, or nothing."""

    report: dict[str, Any] | None = REPORT

    def __init__(self, database: Any) -> None:
        del database

    async def load(self, *args: Any, **kwargs: Any) -> Any:
        return SimpleNamespace(case_report=FakeReader.report)


@pytest.fixture(autouse=True)
def _reader(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeReader.report = REPORT
    monkeypatch.setattr(visit_service, "ResultReader", FakeReader)


def _brief_body() -> dict[str, Any]:
    return _create_body(
        share={"brief": True, "contact": False, "days": 14}, case_id=str(CASE), run_id=str(RUN)
    )


# ── 1. the brief snapshot ───────────────────────────────────────────────────────────────────────
def test_the_brief_is_built_once_at_request_time_and_stored_with_the_request(keys: KeyPair) -> None:
    fake = Recording(
        answers={
            "select public.visit_request": [{"_scalar": BOOKING}],
            "visit_brief_snapshot_set": [{"_scalar": True}],
        }
    )
    for c in client(fake, keys):
        r = c.post(f"{V}/visit/bookings", json=_brief_body(), headers=auth(keys))
        assert r.status_code == 201, r.text
    stored = [p for sql, p in fake.log if "visit_brief_snapshot_set" in sql]
    assert len(stored) == 1 and stored[0]["i"] == BOOKING
    assert json.loads(stored[0]["b"]) == build_doctor_brief(REPORT).model_dump(mode="json")
    order = [("request" if "visit_request" in sql else "store") for sql, _ in fake.log]
    assert order == ["request", "store"]


def test_no_brief_is_stored_when_the_patient_did_not_share_it(keys: KeyPair) -> None:
    fake = Recording(answers={"select public.visit_request": [{"_scalar": BOOKING}]})
    for c in client(fake, keys):
        assert c.post(f"{V}/visit/bookings", json=_create_body(), headers=auth(keys)).status_code == 201
    assert not any("visit_brief_snapshot_set" in sql for sql, _ in fake.log)


def test_an_unfinished_case_stops_before_any_booking_exists(keys: KeyPair) -> None:
    FakeReader.report = None
    fake = Recording(answers={"select public.visit_request": [{"_scalar": BOOKING}]})
    for c in client(fake, keys):
        r = c.post(f"{V}/visit/bookings", json=_brief_body(), headers=auth(keys))
        assert r.status_code == 409 and r.json()["error"]["code"] == "SHARE_LINK_NOT_READY"
    assert fake.log == [], "nothing was written"


def test_a_booking_whose_brief_cannot_be_stored_is_cancelled(keys: KeyPair) -> None:
    fake = Recording(
        answers={
            "select public.visit_request": [{"_scalar": BOOKING}],
            "visit_brief_snapshot_set": [{"_scalar": False}],
            "visit_patient_cancel": [{"_scalar": True}],
        }
    )
    for c in client(fake, keys):
        r = c.post(f"{V}/visit/bookings", json=_brief_body(), headers=auth(keys))
        assert r.status_code == 409
    assert any("visit_patient_cancel" in sql for sql, _ in fake.log)


def test_the_clinic_reads_the_stored_snapshot(keys: KeyPair) -> None:
    snapshot = build_doctor_brief(REPORT).model_dump(mode="json")
    fake = Recording(answers=_role("doctor") | {"visit_clinic_brief": [{"_scalar": snapshot}]})
    for c in client(fake, keys):
        r = c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/brief", headers=auth(keys))
        assert r.status_code == 200, r.text
        assert r.json()["reason"] == snapshot["reason"]
        assert r.json()["medicines"] == snapshot["medicines"]
        r2 = c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/brief?open=true", headers=auth(keys))
        assert r2.status_code == 200
    views = [p["v"] for sql, p in fake.log if "visit_clinic_brief" in sql]
    assert views == [False, True], "a list read does not count as opened; opening the request does"


def test_the_clinic_brief_never_carries_a_diagnosis_or_a_source_link(keys: KeyPair) -> None:
    snapshot = build_doctor_brief(REPORT).model_dump(mode="json")
    text = json.dumps(snapshot).lower()
    for banned in ("pneumonia", "lupus", "http", "under-treated", "chest pain"):
        assert banned not in text


def test_the_clinic_brief_is_404_when_revoked_ended_or_not_a_member(keys: KeyPair) -> None:
    gone = Recording(answers=_role("staff") | {"visit_clinic_brief": [{"_scalar": None}]})
    for c in client(gone, keys):
        assert (
            c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/brief", headers=auth(keys)).status_code
            == 404
        )
    stranger = Recording(answers={"clinic_my_roles": []})
    for c in client(stranger, keys):
        assert (
            c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/brief", headers=auth(keys)).status_code
            == 404
        )
    assert not any("visit_clinic_brief" in sql for sql, _ in stranger.log), "a stranger never reaches it"


def test_the_clinic_brief_route_is_404_while_the_flag_is_off(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys, enabled=False):
        r = c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{BOOKING}/brief", headers=auth(keys))
        assert r.status_code == 404


# ── 2. clinic profile and the address ───────────────────────────────────────────────────────────
PROFILE = {
    "speciality": "Orthopaedics",
    "address": "12 Example Road, Indore",
    "phone": "+91 98000 11188",
    "languages": ["Hindi", "English"],
    "description": "Small family clinic.",
}


def test_a_member_reads_the_profile_and_an_empty_one_has_no_nulls(keys: KeyPair) -> None:
    full = FakeDb(answers=_role("staff") | {"clinic_profile_get": [dict(PROFILE)]})
    for c in client(full, keys):
        r = c.get(f"{V}/clinic/{PARTNER}/visit/profile", headers=auth(keys))
        assert r.status_code == 200 and r.json() == PROFILE
    empty = FakeDb(
        answers=_role("staff")
        | {
            "clinic_profile_get": [
                {"speciality": None, "address": None, "phone": None, "languages": [], "description": None}
            ]
        }
    )
    for c in client(empty, keys):
        assert c.get(f"{V}/clinic/{PARTNER}/visit/profile", headers=auth(keys)).json() == {"languages": []}


def test_only_an_owner_saves_the_profile(keys: KeyPair) -> None:
    ok = Recording(answers=_role("owner") | {"clinic_profile_set": [{"_scalar": True}]})
    for c in client(ok, keys):
        r = c.put(f"{V}/clinic/{PARTNER}/visit/profile", json=PROFILE, headers=auth(keys))
        assert r.status_code == 204, r.text
    saved = next(p for sql, p in ok.log if "clinic_profile_set" in sql)
    assert saved["sp"] == "Orthopaedics" and saved["lg"] == ["Hindi", "English"]
    for role in ("doctor", "staff"):
        no = Recording(answers=_role(role))
        for c in client(no, keys):
            r = c.put(f"{V}/clinic/{PARTNER}/visit/profile", json=PROFILE, headers=auth(keys))
            assert r.status_code == 403 and r.json()["error"]["details"]["reason"] == "owner_required"
        assert not any("clinic_profile_set" in sql for sql, _ in no.log)
    stranger = FakeDb(answers={"clinic_my_roles": []})
    for c in client(stranger, keys):
        assert (
            c.put(f"{V}/clinic/{PARTNER}/visit/profile", json=PROFILE, headers=auth(keys)).status_code == 404
        )


def test_the_profile_is_validated(keys: KeyPair) -> None:
    for c in client(FakeDb(answers=_role("owner")), keys):
        h = auth(keys)
        assert (
            c.put(f"{V}/clinic/{PARTNER}/visit/profile", json={"phone": "abc"}, headers=h).status_code == 422
        )
        too_many = {"languages": [f"L{i}" for i in range(9)]}
        assert c.put(f"{V}/clinic/{PARTNER}/visit/profile", json=too_many, headers=h).status_code == 422
        assert (
            c.put(f"{V}/clinic/{PARTNER}/visit/profile", json={"address": None}, headers=h).status_code == 422
        )
        long = {"description": "x" * 301}
        assert c.put(f"{V}/clinic/{PARTNER}/visit/profile", json=long, headers=h).status_code == 422


def test_the_confirmed_booking_carries_the_address_and_the_clinic_code(keys: KeyPair) -> None:
    row = _booking_row(
        status="confirmed",
        clinic_phone="+91 98000 11188",
        clinic_code="CLINICA1",
        clinic_address="12 Example Road, Indore",
    )
    for c in client(FakeDb(answers={"visit_my_list": [row]}), keys):
        item = c.get(f"{V}/visit/bookings", headers=auth(keys)).json()["items"][0]
        assert item["clinic_address"] == "12 Example Road, Indore" and item["clinic_code"] == "CLINICA1"
    # an older database (before migration 5) has neither column: the keys are simply absent
    for c in client(FakeDb(answers={"visit_my_list": [_booking_row()]}), keys):
        item = c.get(f"{V}/visit/bookings", headers=auth(keys)).json()["items"][0]
        assert "clinic_address" not in item and "clinic_code" not in item


def _nearby_row() -> dict[str, Any]:
    return {
        "id": PARTNER,
        "code": "CLINICA1",
        "label": "City Clinic",
        "kind": "clinic",
        "city": "Indore",
        "specialty": "General",
        "phone": None,
        "booking_url": None,
        "featured": False,
        "distance_km": 2.0,
    }


def test_nearby_shows_the_profile_speciality_and_address_only_with_the_flag(keys: KeyPair) -> None:
    answers = {
        "partners_nearby": [_nearby_row()],
        "partner_profiles_public": [
            {
                "partner_id": PARTNER,
                "speciality": "Orthopaedics",
                "address": "12 Example Road, Indore",
                "languages": [],
                "description": None,
            }
        ],
    }
    for c in client(FakeDb(answers=dict(answers)), keys):
        p = c.get(f"{V}/partners/nearby?lat=22.7&lng=75.8", headers=auth(keys)).json()["partners"][0]
        assert p["specialty"] == "Orthopaedics" and p["address"] == "12 Example Road, Indore"
    off = Recording(answers=dict(answers))
    for c in client(off, keys, enabled=False):
        p = c.get(f"{V}/partners/nearby?lat=22.7&lng=75.8", headers=auth(keys)).json()["partners"][0]
        assert p["specialty"] == "General" and p.get("address") is None
    assert not any("partner_profiles_public" in sql for sql, _ in off.log), "flag off: migration 5 not needed"


# ── 3. notice params ────────────────────────────────────────────────────────────────────────────
def test_a_notice_carries_its_params_for_the_app_to_localise(keys: KeyPair) -> None:
    params = {"clinic": "City Clinic", "at": SLOT_TEXT}
    rows = [
        _notice(params=params),
        _notice(
            id=uuid.uuid4(),
            type="rescheduled",
            audience="clinic",
            partner_id=PARTNER,
            target_kind="clinic_request",
        ),
    ]
    fake = FakeDb(answers={"notices_list": rows, "notices_unread_count": [{"_scalar": 2}]})
    for c in client(fake, keys):
        first, second = c.get(f"{V}/notices", headers=auth(keys)).json()["items"]
        assert first["params"] == params and first["body"].startswith("City Clinic")
        assert "params" not in second, "an older notice has no params: the app shows the English body"
        assert second["type"] == "rescheduled"


def test_notice_params_never_carry_anything_but_the_clinic_and_the_time(keys: KeyPair) -> None:
    sneaky = {"clinic": "City Clinic", "at": SLOT_TEXT, "name": "Asha K", "note": "knee pain"}
    fake = FakeDb(
        answers={"notices_list": [_notice(params=sneaky)], "notices_unread_count": [{"_scalar": 0}]}
    )
    for c in client(fake, keys):
        item = c.get(f"{V}/notices", headers=auth(keys)).json()["items"][0]
        assert set(item["params"]) == {"clinic", "at"}
        assert "Asha" not in json.dumps(item) and "knee" not in json.dumps(item)


# ── 5. reschedule ───────────────────────────────────────────────────────────────────────────────
def test_reschedule_moves_the_booking_and_asks_the_database_once(keys: KeyPair) -> None:
    fake = Recording(answers={"visit_patient_reschedule": [{"_scalar": True}]})
    for c in client(fake, keys):
        r = c.post(
            f"{V}/visit/bookings/{BOOKING}/reschedule", json={"slot_start": SLOT_TEXT}, headers=auth(keys)
        )
        assert r.status_code == 204, r.text
    assert len(fake.log) == 1 and fake.log[0][1]["i"] == BOOKING
    assert fake.log[0][1]["s"] == SLOT


def test_reschedule_is_404_when_not_yours_or_not_movable(keys: KeyPair) -> None:
    fake = FakeDb(answers={"visit_patient_reschedule": [{"_scalar": False}]})
    for c in client(fake, keys):
        r = c.post(
            f"{V}/visit/bookings/{BOOKING}/reschedule", json={"slot_start": SLOT_TEXT}, headers=auth(keys)
        )
        assert r.status_code == 404


def test_reschedule_to_a_taken_time_says_slot_unavailable(keys: KeyPair) -> None:
    fake = FakeDb(fail={"visit_patient_reschedule": "slot_unavailable"})
    for c in client(fake, keys):
        r = c.post(
            f"{V}/visit/bookings/{BOOKING}/reschedule", json={"slot_start": SLOT_TEXT}, headers=auth(keys)
        )
        assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "slot_unavailable"


def test_reschedule_needs_a_time_with_an_offset_and_a_signed_in_patient(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        h = auth(keys)
        url = f"{V}/visit/bookings/{BOOKING}/reschedule"
        assert c.post(url, json={"slot_start": "2026-12-01T10:30:00"}, headers=h).status_code == 422
        assert c.post(url, json={}, headers=h).status_code == 422
        assert c.post(url, json={"slot_start": SLOT_TEXT}).status_code == 401


def test_the_rescheduled_push_line_is_fixed_words_in_three_languages() -> None:
    from app.push.service import VISIT_BODIES

    line = VISIT_BODIES["rescheduled"]
    assert set(line) == {"en", "hi", "hinglish"}
    assert "Asha" not in json.dumps(line)
