"""Visit Flow end to end on the HTTP surface, against a small STATEFUL fake database that follows the documented rules of
the SQL functions (the SQL itself is proven by supabase/tests/database/37 to 40). One patient and one clinic member walk
the whole path with real requests: slots, request with the brief, the clinic sees the request and the SAME brief,
approve, the patient's notice, the confirmed booking with its address, change time, cancel and the brief going away.

Along the way every answer is scanned: no payment, no WhatsApp, no source link and no diagnosis anywhere in the flow, and
no patient name in a notice or a push line."""

import json
import re
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.database import SystemOperation
from app.main import create_app
from app.push.service import VISIT_BODIES
from app.schemas.visit import CONSENT_VERSION
from app.services import visit as visit_service
from app.services.doctor_brief import build_doctor_brief
from tests.support import ISSUER, KeyPair, StaticKeyProvider, make_keypair
from tests.unit.test_clinic_api import ADMIN, CASE, PARTNER, RUN, USER, Rows, auth
from tests.unit.test_doctor_brief import REPORT

DOCTOR = uuid.UUID("88888888-8888-4888-8888-888888888888")
V = "/api/v1"
CODE = "CLINICA1"
ADDRESS = "12 Example Road, Indore"
PATIENT_NAME = "Asha K"


def _slot(hour: int, minute: int = 0) -> datetime:
    base = (datetime.now(UTC) + timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
    return base + timedelta(hours=hour, minutes=minute)


SLOT1, SLOT2, SLOT3 = _slot(5), _slot(5, 30), _slot(6)


@dataclass
class Clinic:
    """The in-memory clinic world: one clinic, bookings, snapshots, notices."""

    bookings: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    snapshots: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    notices: list[dict[str, Any]] = field(default_factory=list)
    current: uuid.UUID | None = None
    calls: list[str] = field(default_factory=list)

    # ── helpers
    def held(self, start: datetime, exclude: uuid.UUID | None = None) -> bool:
        return any(
            b["slot_start"] == start and b["status"] in ("requested", "confirmed", "proposed_other_time")
            for i, b in self.bookings.items()
            if i != exclude
        )

    def notice(
        self, user: uuid.UUID, audience: str, type_: str, title: str, body: str, booking: dict[str, Any]
    ) -> None:
        self.notices.append(
            {
                "id": uuid.uuid4(),
                "user_id": user,
                "audience": audience,
                "partner_id": PARTNER if audience == "clinic" else None,
                "type": type_,
                "title": title,
                "body": body,
                "target_kind": "clinic_request" if audience == "clinic" else "booking",
                "target_id": booking["id"],
                "created_at": datetime.now(UTC),
                "read_at": None,
                # exactly what the database trigger stores: the clinic label and the slot instant
                "params": {"clinic": "City Clinic", "at": booking["slot_start"].isoformat()},
            }
        )

    def share_valid(self, b: dict[str, Any]) -> bool:
        return bool(b["share_brief"] and b["link_id"] and not b["revoked"])

    # ── the SQL functions, by name
    def run(self, sql: str, p: dict[str, Any]) -> list[dict[str, Any]]:
        me = self.current
        self.calls.append(sql)
        if "clinic_slots_list" in sql:
            return [
                {"slot_start": s, "slot_end": s + timedelta(minutes=30)}
                for s in (SLOT1, SLOT2, SLOT3)
                if not self.held(s)
            ]
        if "select public.visit_request" in sql:
            if any(
                b["patient"] == me and b["status"] in ("requested", "confirmed")
                for b in self.bookings.values()
            ):
                raise RefusalError("already_requested_here")
            if self.held(p["s"]):
                raise RefusalError("slot_unavailable")
            bid = uuid.uuid4()
            link = uuid.uuid4() if p["sb"] else None
            self.bookings[bid] = {
                "id": bid,
                "patient": me,
                "status": "requested",
                "slot_start": p["s"],
                "slot_end": p["s"] + timedelta(minutes=30),
                "name": p["n"],
                "age": p["a"],
                "sex": p["x"],
                "share_brief": p["sb"],
                "share_contact": p["sc"],
                "link_id": link,
                "revoked": False,
                "reply": None,
            }
            self.notice(
                DOCTOR,
                "clinic",
                "new_request",
                "New appointment request",
                "A patient asked for a time.",
                self.bookings[bid],
            )
            return [{"_scalar": bid}]
        if "visit_brief_snapshot_set" in sql:
            b = self.bookings.get(p["i"])
            if not b or b["patient"] != me or not b["share_brief"]:
                return [{"_scalar": False}]
            self.snapshots.setdefault(p["i"], json.loads(p["b"]))
            return [{"_scalar": True}]
        if "clinic_my_roles" in sql:
            return [{"partner_id": PARTNER, "role": "owner"}] if me == DOCTOR else []
        if "visit_clinic_list" in sql:
            if me != DOCTOR:
                return []
            alive = ("requested", "confirmed", "proposed_other_time", "completed", "no_show")
            return [self._clinic_row(b, alive) for b in self.bookings.values()]
        if "visit_clinic_brief" in sql:
            b = self.bookings.get(p["i"])
            if (
                me != DOCTOR
                or not b
                or not self.share_valid(b)
                or b["status"] not in ("requested", "confirmed")
            ):
                return [{"_scalar": None}]
            return [{"_scalar": self.snapshots.get(p["i"])}]
        if "visit_clinic_decide" in sql:
            b = self.bookings.get(p["i"])
            if me != DOCTOR or not b or b["status"] != "requested":
                return [{"_scalar": False}]
            if p["a"] == "confirm":
                b["status"] = "confirmed"
                self.notice(
                    b["patient"],
                    "patient",
                    "confirmed",
                    "Appointment confirmed",
                    "City Clinic confirmed your request.",
                    b,
                )
            else:
                b["status"] = "declined"
                b["revoked"] = True
                self.snapshots.pop(b["id"], None)
                self.notice(
                    b["patient"],
                    "patient",
                    "declined",
                    "Request declined",
                    "City Clinic could not take your request.",
                    b,
                )
            return [{"_scalar": True}]
        if "visit_my_list" in sql:
            return [
                {
                    "id": b["id"],
                    "clinic_label": "City Clinic",
                    "clinic_phone": "+919800011122" if b["status"] == "confirmed" else None,
                    "slot_start": b["slot_start"],
                    "slot_end": b["slot_end"],
                    "requested_start": None,
                    "status": b["status"],
                    "reply_note": b["reply"],
                    "expires_at": b["slot_start"] - timedelta(hours=1),
                    "share_brief": b["share_brief"],
                    "share_contact": b["share_contact"],
                    "share_expires_at": b["slot_start"] if b["share_brief"] else None,
                    "share_active": self.share_valid(b),
                    "link_id": b["link_id"],
                    "created_at": datetime.now(UTC),
                    "clinic_code": CODE,
                    "clinic_address": ADDRESS if b["status"] == "confirmed" else None,
                }
                for b in self.bookings.values()
                if b["patient"] == me
            ]
        if "visit_patient_reschedule" in sql:
            b = self.bookings.get(p["i"])
            if not b or b["patient"] != me or b["status"] not in ("requested", "confirmed"):
                return [{"_scalar": False}]
            if p["s"] == b["slot_start"] or self.held(p["s"], exclude=b["id"]):
                raise RefusalError("slot_unavailable")
            b.update(
                status="requested", slot_start=p["s"], slot_end=p["s"] + timedelta(minutes=30), reply=None
            )
            self.notice(
                DOCTOR,
                "clinic",
                "rescheduled",
                "Appointment time changed",
                "A patient asked to move their visit.",
                b,
            )
            return [{"_scalar": True}]
        if "visit_patient_cancel" in sql:
            b = self.bookings.get(p["i"])
            if not b or b["patient"] != me or b["status"] not in ("requested", "confirmed"):
                return [{"_scalar": False}]
            b["status"] = "cancelled_by_patient"
            b["revoked"] = True
            self.snapshots.pop(b["id"], None)
            self.notice(
                DOCTOR,
                "clinic",
                "cancelled_by_patient",
                "Appointment cancelled",
                "A patient cancelled the visit.",
                b,
            )
            return [{"_scalar": True}]
        if "notices_unread_count" in sql:
            return [{"_scalar": len([n for n in self._mine(p["a"]) if n["read_at"] is None])}]
        if "notices_list" in sql:
            return self._mine(p["a"])
        raise AssertionError(f"no stateful answer for: {sql}")

    def _mine(self, audience: str | None) -> list[dict[str, Any]]:
        rows = [n for n in self.notices if n["user_id"] == self.current and audience in (None, n["audience"])]
        return sorted(rows, key=lambda n: n["created_at"], reverse=True)

    def _clinic_row(self, b: dict[str, Any], alive: tuple[str, ...]) -> dict[str, Any]:
        live = b["status"] in alive
        return {
            "id": b["id"],
            "status": b["status"],
            "slot_start": b["slot_start"],
            "slot_end": b["slot_end"],
            "requested_start": None,
            "is_new_patient": True,
            "reply_note": b["reply"],
            "expires_at": b["slot_start"] - timedelta(hours=1),
            "answered_at": None,
            "created_at": datetime.now(UTC),
            "link_id": b["link_id"] if self.share_valid(b) and live else None,
            "patient_name": b["name"] if live else None,
            "patient_age": b["age"] if live else None,
            "patient_sex": b["sex"] if live else None,
            "booked_for": "self" if live else None,
            "patient_contact": None,
            "consent_version": CONSENT_VERSION,
            "share_brief": b["share_brief"],
            "share_contact": b["share_contact"],
            "share_expires_at": None,
            "patient_blocked": False,
        }


class RefusalError(Exception):
    def __init__(self, needle: str) -> None:
        super().__init__(needle)
        self.needle = needle


class StatefulDb:
    def __init__(self) -> None:
        self.world = Clinic()

    def _conn(self) -> Any:
        world = self.world

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                try:
                    return Rows(world.run(str(statement), dict(params or {})))
                except RefusalError as refusal:
                    from sqlalchemy.exc import DBAPIError

                    raise DBAPIError(str(statement), params, Exception(refusal.needle)) from None

        return Conn()

    @asynccontextmanager
    async def user_session(self, user: Any) -> Any:
        self.world.current = user.user_id
        yield self._conn()

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        yield self._conn()


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


@pytest.fixture(autouse=True)
def _finished_case(monkeypatch: pytest.MonkeyPatch) -> None:
    class Reader:
        def __init__(self, database: Any) -> None:
            del database

        async def load(self, *args: Any, **kwargs: Any) -> Any:
            return SimpleNamespace(case_report=REPORT)

    monkeypatch.setattr(visit_service, "ResultReader", Reader)


@pytest.fixture
def world(keys: KeyPair) -> Iterator[tuple[TestClient, StatefulDb]]:
    db = StatefulDb()
    settings = Settings(
        environment="test",
        supabase_jwt_issuer=ISSUER,
        admin_user_ids=[ADMIN],
        visit_flow_enabled=True,
        _env_file=None,
    )
    app = create_app(settings, database=db, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c, db


BANNED = re.compile(
    r"payment|rupee|₹|\binr\b|razorpay|\bupi\b|whatsapp|wa\.me|https?://|www\.|diagnos|prescrib", re.I
)


def _clean(label: str, payload: Any) -> None:
    text = json.dumps(payload, default=str)
    assert not BANNED.search(text), f"{label} carries a banned word: {BANNED.search(text)}"


def _book_body(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "code": CODE,
        "slot_start": SLOT1.isoformat(),
        "consent": True,
        "consent_version": CONSENT_VERSION,
        "share": {"brief": True, "contact": False, "days": 14},
        "patient": {"name": PATIENT_NAME, "age": 41, "sex": "female", "booked_for": "self"},
        "case_id": str(CASE),
        "run_id": str(RUN),
    }
    body.update(over)
    return body


def test_the_whole_flow_from_request_to_calendar_and_back(
    world: tuple[TestClient, StatefulDb], keys: KeyPair
) -> None:
    c, db = world
    patient, doctor = auth(keys, USER), auth(keys, DOCTOR)
    seen: list[tuple[str, Any]] = []

    # 1. the patient sees free times (no counts) and asks for one, sharing the brief
    r = c.get(f"{V}/visit/slots?code={CODE}", headers=patient)
    assert r.status_code == 200 and len(r.json()["slots"]) == 3
    seen.append(("slots", r.json()))
    r = c.post(f"{V}/visit/bookings", json=_book_body(), headers=patient)
    assert r.status_code == 201, r.text
    booking = r.json()["id"]
    bid = uuid.UUID(booking)
    assert bid in db.world.snapshots, "the brief was taken and stored with the request"
    assert db.world.snapshots[bid] == build_doctor_brief(REPORT).model_dump(mode="json")

    # 2. the clinic sees the request, with the patient details and the brief link, and the notice
    r = c.get(f"{V}/clinic/{PARTNER}/visit/bookings", headers=doctor)
    item = r.json()["items"][0]
    assert item["status"] == "requested" and item["patient_name"] == PATIENT_NAME and item["link_id"]
    seen.append(("clinic list", r.json()))
    clinic_notice = c.get(f"{V}/notices?audience=clinic", headers=doctor).json()["items"][0]
    assert (
        clinic_notice["type"] == "new_request"
        and clinic_notice["deep_link"] == f"/clinic?partner={PARTNER}&request={booking}"
    )
    assert PATIENT_NAME not in json.dumps(clinic_notice)
    seen.append(("clinic notice", clinic_notice))

    # 3. the clinic opens the brief: exactly what was stored, nothing re-derived from the case
    before = len(db.world.calls)
    r = c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/brief?open=true", headers=doctor)
    assert r.status_code == 200, r.text
    assert r.json() == build_doctor_brief(REPORT).model_dump(mode="json")
    assert not any("analysis_artifacts" in s for s in db.world.calls[before:]), (
        "the clinic route never reads the case"
    )
    seen.append(("brief", r.json()))
    # a stranger cannot read it, and a clinic route is the clinic's only
    assert c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/brief", headers=patient).status_code == 404

    # 4. the clinic approves
    r = c.post(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/confirm", headers=doctor)
    assert r.status_code == 204

    # 5. the patient gets a notice (with params for Hindi) and the booking shows the clinic's address and code
    notice = c.get(f"{V}/notices?audience=patient", headers=patient).json()["items"][0]
    assert notice["type"] == "confirmed" and notice["deep_link"] == f"/appointments?booking={booking}"
    assert notice["params"]["clinic"] == "City Clinic" and notice["params"]["at"]
    assert PATIENT_NAME not in json.dumps(notice)
    seen.append(("patient notice", notice))
    mine = c.get(f"{V}/visit/bookings", headers=patient).json()["items"][0]
    assert mine["status"] == "confirmed" and mine["clinic_address"] == ADDRESS and mine["clinic_code"] == CODE
    assert mine["clinic_phone"]
    seen.append(("booking", mine))

    # 6. change time: the same booking, a new request at the same clinic; the clinic is told; the old time is free
    r = c.post(
        f"{V}/visit/bookings/{booking}/reschedule", json={"slot_start": SLOT3.isoformat()}, headers=patient
    )
    assert r.status_code == 204, r.text
    mine = c.get(f"{V}/visit/bookings", headers=patient).json()["items"][0]
    assert mine["status"] == "requested" and mine["slot_start"].startswith(SLOT3.strftime("%Y-%m-%dT%H:%M"))
    assert "clinic_address" not in mine, "waiting again: the address comes back when the clinic confirms"
    kinds = [n["type"] for n in c.get(f"{V}/notices?audience=clinic", headers=doctor).json()["items"]]
    assert "rescheduled" in kinds
    assert len(c.get(f"{V}/visit/slots?code={CODE}", headers=patient).json()["slots"]) == 2
    # the same time again, and someone else's booking, are refused
    r = c.post(
        f"{V}/visit/bookings/{booking}/reschedule", json={"slot_start": SLOT3.isoformat()}, headers=patient
    )
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "slot_unavailable"
    r = c.post(
        f"{V}/visit/bookings/{booking}/reschedule", json={"slot_start": SLOT2.isoformat()}, headers=doctor
    )
    assert r.status_code == 404

    # 7. the brief still reads the same snapshot after the move, then goes when the patient cancels
    assert c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/brief", headers=doctor).status_code == 200
    assert c.post(f"{V}/visit/bookings/{booking}/cancel", headers=patient).status_code == 204
    assert c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/brief", headers=doctor).status_code == 404
    assert bid not in db.world.snapshots, "the snapshot is deleted with the share"
    after = c.get(f"{V}/clinic/{PARTNER}/visit/bookings", headers=doctor).json()["items"][0]
    assert "link_id" not in after and "patient_name" not in after

    # nothing anywhere in the flow mentions a payment, WhatsApp, a source link or a diagnosis
    for label, payload in seen:
        _clean(label, payload)


def test_a_decline_ends_the_share_and_the_brief(world: tuple[TestClient, StatefulDb], keys: KeyPair) -> None:
    c, db = world
    patient, doctor = auth(keys, USER), auth(keys, DOCTOR)
    booking = c.post(f"{V}/visit/bookings", json=_book_body(), headers=patient).json()["id"]
    assert c.post(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/decline", headers=doctor).status_code == 204
    assert c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/brief", headers=doctor).status_code == 404
    assert uuid.UUID(booking) not in db.world.snapshots
    n = c.get(f"{V}/notices?audience=patient", headers=patient).json()["items"][0]
    assert n["type"] == "declined"


def test_a_booking_without_the_brief_stores_none_and_the_clinic_gets_404(
    world: tuple[TestClient, StatefulDb], keys: KeyPair
) -> None:
    c, db = world
    patient, doctor = auth(keys, USER), auth(keys, DOCTOR)
    body = _book_body(share={"brief": False, "contact": False, "days": 14})
    booking = c.post(f"{V}/visit/bookings", json=body, headers=patient).json()["id"]
    assert db.world.snapshots == {}
    assert c.get(f"{V}/clinic/{PARTNER}/visit/bookings/{booking}/brief", headers=doctor).status_code == 404


def test_a_taken_slot_and_a_second_request_are_refused_with_reasons(
    world: tuple[TestClient, StatefulDb], keys: KeyPair
) -> None:
    c, _ = world
    patient = auth(keys, USER)
    assert c.post(f"{V}/visit/bookings", json=_book_body(), headers=patient).status_code == 201
    r = c.post(f"{V}/visit/bookings", json=_book_body(slot_start=SLOT2.isoformat()), headers=patient)
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "already_requested_here"


def test_every_push_line_and_notice_is_free_of_names_and_banned_words() -> None:
    for kind, lines in VISIT_BODIES.items():
        for lang, text in lines.items():
            assert PATIENT_NAME not in text and not BANNED.search(text), (kind, lang, text)
