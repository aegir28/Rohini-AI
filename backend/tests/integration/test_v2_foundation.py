# ruff: noqa: F811
"""Rohini AI 2.0 on real Postgres: account consent, the tutorial flag, idempotent case creation, profile isolation (across
accounts and across sibling profiles), the patient-safe progress feed, the patient report, the operator-only gate and the
20-per-analysis follow-up allowance. A scripted fake model stands in for the AI; nothing leaves the machine."""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.credits.ledger import CreditLedger
from app.db.database import Database
from app.main import create_app
from app.orchestration.starter import AnalysisStarter
from app.orchestration.store import PostgresOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from tests.integration.conftest import Admin, insert_case
from tests.integration.test_case_chat import kinds, make_rig, reply
from tests.integration.test_cases_and_documents import HMAC, NEW_CASE, Api, MakeUser
from tests.integration.test_cases_and_documents import api as _legacy_api  # noqa: F401
from tests.integration.test_family_people import add, person
from tests.support import ISSUER, InMemoryStorage, StaticKeyProvider, make_keypair

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
V = "2026-12-v1"
ACCEPT = {"version": V, "policy_version": V}


class ProfileApi(Api):
    """The 2.0 client: every patient call carries `X-Profile-Id`. Unless a test sets the header itself (or opts out
    with `X-Test-No-Profile`), the account's own ("self") profile is used, as the web app does by default."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.tokens: dict[str, str] = {}
        self.selves: dict[str, str] = {}

    def h(self, user: CurrentUser) -> dict[str, str]:
        headers = super().h(user)
        self.tokens[headers["Authorization"]] = str(user.user_id)
        return headers

    async def add_profile_header(self, request: httpx.Request) -> None:
        if request.headers.pop("X-Test-No-Profile", None) is not None or "X-Profile-Id" in request.headers:
            return
        auth = request.headers.get("Authorization", "")
        if auth not in self.tokens or request.url.path.startswith("/api/v1/people"):
            return
        if auth not in self.selves:
            r = await self.client.get("/api/v1/people", headers={"Authorization": auth})
            people = r.json().get("people", []) if r.status_code == 200 else []
            self.selves[auth] = next((p["id"] for p in people if p["is_self"]), "")
        if self.selves[auth]:  # an account without a profile (the operator fixture) sends none
            request.headers["X-Profile-Id"] = self.selves[auth]


@pytest.fixture
async def strict(
    app_database_url: SecretStr, system_database_url: SecretStr
) -> AsyncIterator[tuple[Api, Any]]:
    """The app with the 2.0 defaults: account consent REQUIRED, internal views operator-only."""
    keys = make_keypair("v2-key")
    storage = InMemoryStorage()
    holder: dict[str, Any] = {}
    settings = Settings(
        environment="test",
        database_url=app_database_url,
        system_database_url=system_database_url,
        supabase_jwt_issuer=ISSUER,
        audit_ip_hmac_secret=HMAC,
        consent_required=True,
        patient_internal_views=False,
        consent_version=V,
        consent_policy_version=V,
        admin_roles={uuid.UUID("00000000-0000-4000-8000-0000000000aa"): "viewer"},
        _env_file=None,
    )
    app = create_app(settings, key_provider=StaticKeyProvider(keys), storage=storage)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        holder["api"] = ProfileApi(client, keys, storage)
        client.event_hooks = {"request": [holder["api"].add_profile_header], "response": []}
        yield holder["api"], app
    await app.state.database.dispose()


async def accept(api: Api, user: CurrentUser) -> None:
    r = await api.client.post("/api/v1/consent", json=ACCEPT, headers=api.h(user))
    assert r.status_code == 200, r.text


# ── consent ────────────────────────────────────────────────────────────────────────────────────────
async def test_a_case_needs_the_current_account_consent_not_a_consent_per_case(
    strict: tuple[Api, Any], make_user: MakeUser
) -> None:
    api, _ = strict
    user = await make_user()
    status = (await api.client.get("/api/v1/consent/status", headers=api.h(user))).json()
    assert (
        status["accepted"] is False and status["requires_consent"] is True and status["current_version"] == V
    )
    assert "accepted_at" not in status
    blocked = await api.client.post("/api/v1/cases", json=NEW_CASE, headers=api.h(user))
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert blocked.json()["error"]["details"] == {"required_version": V, "required_policy_version": V}
    await accept(api, user)
    after = (await api.client.get("/api/v1/consent/status", headers=api.h(user))).json()
    assert after["accepted"] is True and after["requires_consent"] is False and after["accepted_at"]
    # one acceptance covers every case: no per-case consent
    for _ in range(2):
        assert (await api.client.post("/api/v1/cases", json=NEW_CASE, headers=api.h(user))).status_code == 201


async def test_accepting_twice_stores_one_record_and_an_old_version_is_refused(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, _ = strict
    user = await make_user()
    await accept(api, user)
    await accept(api, user)
    rows = await admin(
        "select count(*) as n from public.consent_records where account_id = :u", {"u": user.user_id}
    )
    assert rows[0]["n"] == 1
    old = await api.client.post(
        "/api/v1/consent", json={"version": "2025-old", "policy_version": V}, headers=api.h(user)
    )
    assert old.status_code == 409 and old.json()["error"]["code"] == "CONSENT_VERSION_MISMATCH"
    assert old.json()["error"]["details"]["current_version"] == V


async def test_a_new_consent_version_asks_again_and_withdrawal_asks_again(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, app = strict
    user = await make_user()
    await accept(api, user)
    app.state.settings.consent_version = "2027-01-v2"  # a material bump
    status = (await api.client.get("/api/v1/consent/status", headers=api.h(user))).json()
    assert status["requires_consent"] is True and status["accepted_version"] == V
    assert (await api.client.post("/api/v1/cases", json=NEW_CASE, headers=api.h(user))).status_code == 403
    app.state.settings.consent_version = V
    assert (await api.client.get("/api/v1/consent/status", headers=api.h(user))).json()["accepted"] is True
    # withdrawing consent (data rights) stamps the record, so the consent screen shows again
    async with app.state.database.user_session(user) as conn:
        from sqlalchemy import text

        await conn.execute(text("select public.consent_withdraw_all()"))
    assert (await api.client.get("/api/v1/consent/status", headers=api.h(user))).json()["accepted"] is False
    await accept(api, user)  # and accepting again works
    assert (await api.client.get("/api/v1/consent/status", headers=api.h(user))).json()["accepted"] is True


async def test_consent_is_private_to_the_account(strict: tuple[Api, Any], make_user: MakeUser) -> None:
    api, _ = strict
    a, b = await make_user(), await make_user()
    await accept(api, a)
    assert (await api.client.get("/api/v1/consent/status", headers=api.h(b))).json()["accepted"] is False
    assert (await api.client.post("/api/v1/cases", json=NEW_CASE, headers=api.h(b))).status_code == 403


async def test_the_urgent_help_screen_is_never_held_behind_consent(
    strict: tuple[Api, Any], make_user: MakeUser
) -> None:
    api, _ = strict
    user = await make_user()
    urgent = await api.client.post(
        "/api/v1/cases", json=NEW_CASE | {"concern": "I have chest pain right now"}, headers=api.h(user)
    )
    assert urgent.status_code == 422 and urgent.json()["error"]["code"] == "URGENT_HELP_NEEDED"


async def test_the_data_export_carries_the_consent_history_of_the_owner_only(
    strict: tuple[Api, Any], make_user: MakeUser
) -> None:
    from sqlalchemy import text

    api, app = strict
    a, b = await make_user(), await make_user()
    await accept(api, a)
    async with app.state.database.user_session(a) as conn:
        mine = (await conn.execute(text("select public.export_my_data()"))).scalar_one()
    async with app.state.database.user_session(b) as conn:
        theirs = (await conn.execute(text("select public.export_my_data()"))).scalar_one()
    assert [r["version"] for r in mine["consent_records"]] == [V] and theirs["consent_records"] == []
    assert "progress_events" in mine and "follow_up_counters" in mine


# ── tutorial ───────────────────────────────────────────────────────────────────────────────────────
async def test_the_tutorial_is_completed_once_and_can_be_replayed(
    strict: tuple[Api, Any], make_user: MakeUser
) -> None:
    api, _ = strict
    a, b = await make_user(), await make_user()
    url = "/api/v1/onboarding/tutorial"
    assert (await api.client.get(url, headers=api.h(a))).json() == {"completed": False}
    first = (await api.client.post(url, json={"action": "complete"}, headers=api.h(a))).json()
    assert first["completed"] is True and first["completed_at"]
    again = (await api.client.post(url, json={"action": "complete"}, headers=api.h(a))).json()
    assert again["completed_at"] == first["completed_at"]  # the first completion time is kept
    assert (await api.client.get(url, headers=api.h(b))).json() == {"completed": False}  # per account
    assert (await api.client.post(url, json={"action": "reset"}, headers=api.h(a))).json() == {
        "completed": False
    }
    assert (await api.client.post(url, json={"action": "nope"}, headers=api.h(a))).status_code == 422


# ── idempotent case creation ───────────────────────────────────────────────────────────────────────
async def test_the_same_idempotency_key_returns_the_same_case(
    strict: tuple[Api, Any], make_user: MakeUser
) -> None:
    api, _ = strict
    user, other = await make_user(), await make_user()
    await accept(api, user)
    await accept(api, other)
    h = api.h(user) | {"Idempotency-Key": "case-key-000001"}
    first = await api.client.post("/api/v1/cases", json=NEW_CASE, headers=h)
    second = await api.client.post("/api/v1/cases", json=NEW_CASE, headers=h)
    assert first.status_code == 201 and second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert len((await api.client.get("/api/v1/cases", headers=api.h(user))).json()) == 1
    # a different key is a different case; another account's identical key is its own case
    third = await api.client.post(
        "/api/v1/cases", json=NEW_CASE, headers=api.h(user) | {"Idempotency-Key": "case-key-000002"}
    )
    assert third.status_code == 201 and third.json()["id"] != first.json()["id"]
    theirs = await api.client.post(
        "/api/v1/cases", json=NEW_CASE, headers=api.h(other) | {"Idempotency-Key": "case-key-000001"}
    )
    assert theirs.status_code == 201 and theirs.json()["id"] != first.json()["id"]
    bad = await api.client.post(
        "/api/v1/cases", json=NEW_CASE, headers=api.h(user) | {"Idempotency-Key": "short"}
    )
    assert bad.status_code == 422


async def test_a_double_submit_at_once_makes_one_case(strict: tuple[Api, Any], make_user: MakeUser) -> None:
    api, _ = strict
    user = await make_user()
    await accept(api, user)
    h = api.h(user) | {"Idempotency-Key": "case-key-race-01"}
    results = await asyncio.gather(
        *(api.client.post("/api/v1/cases", json=NEW_CASE, headers=h) for _ in range(5))
    )
    assert {r.status_code for r in results} <= {200, 201} and sum(r.status_code == 201 for r in results) == 1
    assert len({r.json()["id"] for r in results}) == 1
    assert len((await api.client.get("/api/v1/cases", headers=api.h(user))).json()) == 1


# ── profiles: five at most, bound to the account, isolated ─────────────────────────────────────────
async def test_the_database_itself_refuses_a_sixth_profile(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, _ = strict
    user = await make_user()
    for i in range(4):
        assert (await add(api, user, person(f"P{i}", relation="other"))).status_code == 201
    over = await add(api, user, person("Sixth", relation="other"))
    assert over.status_code == 409 and over.json()["error"]["code"] == "PERSON_LIMIT_REACHED"
    with pytest.raises(Exception, match="profile_limit"):  # a path that skips the service
        await admin(
            "insert into public.people (owner_user_id, display_name, relation, sex, age_years, consent_basis,"
            " consent_version, consented_at) values (:u, 'Sneaky', 'other', 'M', 30, 'permission', 'v1', now())",
            {"u": user.user_id},
        )


async def test_every_case_is_bound_to_a_profile_of_the_same_account(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, _ = strict
    a, b = await make_user(), await make_user()
    for u in (a, b):
        await accept(api, u)
    papa = (await add(api, a, person())).json()
    theirs = (await add(api, b, person("Their papa"))).json()
    mine_default = await api.create_case(a)
    for_papa = (
        await api.client.post(
            "/api/v1/cases",
            json=NEW_CASE | {"person_id": papa["id"]},
            headers=api.h(a) | {"X-Profile-Id": papa["id"]},
        )
    ).json()
    assert mine_default["person_relation"] == "self" and for_papa["person_id"] == papa["id"]
    # a profile of another account is "not found", never a case
    refused = await api.client.post(
        "/api/v1/cases",
        json=NEW_CASE | {"person_id": theirs["id"]},
        headers=api.h(a) | {"X-Profile-Id": theirs["id"]},
    )
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "PROFILE_NOT_ALLOWED"
    # a sibling profile's cases are listed for that profile only
    only_papa = (
        await api.client.get(
            f"/api/v1/cases?person_id={papa['id']}", headers=api.h(a) | {"X-Profile-Id": papa["id"]}
        )
    ).json()
    assert [c["id"] for c in only_papa] == [for_papa["id"]]
    only_self = (
        await api.client.get(f"/api/v1/cases?person_id={mine_default['person_id']}", headers=api.h(a))
    ).json()
    assert [c["id"] for c in only_self] == [mine_default["id"]]
    # the database never holds a case without a profile
    assert (await admin("select count(*) as n from public.cases where person_id is null"))[0]["n"] == 0


async def test_account_a_cannot_read_or_write_account_b_through_the_api(
    strict: tuple[Api, Any], make_user: MakeUser
) -> None:
    api, _ = strict
    a, b = await make_user(), await make_user()
    for u in (a, b):
        await accept(api, u)
    case = await api.create_case(b)
    cid, h = case["id"], api.h(a)
    gets = [
        f"/api/v1/cases/{cid}",
        f"/api/v1/cases/{cid}/progress",
        f"/api/v1/cases/{cid}/report",
        f"/api/v1/cases/{cid}/chat",
        f"/api/v1/cases/{cid}/documents",
    ]
    for url in gets:
        r = await api.client.get(url, headers=h)
        assert r.status_code == 404, (url, r.status_code, r.text)
    assert (
        await api.client.patch(f"/api/v1/cases/{cid}", json={"title": "mine now"}, headers=h)
    ).status_code == 404
    assert (await api.client.delete(f"/api/v1/cases/{cid}", headers=h)).status_code == 404
    assert (
        await api.client.post(f"/api/v1/cases/{cid}/chat", json={"message": "hi"}, headers=h)
    ).status_code == 404
    assert (await api.client.get("/api/v1/cases", headers=h)).json() == []
    # b's case is untouched
    assert (await api.client.get(f"/api/v1/cases/{cid}", headers=api.h(b))).json()["title"] == case["title"]


async def test_the_database_blocks_a_cross_account_binding_even_if_the_service_is_bypassed(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin, database: Database
) -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    a, b = await make_user(), await make_user()
    theirs = (
        await admin(
            "select id from public.people where owner_user_id = :u and relation = 'self'", {"u": b.user_id}
        )
    )[0]["id"]
    patient, case = uuid.uuid4(), uuid.uuid4()
    with pytest.raises(IntegrityError):  # composite foreign key (person_id, owner_user_id)
        async with database.user_session(a) as conn:
            await conn.execute(
                text("insert into public.patients (id, age_years, sex) values (:p, 40, 'F')"), {"p": patient}
            )
            await conn.execute(
                text(
                    "insert into public.cases (id, patient_id, code, concern, person_id)"
                    " values (:c, :p, 'AC-XSS1', 'synthetic', :pe)"
                ),
                {"c": case, "p": patient, "pe": theirs},
            )
    # and RLS hides b's rows from a
    async with database.user_session(a) as conn:
        assert (
            await conn.execute(
                text("select count(*) from public.people where owner_user_id = :b"), {"b": b.user_id}
            )
        ).scalar() == 0


# ── progress feed ──────────────────────────────────────────────────────────────────────────────────
def store_for(database: Database) -> tuple[AnalysisStarter, PostgresOrchestrationStore, CreditLedger]:
    ledger = CreditLedger(database)
    store = PostgresOrchestrationStore(database, ledger.refund_run)

    class Quiet:
        async def start(self, message: Any) -> None:
            return None

    return AnalysisStarter(database, store, Quiet(), WorkflowRegistry.from_file(), ledger, 1), store, ledger


async def progress(api: Api, user: CurrentUser, case_id: Any) -> dict[str, Any]:
    r = await api.client.get(f"/api/v1/cases/{case_id}/progress", headers=api.h(user))
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


async def test_progress_comes_from_stored_events_at_real_stage_boundaries(
    strict: tuple[Api, Any], make_user: MakeUser, database: Database
) -> None:
    api, app = strict
    _, store, _ = store_for(app.state.database)
    user = await make_user()
    case_id = (await insert_case(app.state.database, user, with_document=True))["case"]
    assert await progress(api, user, case_id) == {
        "state": "not_started",
        "step": 0,
        "total_steps": 6,
        "percent_from_events": 0,
        "events": [],
    }
    wf = WorkflowRegistry.from_file().get("case_analysis")
    run, created = await store.create_run(
        user.user_id, case_id, "progress-run-001", wf.id, wf.stage_ids, wf.version
    )
    assert created
    first = await progress(api, user, case_id)
    assert (first["state"], first["stage_code"], first["step"], first["percent_from_events"]) == (
        "in_progress",
        "received",
        1,
        17,
    )
    assert [e["stage_code"] for e in first["events"]] == ["received"]
    # no time-based movement: asking again changes nothing
    assert await progress(api, user, case_id) == first
    # real boundaries, in order, with repeats and a parallel earlier stage that must not move it back
    seen = []
    for stage, status in [
        ("intake_safety", "done"),
        ("document_text", "running"),
        ("document_text", "done"),
        ("fact_extraction", "done"),
        ("case_structuring", "done"),
        ("routing", "done"),
        ("specialist_fanout", "running"),
        ("interim_assessment", "done"),
        ("specialist_collect", "done"),
        ("document_text", "done"),  # a resumed stage: nothing repeats
        ("interim_review", "done"),
        ("final_report", "running"),
    ]:
        await store.set_step(run, stage, status)
        body = await progress(api, user, case_id)
        seen.append((body["stage_code"], body["percent_from_events"]))
    codes = [c for c, _ in seen]
    assert codes == [
        "received",
        "history",
        "history",
        "history",
        "history",
        "review",
        "review",
        "review",
        "review",
        "review",
        "connect",
        "prepare",
    ]
    percents = [p for _, p in seen]
    assert percents == sorted(percents), "never moves backwards"
    body = await progress(api, user, case_id)
    assert [e["stage_code"] for e in body["events"]] == [
        "received",
        "history",
        "review",
        "connect",
        "prepare",
    ]
    assert [e["seq"] for e in body["events"]] == [1, 2, 3, 4, 5] and body["percent_from_events"] == 83
    await store.finish_run(run, "complete", None, [])
    done = await progress(api, user, case_id)
    assert (done["state"], done["stage_code"], done["step"], done["percent_from_events"]) == (
        "ready",
        "ready",
        6,
        100,
    )
    assert done["events"][-1]["stage_code"] == "ready"
    # the response carries exactly the contract's fields, and no internal stage name anywhere
    assert set(done) == {"state", "stage_code", "step", "total_steps", "percent_from_events", "events"}
    assert all(set(e) == {"seq", "stage_code", "at"} for e in done["events"])
    dump = json.dumps(done)
    for internal in (
        "specialist",
        "routing",
        "fanout",
        "interim",
        "document_text",
        "final_report",
        "case_structuring",
    ):
        assert internal not in dump


async def test_a_failed_run_reports_failed_and_keeps_where_it_stopped(
    strict: tuple[Api, Any], make_user: MakeUser
) -> None:
    api, app = strict
    _, store, _ = store_for(app.state.database)
    user = await make_user()
    case_id = (await insert_case(app.state.database, user, with_document=True))["case"]
    wf = WorkflowRegistry.from_file().get("case_analysis")
    run, _ = await store.create_run(
        user.user_id, case_id, "progress-run-002", wf.id, wf.stage_ids, wf.version
    )
    await store.set_step(run, "fact_extraction", "running")
    await store.set_step(
        run, "case_structuring", "skipped", note="cancelled"
    )  # a skipped stage is not progress
    await store.finish_run(run, "failed", {"code": "x", "title": "x", "body": "x"}, [])
    body = await progress(api, user, case_id)
    assert (body["state"], body["stage_code"], body["step"], body["percent_from_events"]) == (
        "failed",
        "failed",
        2,
        33,
    )
    assert [e["stage_code"] for e in body["events"]] == ["received", "history", "failed"]
    # nothing can follow a terminal event
    await store.set_step(run, "final_report", "running")
    assert [e["stage_code"] for e in (await progress(api, user, case_id))["events"]] == [
        "received",
        "history",
        "failed",
    ]


async def test_progress_shows_the_case_analysis_never_a_second_opinion_run(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, app = strict
    _, store, _ = store_for(app.state.database)
    user = await make_user()
    case_id = (await insert_case(app.state.database, user, with_document=True))["case"]
    reg = WorkflowRegistry.from_file()
    wf, other = reg.get("case_analysis"), reg.get("second_opinion")
    first, _ = await store.create_run(
        user.user_id, case_id, "progress-run-so1", wf.id, wf.stage_ids, wf.version
    )
    await store.finish_run(first, "complete", None, [])
    assert (await progress(api, user, case_id))["state"] == "ready"
    # a newer second-opinion run, still running: the case's progress must stay the finished analysis
    second, _ = await store.create_run(
        user.user_id, case_id, "progress-run-so2", other.id, other.stage_ids, other.version, first
    )
    await store.set_step(second, other.stage_ids[0], "running")
    body = await progress(api, user, case_id)
    assert body["state"] == "ready" and body["stage_code"] == "ready" and body["percent_from_events"] == 100
    # and when the second-opinion run fails, the analysis still reads as ready
    await store.finish_run(second, "failed", {"code": "x", "title": "x", "body": "x"}, [])
    assert (await progress(api, user, case_id))["state"] == "ready"
    # a case that only ever had a second-opinion run has not started its analysis
    other_case = (await insert_case(app.state.database, user, with_document=True))["case"]
    await store.create_run(
        user.user_id, other_case, "progress-run-so3", other.id, other.stage_ids, other.version
    )
    assert (await progress(api, user, other_case))["state"] == "not_started"


async def test_the_progress_feed_is_private_to_the_case_owner(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, app = strict
    _, store, _ = store_for(app.state.database)
    a, b = await make_user(), await make_user()
    case_id = (await insert_case(app.state.database, a, with_document=True))["case"]
    wf = WorkflowRegistry.from_file().get("case_analysis")
    await store.create_run(a.user_id, case_id, "progress-run-003", wf.id, wf.stage_ids, wf.version)
    assert (await api.client.get(f"/api/v1/cases/{case_id}/progress", headers=api.h(b))).status_code == 404
    # RLS: b reads none of a's events even directly
    async with app.state.database.user_session(b) as conn:
        from sqlalchemy import text

        assert (await conn.execute(text("select count(*) from public.analysis_events"))).scalar() == 0


# ── patient report ─────────────────────────────────────────────────────────────────────────────────
def stored_report(case_id: Any, run_id: Any, *, leak: bool = False) -> dict[str, Any]:
    def item(i: str, text: str, kind: str = "interpretation", **extra: Any) -> dict[str, Any]:
        base = (
            {"id": i, "text": text, "kind": kind, "evidence_ids": [i + "_e"]}
            if kind != "template"
            else {"text": text, "kind": "template", "evidence_ids": []}
        )
        return base | extra

    sections = []
    for n in range(1, 13):
        items: list[dict[str, Any]] = [item(f"n{n}", f"Section {n} line.")]
        sec: dict[str, Any] = {"number": n, "type": "bullets", "items": items}
        if n == 1:
            items.append(item("n1b", "Your records mention a fever.", flag="disagreement"))
            items.append(item("n1c", "A note.", "template"))
            if leak:
                items.append(item("n1d", "The specialist panel agreed that routing was fine."))
        if n == 7:
            sec["type"] = "specialists"
            items[0]["text"] = "Cardiology agent said something."
        if n == 9:
            sec["type"] = "questions"
            sec["question_audience"] = "current_doctor"
            items[:] = [
                item("q1", "Could you explain my results?"),
                item("qn", "No questions were generated.", "template"),
            ]
        if n == 10:
            sec["type"] = "questions"
            sec["question_audience"] = "second_opinion_doctor"
            items[:] = [item("q9", "Would you recommend another test?")]
        sections.append(sec)
    return {
        "schema_version": "report.v2",
        "id": f"rep_{run_id}",
        "case_id": str(case_id),
        "run_id": str(run_id),
        "generated_at": "2026-12-01T09:45:00Z",
        "sections": sections,
    }


async def seed_run(
    admin: Admin, user: CurrentUser, case_id: Any, *, report: bool = True, leak: bool = False
) -> uuid.UUID:
    run = (
        await admin(
            "insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version, status, finished_at)"
            " values (:u, :c, 'case_analysis', '1', 'complete', now()) returning id",
            {"u": user.user_id, "c": case_id},
        )
    )[0]["id"]
    if report:
        await admin(
            "insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key, schema_version, status, payload)"
            " values (:u, :c, :r, 'report', '-', 'report.v2', 'ok', cast(:p as jsonb))",
            {
                "u": user.user_id,
                "c": case_id,
                "r": run,
                "p": json.dumps(stored_report(case_id, run, leak=leak)),
            },
        )
    return run  # type: ignore[no-any-return]


async def test_the_patient_report_is_a_summary_and_two_question_lists_only(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, app = strict
    user = await make_user()
    case_id = (await insert_case(app.state.database, user))["case"]
    assert (await api.client.get(f"/api/v1/cases/{case_id}/report", headers=api.h(user))).status_code == 404
    run1 = await seed_run(admin, user, case_id, leak=True)
    body = (await api.client.get(f"/api/v1/cases/{case_id}/report", headers=api.h(user))).json()
    assert set(body) == {
        "snapshot_id",
        "version",
        "case_id",
        "generated_at",
        "summary",
        "questions_current_doctor",
        "questions_second_opinion",
        "partial",
    }
    assert body["version"] == 1 and body["snapshot_id"] == f"rep_{run1}"
    texts = [s["text"] for s in body["summary"]]
    assert texts == [
        "Section 1 line.",
        "Your records mention a fever.",
        "A note.",
    ]  # the leaking line is dropped
    assert body["summary"][1]["flag"] == "uncertain"  # the stored `disagreement` flag never leaves
    assert body["questions_current_doctor"] == [{"id": "q1", "text": "Could you explain my results?"}]
    assert body["questions_second_opinion"] == [{"id": "q9", "text": "Would you recommend another test?"}]
    dump = json.dumps(body).lower()
    assert "cardiology" not in dump and "specialist" not in dump and "panel" not in dump
    # a new analysis is a new version with its own snapshot; version 1 stays readable and unchanged
    run2 = await seed_run(admin, user, case_id)
    newest = (await api.client.get(f"/api/v1/cases/{case_id}/report", headers=api.h(user))).json()
    old = (await api.client.get(f"/api/v1/cases/{case_id}/report?version=1", headers=api.h(user))).json()
    assert newest["version"] == 2 and newest["snapshot_id"] == f"rep_{run2}"
    assert old == body
    assert (
        await api.client.get(f"/api/v1/cases/{case_id}/report?version=3", headers=api.h(user))
    ).status_code == 404


# ── the operator-only gate ─────────────────────────────────────────────────────────────────────────
OPERATOR_VIEWS = [
    "results/perspectives",
    "results/evidence",
    "results/cross-review",
    "results/synthesis",
    "results/report",
    "results/case-report",
    "results/trace/x1",
]


async def test_internal_views_are_operator_only_and_patients_get_a_plain_404(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, app = strict
    user = await make_user()
    case_id = (await insert_case(app.state.database, user))["case"]
    run = await seed_run(admin, user, case_id)
    urls = [f"/api/v1/cases/{case_id}/{v}" for v in OPERATOR_VIEWS] + [
        f"/api/v1/runs/{run}/perspectives",
        f"/api/v1/runs/{run}/report",
        f"/api/v1/runs/{run}/trace/x1",
        f"/api/v1/analysis/{run}",
        f"/api/v1/analysis/{run}/report",
        f"/api/v1/analysis/{run}/case-report",
    ]
    for url in urls:
        r = await api.client.get(url, headers=api.h(user))
        assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND", (url, r.text)
    # an administrator keeps every one of them (they get past the gate; what they find is the route's own business)
    operator = CurrentUser(uuid.UUID("00000000-0000-4000-8000-0000000000aa"))
    r = await api.client.get(f"/api/v1/analysis/{run}", headers=api.h(operator))
    assert (
        r.status_code == 404 and r.json()["error"]["code"] == "RUN_NOT_FOUND"
    )  # past the gate, not their run
    assert (
        await api.client.get(f"/api/v1/cases/{case_id}/results/perspectives", headers=api.h(operator))
    ).json()["error"]["code"] == "CASE_NOT_FOUND"
    # the patient's own surface stays open
    for ok in (
        f"/api/v1/cases/{case_id}/report",
        f"/api/v1/cases/{case_id}/progress",
        f"/api/v1/cases/{case_id}/results/timeline",
        f"/api/v1/cases/{case_id}",
    ):
        assert (await api.client.get(ok, headers=api.h(user))).status_code in (200, 404)
        assert (await api.client.get(ok, headers=api.h(user))).json().get("error", {}).get(
            "code"
        ) != "NOT_FOUND"


async def test_the_rollout_switch_reopens_the_old_views(
    strict: tuple[Api, Any], make_user: MakeUser, admin: Admin
) -> None:
    api, app = strict
    user = await make_user()
    case_id = (await insert_case(app.state.database, user))["case"]
    run = await seed_run(admin, user, case_id)
    app.state.settings.patient_internal_views = True
    r = await api.client.get(f"/api/v1/analysis/{run}/report", headers=api.h(user))
    assert r.status_code == 200 and len(r.json()["sections"]) == 12


# ── follow-ups: 20 per analysis ────────────────────────────────────────────────────────────────────
@pytest.fixture
def legacy(_legacy_api: Api) -> Api:  # the default-settings app of the older suites
    return _legacy_api


async def finish_runs(admin: Admin, case_id: Any) -> None:
    """The rig seeds a run row; a real analysis the person can ask about is a finished one."""
    await admin(
        "update public.workflow_runs set status = 'complete', finished_at = now()"
        " where case_id = :c and status = 'queued'",
        {"c": case_id},
    )


async def test_twenty_follow_ups_per_analysis_then_the_limit_reply(
    legacy: Api, admin: Admin, make_user: MakeUser, database: Database
) -> None:
    api = legacy
    rig = make_rig(api, admin)  # the product limit, 20
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    await finish_runs(admin, case["id"])
    ledger = CreditLedger(database)
    credits_before = await ledger.balance(user.user_id)
    for i in range(20):
        r = await rig.post(user, case["id"], f"How long have I had a fever? ({i})")
        assert r.status_code == 200 and kinds(r.json()) == ["question", "answer"], r.text
        assert r.json()["remaining"] == 19 - i
    over = (await rig.post(user, case["id"], "And one more question?")).json()
    assert kinds(over) == ["question", "limit"] and over["remaining"] == 0 and over["limit"] == 20
    again = (await rig.post(user, case["id"], "Please, one more?")).json()
    assert kinds(again) == ["question", "limit"] and again["remaining"] == 0
    assert (await admin("select used from public.case_chat_allowance where case_id = :c", {"c": case["id"]}))[
        0
    ]["used"] == 20
    assert len(rig.provider.requests) == 20  # the 21st and 22nd never reached the model
    assert await ledger.balance(user.user_id) == credits_before  # follow-ups never cost a credit


async def test_reopening_never_resets_the_counter_and_a_new_analysis_starts_a_fresh_one(
    legacy: Api, admin: Admin, make_user: MakeUser
) -> None:
    api = legacy
    rig = make_rig(api, admin, limit=3)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    await finish_runs(admin, case["id"])
    for _ in range(3):
        assert (await rig.post(user, case["id"], "How long have I had a fever?")).status_code == 200
    # "reopen": a brand-new service instance and a fresh read of the history
    rig = make_rig(api, admin, limit=3)
    history = (await rig.get(user, case["id"])).json()
    assert history["remaining"] == 0 and len([m for m in history["messages"] if m["kind"] == "question"]) == 3
    assert kinds((await rig.post(user, case["id"], "Anything else?")).json())[-1] == "limit"
    # a new analysis (re-analysis after adding records) is a new run with its own counter; the old one keeps its own
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    await finish_runs(admin, case["id"])
    fresh = (await rig.get(user, case["id"])).json()
    assert (
        fresh["remaining"] == 3 and len(fresh["messages"]) > 3
    )  # the conversation continues, the allowance is new
    ok = (await rig.post(user, case["id"], "How long have I had a fever?")).json()
    assert kinds(ok) == ["question", "answer"] and ok["remaining"] == 2
    rows = await admin(
        "select run_id, used from public.case_chat_allowance where case_id = :c order by created_at",
        {"c": case["id"]},
    )
    assert [r["used"] for r in rows] == [3, 1]


async def test_many_questions_at_once_cannot_beat_the_limit(
    legacy: Api, admin: Admin, make_user: MakeUser
) -> None:
    """Only one answer per case is produced at a time (the others are refused with 409, nothing stored or counted), and
    nothing that is answered can go past the limit."""
    api = legacy
    rig = make_rig(api, admin, limit=4, responder=lambda r: reply())
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    await finish_runs(admin, case["id"])
    results = await asyncio.gather(
        *(rig.post(user, case["id"], f"How long have I had a fever? {i}") for i in range(10))
    )
    assert {r.status_code for r in results} <= {200, 409}
    answered = [r for r in results if r.status_code == 200 and kinds(r.json())[-1] == "answer"]
    assert 1 <= len(answered) <= 4
    assert len(rig.provider.requests) == len(answered)  # every model call produced one counted answer
    used = (await admin("select used from public.case_chat_allowance where case_id = :c", {"c": case["id"]}))[
        0
    ]["used"]
    assert used == len(answered)
    # a refused ask stored nothing
    assert len(
        [m for m in (await rig.get(user, case["id"])).json()["messages"] if m["kind"] == "question"]
    ) == len(answered)


async def test_the_database_take_alone_cannot_be_beaten_by_concurrent_callers(
    legacy: Api, admin: Admin, make_user: MakeUser, database: Database
) -> None:
    """The in-process guard is only the first line: the counter function under the case lock is the one that is never
    beaten, even by callers that skip the guard (another backend process, or a direct call)."""
    from sqlalchemy import text

    api = legacy
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    await finish_runs(admin, case["id"])
    run = (await admin("select id from public.workflow_runs where case_id = :c", {"c": case["id"]}))[0]["id"]

    async def take(limit: int) -> int:
        async with database.user_session(user) as conn:
            return int(
                (
                    await conn.execute(
                        text("select public.chat_allowance_take(:c, cast(:r as uuid), :n)"),
                        {"c": case["id"], "r": run, "n": limit},
                    )
                ).scalar_one()
            )

    got = await asyncio.gather(*(take(4) for _ in range(12)))
    assert sorted(g for g in got if g > 0) == [1, 2, 3, 4] and got.count(-1) == 8
    # a caller cannot lift the limit above the product's 20, however large the number it passes
    rest = [await take(10**6) for _ in range(17)]  # 5 .. 20, then refused: the database's own cap
    assert rest[:16] == list(range(5, 21)) and rest[16] == -1
    # nor can it name an analysis that is not the case's own to get a fresh allowance
    async with database.user_session(user) as conn:
        with pytest.raises(Exception, match="no such analysis"):
            await conn.execute(
                text("select public.chat_allowance_take(:c, gen_random_uuid(), 20)"), {"c": case["id"]}
            )


# ── credits ────────────────────────────────────────────────────────────────────────────────────────
async def test_a_retry_after_a_failure_charges_once_and_the_failure_is_refunded_once(
    database: Database, make_user: MakeUser
) -> None:
    starter, store, ledger = store_for(database)
    user = await make_user()
    case_id = (await insert_case(database, user, with_document=True))["case"]
    start = await ledger.balance(user.user_id)
    run1, created = await starter.start(user, case_id, "retry-key-000001")
    assert created and await ledger.balance(user.user_id) == start - 1  # one credit per accepted analysis
    again, created_again = await starter.start(user, case_id, "retry-key-000001")
    assert again == run1 and not created_again and await ledger.balance(user.user_id) == start - 1
    fail = {"code": "x", "title": "x", "body": "x"}
    await asyncio.gather(*(store.finish_run(run1, "failed", fail, []) for _ in range(3)))
    assert await ledger.balance(user.user_id) == start  # returned, once
    run2, _ = await starter.start(user, case_id, "retry-key-000002")  # the retry
    assert run2 != run1 and await ledger.balance(user.user_id) == start - 1  # charged once
    await store.finish_run(run2, "complete", None, [])
    assert await ledger.balance(user.user_id) == start - 1
