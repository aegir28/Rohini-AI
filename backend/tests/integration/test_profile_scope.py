"""Server-enforced active-profile scoping (docs/v2/api-contract.md section 3a), against the real database.

Account A holds two profiles (P1 = the owner's own entry, P2 = "Papa"); account B holds its own. Every patient
route that touches a case answers the SAME 404 for a case of another profile of the same account as for a case that
does not exist; the profile itself is validated from the `X-Profile-Id` header on every call."""

import uuid
from typing import Any

import pytest

from app.auth.dependencies import CurrentUser
from tests.integration.conftest import Admin
from tests.integration.test_cases_and_documents import NEW_CASE, Api, MakeUser
from tests.integration.test_family_people import add, person
from tests.integration.test_v2_foundation import ProfileApi, accept, strict  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
PH = "X-Profile-Id"


def hp(api: Api, user: CurrentUser, profile: str | None) -> dict[str, str]:
    """Headers acting as `profile` (None: send no profile header at all)."""
    return api.h(user) | ({PH: profile} if profile else {"X-Test-No-Profile": "1"})


async def self_id(api: Api, user: CurrentUser) -> str:
    r = await api.client.get("/api/v1/people", headers=api.h(user))
    return str(next(p["id"] for p in r.json()["people"] if p["is_self"]))


async def new_case(api: Api, user: CurrentUser, profile: str, **over: Any) -> dict[str, Any]:
    r = await api.client.post("/api/v1/cases", json=NEW_CASE | over, headers=hp(api, user, profile))
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


class World:
    def __init__(self, api: ProfileApi, a: CurrentUser, b: CurrentUser) -> None:
        self.api, self.a, self.b = api, a, b
        self.p1 = self.p2 = self.q1 = ""
        self.case1: dict[str, Any] = {}
        self.case2: dict[str, Any] = {}


@pytest.fixture
async def world(strict: tuple[Api, Any], make_user: MakeUser) -> World:  # noqa: F811
    api, _ = strict
    assert isinstance(api, ProfileApi)
    a, b = await make_user(), await make_user()
    for u in (a, b):
        await accept(api, u)
    w = World(api, a, b)
    w.p1 = await self_id(api, a)
    w.p2 = (await add(api, a, person("Papa"))).json()["id"]
    w.q1 = await self_id(api, b)
    w.case1 = await new_case(api, a, w.p1)
    w.case2 = await new_case(api, a, w.p2)
    return w


async def test_a_case_is_bound_to_the_active_profile_and_the_list_is_filtered(world: World) -> None:
    w, api = world, world.api
    assert w.case1["person_id"] == w.p1 and w.case1["person_relation"] == "self"
    assert w.case2["person_id"] == w.p2  # no person_id in the body: the active profile is used
    for profile, mine, other in ((w.p1, w.case1, w.case2), (w.p2, w.case2, w.case1)):
        listed = (await api.client.get("/api/v1/cases", headers=hp(api, w.a, profile))).json()
        assert [c["id"] for c in listed] == [mine["id"]], "the list defaults to the active profile"
        assert other["id"] not in {c["id"] for c in listed}
    # `person_id` may only repeat the active profile
    same_r = await api.client.get(f"/api/v1/cases?person_id={w.p2}", headers=hp(api, w.a, w.p2))
    assert same_r.status_code == 200 and [c["id"] for c in same_r.json()] == [w.case2["id"]]
    other_r = await api.client.get(f"/api/v1/cases?person_id={w.p2}", headers=hp(api, w.a, w.p1))
    assert other_r.status_code == 400 and other_r.json()["error"]["code"] == "PROFILE_MISMATCH"


async def test_acting_as_one_profile_cannot_create_a_case_for_another(world: World) -> None:
    w, api = world, world.api
    r = await api.client.post(
        "/api/v1/cases", json=NEW_CASE | {"person_id": w.p2}, headers=hp(api, w.a, w.p1)
    )
    assert r.status_code == 400 and r.json()["error"]["code"] == "PROFILE_MISMATCH"
    r = await api.client.post(
        "/api/v1/cases", json=NEW_CASE | {"person_id": w.q1}, headers=hp(api, w.a, w.p1)
    )  # another account's profile in the body: still a mismatch, never a lookup
    assert r.status_code == 400 and w.q1 not in r.text
    assert len((await api.client.get("/api/v1/cases", headers=hp(api, w.a, w.p2))).json()) == 1


async def test_a_case_of_another_profile_is_the_same_404_on_every_patient_route(world: World) -> None:
    w, api = world, world.api
    case2, ghost = w.case2["id"], str(uuid.uuid4())
    calls = [
        ("GET", "", None),
        ("PATCH", "", {"title": "renamed"}),
        ("PUT", "/concern", {"concern": "changed"}),
        ("PUT", "/report-language", {"report_language": "hi"}),
        ("GET", "/progress", None),
        ("GET", "/report", None),
        ("GET", "/report-versions", None),
        ("GET", "/chat", None),
        ("POST", "/chat", {"message": "hello"}),
        ("GET", "/documents", None),
        (
            "POST",
            "/documents/upload-url",
            {"name": "a.pdf", "type": "lab", "mime_type": "application/pdf", "size_bytes": 10},
        ),
        ("POST", "/analysis", None),
        ("POST", "/reanalysis", {"mode": "auto"}),
        ("POST", "/second-opinions", None),
        ("GET", "/second-opinion", None),
        ("GET", "/results/timeline", None),
        ("GET", "/results/questions", None),
        ("GET", "/share-links", None),
        ("POST", "/share-links", {"run_id": str(uuid.uuid4())}),
        ("GET", "/evidence", None),
        ("DELETE", "", None),
    ]
    for method, suffix, body in calls:
        extra = (
            {"Idempotency-Key": "scope-key-0001"} if suffix.endswith(("analysis", "second-opinions")) else {}
        )
        headers = hp(api, w.a, w.p1) | extra
        real = await api.client.request(method, f"/api/v1/cases/{case2}{suffix}", json=body, headers=headers)
        none = await api.client.request(method, f"/api/v1/cases/{ghost}{suffix}", json=body, headers=headers)
        assert real.status_code == 404, (method, suffix, real.status_code, real.text)
        assert real.status_code == none.status_code
        assert real.json()["error"]["code"] == none.json()["error"]["code"], (method, suffix)
        assert real.json()["error"]["message"] == none.json()["error"]["message"], (method, suffix)
    # nothing changed behind those refusals, and the right profile still sees its case
    mine = await api.client.get(f"/api/v1/cases/{case2}", headers=hp(api, w.a, w.p2))
    assert mine.status_code == 200 and mine.json()["title"] == w.case2["title"]
    assert (
        await api.client.get(f"/api/v1/cases/{case2}/progress", headers=hp(api, w.a, w.p2))
    ).status_code == 200
    assert (
        await api.client.get(f"/api/v1/cases/{case2}/chat", headers=hp(api, w.a, w.p2))
    ).status_code == 200
    assert (
        await api.client.get(f"/api/v1/cases/{w.case1['id']}", headers=hp(api, w.a, w.p2))
    ).status_code == 404


async def test_run_scoped_patient_routes_follow_the_case_profile(world: World, admin: Admin) -> None:
    w, api = world, world.api
    run = uuid.uuid4()
    await admin(
        "insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status)"
        " values (:r, :o, :c, 'case_analysis', 1, 'complete')",
        {"r": run, "o": w.a.user_id, "c": uuid.UUID(w.case2["id"])},
    )
    for method, suffix in (("GET", "/what-changed"), ("POST", "/cancel"), ("POST", "/resume")):
        wrong = await api.client.request(
            method, f"/api/v1/analysis/{run}{suffix}", headers=hp(api, w.a, w.p1)
        )
        assert wrong.status_code == 404 and wrong.json()["error"]["code"] == "RUN_NOT_FOUND", suffix
    assert (
        await api.client.get(f"/api/v1/runs/{run}/questions", headers=hp(api, w.a, w.p1))
    ).status_code == 404
    right = await api.client.get(f"/api/v1/analysis/{run}/what-changed", headers=hp(api, w.a, w.p2))
    assert (
        right.status_code != 400 and right.json()["error"]["code"] == "RUN_NOT_FOUND"
    )  # past the scope, route's own 404


async def test_a_profile_of_another_account_or_a_removed_or_unknown_one_is_one_403(world: World) -> None:
    w, api = world, world.api
    bodies = []
    for profile in (w.q1, str(uuid.uuid4())):  # account B's profile, one that never existed
        for method, url in (("GET", "/api/v1/cases"), ("GET", f"/api/v1/cases/{w.case1['id']}/progress")):
            r = await api.client.request(method, url, headers=hp(api, w.a, profile))
            assert r.status_code == 403 and r.json()["error"]["code"] == "PROFILE_NOT_ALLOWED"
            assert w.q1 not in r.text or profile == w.q1  # never echoes an id it was not given
            bodies.append(r.json()["error"]["message"])
    assert len(set(bodies)) == 1
    # a removed profile cannot be used any more
    assert (await api.client.delete(f"/api/v1/people/{w.p2}", headers=api.h(w.a))).status_code in (200, 204)
    gone = await api.client.get("/api/v1/cases", headers=hp(api, w.a, w.p2))
    assert gone.status_code == 403 and gone.json()["error"]["code"] == "PROFILE_NOT_ALLOWED"
    # and account B cannot reach account A's case even acting as its own profile
    assert (
        await api.client.get(f"/api/v1/cases/{w.case1['id']}", headers=hp(api, w.b, w.q1))
    ).status_code == 404


async def test_a_missing_or_garbage_header_is_a_clear_400_and_account_routes_need_none(world: World) -> None:
    w, api = world, world.api
    for url in ("/api/v1/cases", f"/api/v1/cases/{w.case1['id']}", f"/api/v1/cases/{w.case1['id']}/progress"):
        for profile in (None, "not-a-uuid", "   "):
            headers = api.h(w.a) | ({PH: profile} if profile else {"X-Test-No-Profile": "1"})
            r = await api.client.get(url, headers=headers)
            assert r.status_code == 400 and r.json()["error"]["code"] == "PROFILE_REQUIRED", (url, profile)
    created = await api.client.post("/api/v1/cases", json=NEW_CASE, headers=hp(api, w.a, None))
    assert created.status_code == 400 and created.json()["error"]["code"] == "PROFILE_REQUIRED"
    # account-level routes are not profile-scoped
    for url in ("/api/v1/consent/status", "/api/v1/people", "/api/v1/credits", "/api/v1/onboarding/tutorial"):
        r = await api.client.get(url, headers=hp(api, w.a, None))
        assert r.status_code == 200, (url, r.text)


async def test_the_urgent_help_screen_still_comes_before_the_profile_check(world: World) -> None:
    w, api = world, world.api
    r = await api.client.post(
        "/api/v1/cases",
        json=NEW_CASE | {"concern": "I have chest pain right now"},
        headers=hp(api, w.a, None),
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "URGENT_HELP_NEEDED"


async def test_operator_routes_are_not_profile_scoped(world: World, strict: tuple[Api, Any]) -> None:  # noqa: F811
    w, api = world, world.api
    _, app = strict
    app.state.settings.admin_roles[w.a.user_id] = "viewer"
    # no profile header at all, and a header for the wrong profile: neither is a profile error on an operator view
    for profile in (None, w.p1):
        r = await api.client.get(
            f"/api/v1/cases/{w.case2['id']}/results/perspectives", headers=hp(api, w.a, profile)
        )
        assert r.json().get("error", {}).get("code") not in ("PROFILE_REQUIRED", "PROFILE_NOT_ALLOWED"), (
            r.text
        )
    # while the patient view of the very same case is scoped
    assert (
        await api.client.get(f"/api/v1/cases/{w.case2['id']}/report", headers=hp(api, w.a, w.p1))
    ).status_code == 404


async def test_the_bridge_without_a_header_keeps_old_clients_working_but_a_sent_header_is_validated(
    world: World,
    strict: tuple[Api, Any],  # noqa: F811
) -> None:
    w, api = world, world.api
    _, app = strict
    app.state.settings.patient_internal_views = True
    listed = (await api.client.get("/api/v1/cases", headers=hp(api, w.a, None))).json()
    assert {c["id"] for c in listed} == {
        w.case1["id"],
        w.case2["id"],
    }  # no header: no scoping (pre-2.0 behaviour)
    assert (
        await api.client.get(f"/api/v1/cases/{w.case2['id']}", headers=hp(api, w.a, None))
    ).status_code == 200
    # a header that IS sent is enforced, bridge or not
    assert (
        await api.client.get(f"/api/v1/cases/{w.case2['id']}", headers=hp(api, w.a, w.p1))
    ).status_code == 404
    bad = await api.client.get("/api/v1/cases", headers=hp(api, w.a, w.q1))
    assert bad.status_code == 403 and bad.json()["error"]["code"] == "PROFILE_NOT_ALLOWED"


async def test_the_failure_message_is_fixed_generic_text_in_the_cases_language(
    world: World, admin: Admin
) -> None:
    w, api = world, world.api
    run = uuid.uuid4()
    await admin(
        "insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status, failure)"
        " values (:r, :o, :c, 'case_analysis', 1, 'failed', cast(:f as jsonb))",
        {
            "r": run,
            "o": w.a.user_id,
            "c": uuid.UUID(w.case1["id"]),
            "f": '{"code": "provider_timeout", "title": "vertex 503 specialist cardiology", "body": "stack trace"}',
        },
    )
    en = (await api.client.get(f"/api/v1/cases/{w.case1['id']}/progress", headers=hp(api, w.a, w.p1))).json()
    assert en["state"] == "failed"
    assert en["failure_message"] == (
        "We couldn't finish your report this time. Your information is saved and your report credit has "
        "been returned. You can try again."
    )
    assert not any(x in str(en).lower() for x in ("vertex", "specialist", "provider", "timeout", "trace"))
    await api.client.put(
        f"/api/v1/cases/{w.case1['id']}/report-language",
        json={"report_language": "hi"},
        headers=hp(api, w.a, w.p1),
    )
    hi = (await api.client.get(f"/api/v1/cases/{w.case1['id']}/progress", headers=hp(api, w.a, w.p1))).json()
    assert hi["failure_message"].startswith("इस बार हम आपकी रिपोर्ट पूरी नहीं कर सके")
    # a case that has not failed carries no such field
    ok = (await api.client.get(f"/api/v1/cases/{w.case2['id']}/progress", headers=hp(api, w.a, w.p2))).json()
    assert ok["state"] == "not_started" and "failure_message" not in ok
