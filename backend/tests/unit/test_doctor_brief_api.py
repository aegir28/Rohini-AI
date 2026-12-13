"""The doctor brief endpoint, the clinic's notice when an appointment is confirmed, and finding doctors near a
report: full request/response round trips against a fake database."""

import asyncio
import uuid
from datetime import date
from typing import Any

import pytest

from app.auth.dependencies import CurrentUser
from app.push.service import BRIEF_BODY
from app.services.appointments import AppointmentService
from tests.support import KeyPair, make_keypair
from tests.unit.test_appointments_api import REQ, client
from tests.unit.test_clinic_api import CASE, PARTNER, RUN, USER, FakeDb, _clinic_row, auth

DOCTOR_2 = uuid.UUID("88888888-8888-4888-8888-888888888888")

REPORT: dict[str, Any] = {
    "doctor_view": {
        "presenting": [{"id": "c1", "text": "Hypertension"}],
        "symptoms": [{"id": "s1", "text": "chest discomfort on exertion"}],
        "timeline": [
            {"id": "e1", "text": "2026-09-01: Angiography at Sunrise Heart Hospital by Dr. A. Sharma"}
        ],
    },
    "labs": [
        {"text": {"en": "LDL Cholesterol: 158 mg/dL"}, "status": "high", "reference_range": "0-100"},
        {"text": {"en": "Potassium: 4.1 mmol/L"}, "status": "normal"},
    ],
    "medicines": [{"text": {"en": "Aspirin 75 mg"}, "frequency": "0-1-0", "has_prescription": True}],
    "specialist": {"who": [{"who": "Cardiologist", "why": "Chest pain with heart tests."}]},
    "profile": {"types": ["heart"]},
}


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def _source_row(**over: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "case_report": REPORT,
        "age_years": 54,
        "sex": "M",
        "pregnant": None,
        "preferred_date": date(2026, 12, 20),
        "slot": "morning",
    }
    row.update(over)
    return row


# ── the brief ───────────────────────────────────────────────────────────────────────────────────
def test_a_member_reads_the_brief_of_a_confirmed_appointment(keys: KeyPair) -> None:
    fake = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_appointment_brief_source": [_source_row()]})
    for c in client(fake, keys):
        r = c.get(f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/brief", headers=auth(keys))
        assert r.status_code == 200
        body = r.json()
        assert body["schema_version"] == "doctor_brief.v1"
        assert body["patient"] == "54 y, Male"
        assert body["visit"] == {"date": "2026-12-20", "slot": "morning"}
        assert body["problems"] == ["Hypertension"]
        assert body["abnormal_results"] == ["LDL Cholesterol: 158 mg/dL (H; ref 0-100)"]
        assert body["normal_results_count"] == 1
        assert body["medicines"] == ["Aspirin 75 mg 0-1-0"]
        assert body["treatment_so_far"] == ["2026-09-01: Angiography at a hospital by a previous doctor"]
        assert "Sunrise" not in r.text and "Sharma" not in r.text
        assert "duration" not in body, "absent, never null"


def test_no_brief_before_confirming_or_for_a_stranger(keys: KeyPair) -> None:
    not_yet = FakeDb(answers={"clinic_my": [_clinic_row()], "clinic_appointment_brief_source": []})
    for c in client(not_yet, keys):
        assert (
            c.get(f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/brief", headers=auth(keys)).status_code == 404
        )
    stranger = FakeDb(answers={"clinic_my": []})
    for c in client(stranger, keys):
        assert (
            c.get(f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/brief", headers=auth(keys)).status_code == 404
        )
    for c in client(FakeDb(), keys):
        assert c.get(f"/api/v1/clinic/{PARTNER}/appointments/{REQ}/brief").status_code == 401


# ── the clinic's notice on confirming ───────────────────────────────────────────────────────────
class StubPush:
    def __init__(self) -> None:
        self.sent: list[tuple[uuid.UUID, dict[str, str], dict[str, str]]] = []

    async def notify_owner(self, owner: uuid.UUID, bodies: dict[str, str], data: dict[str, str]) -> int:
        self.sent.append((owner, bodies, data))
        return 1


def _decide(status: str, *, members: list[uuid.UUID]) -> StubPush:
    fake = FakeDb(
        answers={
            "clinic_appointment_decide": [{"_scalar": True}],
            "appointment_notify_info": [{"patient_user_id": USER, "partner_id": PARTNER, "status": status}],
            "partner_member_ids": [(m,) for m in members],  # type: ignore[misc]  # real rows are tuples
        }
    )
    push = StubPush()
    service = AppointmentService(fake, push)  # type: ignore[arg-type]
    doctor = CurrentUser(user_id=DOCTOR_2, email=None)
    assert asyncio.run(service.decide(doctor, PARTNER, REQ, status, None))
    return push


def test_confirming_tells_the_other_members_that_a_brief_is_ready() -> None:
    other = uuid.UUID("12121212-1212-4121-8121-121212121212")
    push = _decide("confirmed", members=[DOCTOR_2, other])
    clinic_notices = [s for s in push.sent if s[2]["kind"] == "appointment_brief"]
    assert [s[0] for s in clinic_notices] == [other], "not the doctor who confirmed it"
    assert clinic_notices[0][1] == BRIEF_BODY
    assert clinic_notices[0][2] == {"kind": "appointment_brief", "appointment_id": str(REQ)}
    assert any(s[2]["kind"] == "appointment_answer" and s[0] == USER for s in push.sent), "the patient too"


def test_declining_sends_no_brief_notice() -> None:
    push = _decide("declined", members=[DOCTOR_2, uuid.uuid4()])
    assert not [s for s in push.sent if s[2]["kind"] == "appointment_brief"]


def test_the_brief_notice_says_nothing_about_the_patient() -> None:
    for text in BRIEF_BODY.values():
        assert not any(ch.isdigit() for ch in text)
        assert "Hypertension" not in text and "@" not in text


# ── doctors near a report ───────────────────────────────────────────────────────────────────────
def _partner(label: str, specialty: str | None, km: float, featured: bool = False) -> dict[str, Any]:
    return {
        "id": uuid.uuid4(),
        "code": label.upper().replace(" ", "")[:10] + "1",
        "label": label,
        "kind": "clinic",
        "city": "Indore",
        "specialty": specialty,
        "phone": None,
        "booking_url": None,
        "featured": featured,
        "distance_km": km,
    }


def test_doctors_near_a_report_best_match_first(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "select 1 as ok from public.cases": [{"ok": 1}],
            "analysis_artifacts": [{"run_id": RUN, "payload": REPORT}],
            "partners_nearby": [
                _partner("Skin Care", "Dermatology", 0.8, featured=True),
                _partner("Family Doc", "General Physician", 1.2),
                _partner("Heart Care", "Cardiology", 6.4),
            ],
        }
    )
    for c in client(fake, keys):
        r = c.get(
            f"/api/v1/cases/{CASE}/doctors-nearby", params={"lat": 22.72, "lng": 75.86}, headers=auth(keys)
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["suggested"] == ["Cardiologist"]
        assert body["run_id"] == str(RUN)
        assert body["radius_km"] == 10
        assert [(d["label"], d["match"]) for d in body["doctors"]] == [
            ("Heart Care", "best"),
            ("Family Doc", "general"),
            ("Skin Care", "other"),
        ]


def test_doctors_near_a_case_without_a_report_still_lists_doctors(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "select 1 as ok from public.cases": [{"ok": 1}],
            "analysis_artifacts": [],
            "partners_nearby": [_partner("Heart Care", "Cardiology", 2.0)],
        }
    )
    for c in client(fake, keys):
        r = c.get(f"/api/v1/cases/{CASE}/doctors-nearby?lat=22.7&lng=75.8", headers=auth(keys))
        assert r.status_code == 200
        assert "run_id" not in r.json() and r.json()["doctors"][0]["match"] == "other"


def test_doctors_near_someone_elses_case_is_not_found(keys: KeyPair) -> None:
    fake = FakeDb(answers={"select 1 as ok from public.cases": []})
    for c in client(fake, keys):
        r = c.get(f"/api/v1/cases/{CASE}/doctors-nearby?lat=22.7&lng=75.8", headers=auth(keys))
        assert r.status_code == 404


def test_doctors_near_needs_a_valid_location_and_a_sane_radius(keys: KeyPair) -> None:
    for c in client(FakeDb(), keys):
        base = f"/api/v1/cases/{CASE}/doctors-nearby"
        assert c.get(f"{base}?lat=95&lng=75.8", headers=auth(keys)).status_code == 422
        assert c.get(f"{base}?lat=22.7", headers=auth(keys)).status_code == 422, "half a location, no city"
        assert c.get(base, headers=auth(keys)).status_code == 422, "neither a location nor a city"
        assert c.get(f"{base}?city=%20", headers=auth(keys)).status_code == 422, "a blank city"
        assert c.get(f"{base}?lat=22.7&lng=75.8&radius_km=500", headers=auth(keys)).status_code == 422


# ── searching by city, without a location ───────────────────────────────────────────────────────
def test_doctors_in_a_city_best_match_first_and_no_radius(keys: KeyPair) -> None:
    rows = [
        {**_partner("Family Doc", "General Physician", 0.0)},
        {**_partner("Heart Care", "Cardiology", 0.0)},
    ]
    fake = FakeDb(
        answers={
            "select 1 as ok from public.cases": [{"ok": 1}],
            "analysis_artifacts": [{"run_id": RUN, "payload": REPORT}],
            "partners_in_city": rows,
        }
    )
    for c in client(fake, keys):
        r = c.get(f"/api/v1/cases/{CASE}/doctors-nearby", params={"city": " Indore "}, headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["city"] == "Indore" and "radius_km" not in body
        assert [(d["label"], d["match"]) for d in body["doctors"]] == [
            ("Heart Care", "best"),
            ("Family Doc", "general"),
        ]


def test_a_location_wins_over_a_city(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "select 1 as ok from public.cases": [{"ok": 1}],
            "analysis_artifacts": [],
            "partners_nearby": [_partner("Near", None, 1.0)],
        }
    )
    for c in client(fake, keys):
        r = c.get(f"/api/v1/cases/{CASE}/doctors-nearby?lat=22.7&lng=75.8&city=Delhi", headers=auth(keys))
        assert r.status_code == 200 and r.json()["radius_km"] == 10 and "city" not in r.json()


def test_cities_with_doctors(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={"partner_cities": [{"city": "Indore", "partners": 4}, {"city": "Bhopal", "partners": 1}]}
    )
    for c in client(fake, keys):
        r = c.get("/api/v1/partners/cities", headers=auth(keys))
        assert r.status_code == 200
        assert r.json() == {"cities": [{"city": "Indore", "partners": 4}, {"city": "Bhopal", "partners": 1}]}
    for c in client(FakeDb(), keys):
        assert c.get("/api/v1/partners/cities").status_code == 401
