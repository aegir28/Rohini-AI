"""Doctors near you, booking and the doctor brief, end to end over HTTP against a real database: the real RLS paths
(the patient's case and report, the clinic's membership) and the real system-role partner queries."""

import json
import uuid
from collections.abc import AsyncIterator, Callable, Coroutine
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report
from app.core.config import Settings
from app.main import create_app
from tests.integration.conftest import Admin, insert_case
from tests.support import ISSUER, StaticKeyProvider, claims, make_keypair, mint

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]
HEART = Path(__file__).resolve().parents[3] / "evals" / "regressions" / "SEVO-REG-HEART-001" / "input.json"


@pytest.fixture
async def api(
    app_database_url: SecretStr, system_database_url: SecretStr
) -> AsyncIterator[tuple[httpx.AsyncClient, Any, Any]]:
    keys = make_keypair("k")
    settings = Settings(
        environment="test",
        database_url=app_database_url,
        system_database_url=system_database_url,
        supabase_jwt_issuer=ISSUER,
        _env_file=None,
    )
    app = create_app(settings, key_provider=StaticKeyProvider(keys))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client, keys, app.state.database
    await app.state.database.dispose()


def h(keys: Any, user_id: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(user_id))}"}


def _heart_report() -> dict[str, Any]:
    case, src = case_from_input(read_input(HEART))
    report = json.loads(json.dumps(build_report(case, source_text=src, lang="en", today=date(2026, 10, 13))))
    # A name a doctor must never see in the brief.
    report["doctor_view"]["timeline"].append(
        {"id": "evt_99", "text": "2026-09-01: Angiography at Sunrise Heart Hospital by Dr. A. K. Sharma"}
    )
    return report


async def test_find_book_accept_and_read_the_brief(
    api: tuple[httpx.AsyncClient, Any, Any], make_user: MakeUser, admin: Admin
) -> None:
    client, keys, database = api
    patient, doctor, stranger = await make_user(), await make_user(), await make_user()
    tag = uuid.uuid4().hex[:6].upper()

    # A cardiology clinic about 2 km away, a dermatology clinic next door, and the doctor as a member of the first.
    code, skin = f"HEART{tag}", f"SKIN{tag}"
    town = f"Testpur {tag}"  # partners outlive a test run: a city of this run's own
    await admin("delete from public.partners where city like 'Testpur %'")  # earlier runs' leftovers
    heart_id = (
        await admin(
            "select id from public.admin_partner_create(:c, 'Heart Care', 0, :by, 'clinic', :city, 22.7350,"
            " 75.8700, 'Cardiology', null, null)",
            {"c": code, "by": doctor.user_id, "city": town},
        )
    )[0]["id"]
    await admin(
        "select id from public.admin_partner_create(:c, 'Skin Care', 0, :by, 'clinic', :city, 22.7200,"
        " 75.8600, 'Dermatology', null, null)",
        {"c": skin, "by": doctor.user_id, "city": town},
    )
    email = (await admin("select email from auth.users where id = :i", {"i": doctor.user_id}))[0]["email"]
    await admin("select public.admin_partner_member_add(:p, :e)", {"p": heart_id, "e": email})

    # The patient's finished case and its stored report.
    ids = await insert_case(database, patient)
    run_id = uuid.uuid4()
    await admin(
        "insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status)"
        " values (:r, :o, :c, 'case_analysis', '1', 'complete')",
        {"r": run_id, "o": patient.user_id, "c": ids["case"]},
    )
    await admin(
        "insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, schema_version, status, payload)"
        " values (:o, :c, :r, 'case_report', 'case_report.v3', 'ok', cast(:p as jsonb))",
        {"o": patient.user_id, "c": ids["case"], "r": run_id, "p": json.dumps(_heart_report())},
    )
    case = ids["case"]
    me = h(keys, patient.user_id)

    # ── near you, by location: the heart clinic first though the skin clinic is nearer ──
    r = await client.get(f"/api/v1/cases/{case}/doctors-nearby?lat=22.7196&lng=75.8577", headers=me)
    assert r.status_code == 200, r.text
    body = r.json()
    mine = [d for d in body["doctors"] if d["code"] in (code, skin)]
    assert [(d["code"], d["match"]) for d in mine] == [(code, "best"), (skin, "other")]
    assert body["run_id"] == str(run_id) and body["radius_km"] == 10
    assert 1.0 < mine[0]["distance_km"] < 3.0

    # ── without a location: the city list, then the same ranking by city ──
    cities = (await client.get("/api/v1/partners/cities", headers=me)).json()["cities"]
    assert {"city": town, "partners": 2} in cities
    r = await client.get(f"/api/v1/cases/{case}/doctors-nearby", params={"city": town.lower()}, headers=me)
    assert r.status_code == 200 and r.json()["city"] == town.lower()
    assert [d["code"] for d in r.json()["doctors"]] == [code, skin]

    # ── nobody else's case ──
    r = await client.get(
        f"/api/v1/cases/{case}/doctors-nearby?lat=22.7&lng=75.8", headers=h(keys, stranger.user_id)
    )
    assert r.status_code == 404

    # ── book, sharing the report ──
    days = (await client.get(f"/api/v1/clinic/slots?code={code}", headers=me)).json()["days"]
    day = next(d["date"] for d in days if d["morning"] and d["date"] > date.today().isoformat())
    r = await client.post(
        "/api/v1/appointments",
        json={
            "code": code,
            "date": day,
            "slot": "morning",
            "consent": True,
            "label": "A K",
            "case_id": str(case),
            "run_id": str(run_id),
        },
        headers=me,
    )
    assert r.status_code == 201, r.text
    appt = r.json()["id"]

    # ── the clinic: no brief until it accepts ──
    doc = h(keys, doctor.user_id)
    items = (await client.get(f"/api/v1/clinic/{heart_id}/appointments", headers=doc)).json()["items"]
    assert any(i["id"] == appt and i.get("link_id") for i in items)
    brief_url = f"/api/v1/clinic/{heart_id}/appointments/{appt}/brief"
    assert (await client.get(brief_url, headers=doc)).status_code == 404
    r = await client.post(
        f"/api/v1/clinic/{heart_id}/appointments/{appt}/decision", json={"status": "confirmed"}, headers=doc
    )
    assert r.status_code == 204

    r = await client.get(brief_url, headers=doc)
    assert r.status_code == 200, r.text
    brief = r.json()
    assert brief["patient"] == "40 y, Female", "age and sex from the person, never a name"
    assert brief["visit"] == {"date": day, "slot": "morning"}
    assert "Atorvastatin 20 mg 0-0-1" in brief["medicines"]
    assert any(x.startswith("LDL Cholesterol: 158 mg/dL (H") for x in brief["abnormal_results"])
    assert "Angiography at a hospital by a previous doctor" in " ".join(brief["treatment_so_far"])
    for leaked in ("Sunrise", "Sharma", "NAIR", "Nair"):
        assert leaked not in r.text, leaked

    # ── nobody else reads it: not the patient, not a stranger ──
    assert (await client.get(brief_url, headers=me)).status_code == 404
    assert (await client.get(brief_url, headers=h(keys, stranger.user_id))).status_code == 404

    # ── the patient cancels: the brief and the shared case go ──
    assert (await client.post(f"/api/v1/appointments/{appt}/cancel", headers=me)).status_code == 204
    assert (await client.get(brief_url, headers=doc)).status_code == 404
    revoked = await admin(
        "select revoked_at from public.case_share_links where partner_id = :p and run_id = :r",
        {"p": heart_id, "r": run_id},
    )
    assert revoked and revoked[0]["revoked_at"] is not None
    assert date.fromisoformat(day) <= date.today() + timedelta(days=30)
    await admin("delete from public.partners where city = :t", {"t": town})
