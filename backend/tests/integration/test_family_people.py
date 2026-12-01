# ruff: noqa: F811
"""Family members on real Postgres: owner-only people, consent, the cap, idempotency, soft delete, and a case whose
demographic snapshot comes from the SELECTED person (never from the account owner or the client's numbers)."""

from typing import Any

import pytest

from tests.integration.test_cases_and_documents import Api, MakeUser, api  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
CONSENT = {"accepted": True, "version": "family-v1"}


def person(name: str = "Papa", **over: Any) -> dict[str, Any]:
    return {
        "display_name": name,
        "relation": "parent",
        "sex": "M",
        "age_years": 71,
        "consent": CONSENT,
    } | over


async def add(api: Api, user: Any, body: dict[str, Any], key: str | None = None) -> Any:
    headers = api.h(user) | ({"Idempotency-Key": key} if key else {})
    return await api.client.post("/api/v1/people", json=body, headers=headers)


async def test_a_new_account_has_its_own_entry_and_no_one_else(api: Api, make_user: MakeUser) -> None:
    user = await make_user()
    r = await api.client.get("/api/v1/people", headers=api.h(user))
    assert r.status_code == 200, r.text
    body = r.json()
    assert [p["relation"] for p in body["people"]] == ["self"] and body["people"][0]["is_self"] is True
    assert (body["max_others"], body["slots_left"]) == (4, 4)


async def test_adding_someone_needs_the_tick_and_stores_its_version_and_time(
    api: Api, make_user: MakeUser
) -> None:
    user = await make_user()
    no_tick = person() | {"consent": {"accepted": False, "version": "family-v1"}}
    assert (await add(api, user, no_tick)).status_code == 422
    assert (await add(api, user, {k: v for k, v in person().items() if k != "consent"})).status_code == 422
    adult = await add(api, user, person())
    assert adult.status_code == 201, adult.text
    assert adult.json()["consent_basis"] == "permission" and adult.json()["consented_at"]
    child = await add(api, user, person("Chhotu", relation="child", age_years=6))
    assert child.json()["consent_basis"] == "guardian"  # a minor is added by a parent or guardian


async def test_the_date_of_birth_or_an_age_is_needed_but_not_both(api: Api, make_user: MakeUser) -> None:
    user = await make_user()
    both = person() | {"date_of_birth": "1950-01-01"}
    assert (await add(api, user, both)).status_code == 422
    neither = {k: v for k, v in person().items() if k != "age_years"}
    assert (await add(api, user, neither)).status_code == 422
    dob = {k: v for k, v in person().items() if k != "age_years"} | {"date_of_birth": "1950-06-15"}
    assert (await add(api, user, dob)).status_code == 201
    future = {k: v for k, v in person().items() if k != "age_years"} | {"date_of_birth": "2999-01-01"}
    assert (await add(api, user, future)).status_code == 422


async def test_at_most_the_configured_number_of_people_can_be_added(api: Api, make_user: MakeUser) -> None:
    user = await make_user()
    for i in range(4):
        assert (await add(api, user, person(f"Person {i}", relation="other"))).status_code == 201
    over = await add(api, user, person("One too many", relation="other"))
    assert over.status_code == 409 and over.json()["error"]["code"] == "PERSON_LIMIT_REACHED"
    listed = (await api.client.get("/api/v1/people", headers=api.h(user))).json()
    assert len(listed["people"]) == 5 and listed["slots_left"] == 0
    # Removing one frees the place.
    gone = next(p for p in listed["people"] if p["display_name"] == "Person 0")
    assert (await api.client.delete(f"/api/v1/people/{gone['id']}", headers=api.h(user))).status_code == 204
    assert (await add(api, user, person("Now fits", relation="other"))).status_code == 201


async def test_the_same_request_twice_adds_one_person(api: Api, make_user: MakeUser) -> None:
    user = await make_user()
    first = await add(api, user, person(), key="family-add-0001")
    second = await add(api, user, person(), key="family-add-0001")
    assert first.status_code == second.status_code == 201 and first.json()["id"] == second.json()["id"]
    assert len((await api.client.get("/api/v1/people", headers=api.h(user))).json()["people"]) == 2


async def test_edit_and_soft_delete_keep_the_earlier_cases(api: Api, make_user: MakeUser) -> None:
    user = await make_user()
    papa = (await add(api, user, person())).json()
    case = await api.create_case(user, person_id=papa["id"])
    edit = await api.client.patch(
        f"/api/v1/people/{papa['id']}", json={"display_name": "Papa ji"}, headers=api.h(user)
    )
    assert edit.status_code == 200 and edit.json()["display_name"] == "Papa ji"
    assert (
        await api.client.patch(f"/api/v1/people/{papa['id']}", json={}, headers=api.h(user))
    ).status_code == 422
    assert (await api.client.delete(f"/api/v1/people/{papa['id']}", headers=api.h(user))).status_code == 204
    assert (await api.client.delete(f"/api/v1/people/{papa['id']}", headers=api.h(user))).status_code == 204
    names = [
        p["display_name"]
        for p in (await api.client.get("/api/v1/people", headers=api.h(user))).json()["people"]
    ]
    assert "Papa ji" not in names
    still = await api.client.get(f"/api/v1/cases/{case['id']}", headers=api.h(user))
    assert still.status_code == 200 and still.json()["person_name"] == "Papa ji"
    # A removed person cannot start a new case, and the owner's own entry cannot be removed.
    assert (
        await api.client.post("/api/v1/cases", json={**_new(), "person_id": papa["id"]}, headers=api.h(user))
    ).status_code == 404
    me = (await api.client.get("/api/v1/people", headers=api.h(user))).json()["people"][0]
    assert (await api.client.delete(f"/api/v1/people/{me['id']}", headers=api.h(user))).status_code == 422


def _new() -> dict[str, Any]:
    from tests.integration.test_cases_and_documents import NEW_CASE

    return dict(NEW_CASE)


async def test_the_snapshot_comes_from_the_selected_person(api: Api, make_user: MakeUser) -> None:
    user = await make_user()
    # The account owner's own saved profile: a 30-year-old woman.
    await api.client.put(
        "/api/v1/me/patient-profile",
        json={"patient_age_years": 30, "patient_sex": "F", "patient_age_group": "adult"},
        headers=api.h(user),
    )
    papa = (await add(api, user, person("Papa", sex="M", age_years=71))).json()
    baby = (await add(api, user, person("Baby", relation="child", sex="F", age_years=0, age_months=7))).json()
    # The client sends the OWNER's numbers; the server must use the person's.
    case = await api.create_case(user, person_id=papa["id"], age_years=30, sex="F")
    assert (case["age_years"], case["sex"], case["age_group"]) == (71, "M", "older_adult")
    assert case["person_name"] == "Papa" and case["person_relation"] == "parent"
    infant = await api.create_case(user, person_id=baby["id"], age_years=30, sex="M")
    assert (infant["age_years"], infant["age_months"], infant["age_group"], infant["sex"]) == (
        0,
        7,
        "infant",
        "F",
    )
    # Editing the person afterwards never changes an existing case (the snapshot is frozen).
    await api.client.patch(f"/api/v1/people/{papa['id']}", json={"age_years": 80}, headers=api.h(user))
    after = (await api.client.get(f"/api/v1/cases/{case['id']}", headers=api.h(user))).json()
    assert after["age_years"] == 71


async def test_pregnancy_status_is_part_of_the_snapshot_and_only_for_women(
    api: Api, make_user: MakeUser
) -> None:
    user = await make_user()
    maa = (
        await add(
            api, user, person("Maa", sex="F", age_years=28, relation="spouse", pregnancy_status="pregnant")
        )
    ).json()
    case = await api.create_case(user, person_id=maa["id"])
    assert case["pregnancy_status"] == "pregnant"
    man = person("Bhai", sex="M", relation="sibling", pregnancy_status="pregnant")
    assert (await add(api, user, man)).status_code == 422


async def test_cases_can_be_listed_per_person_and_old_style_cases_link_to_the_owner(
    api: Api, make_user: MakeUser
) -> None:
    user = await make_user()
    papa = (await add(api, user, person())).json()
    mine = await api.create_case(user)  # the old way: no person_id
    his = await api.create_case(user, person_id=papa["id"])
    me = (await api.client.get("/api/v1/people", headers=api.h(user))).json()["people"][0]
    assert mine["person_id"] == me["id"] and mine["age_years"] == 52  # the client's values, as before
    only_papa = (await api.client.get(f"/api/v1/cases?person_id={papa['id']}", headers=api.h(user))).json()
    assert [c["id"] for c in only_papa] == [his["id"]]
    everyone = (await api.client.get("/api/v1/cases", headers=api.h(user))).json()
    assert {c["id"] for c in everyone} == {mine["id"], his["id"]}


async def test_another_account_cannot_see_use_or_change_a_person(api: Api, make_user: MakeUser) -> None:
    owner, stranger = await make_user(), await make_user()
    papa = (await add(api, owner, person())).json()
    assert papa["id"] not in [
        p["id"] for p in (await api.client.get("/api/v1/people", headers=api.h(stranger))).json()["people"]
    ]
    assert (
        await api.client.patch(
            f"/api/v1/people/{papa['id']}", json={"display_name": "Mine now"}, headers=api.h(stranger)
        )
    ).status_code == 404
    assert (
        await api.client.delete(f"/api/v1/people/{papa['id']}", headers=api.h(stranger))
    ).status_code == 404
    stolen = await api.client.post(
        "/api/v1/cases", json={**_new(), "person_id": papa["id"]}, headers=api.h(stranger)
    )
    assert stolen.status_code == 404
    assert (await api.client.get("/api/v1/people")).status_code == 401


async def test_one_persons_cases_never_show_another_persons_data(api: Api, make_user: MakeUser) -> None:
    user = await make_user()
    papa = (await add(api, user, person())).json()
    his = await api.create_case(user, person_id=papa["id"], concern="Papa's knee pain")
    mine = await api.create_case(user, concern="My thyroid test")
    up = await api.upload(user, his["id"], b"%PDF-1.4 papa")  # a document in Papa's case only
    assert up.status_code in (200, 201, 400, 422)
    docs_mine = (await api.client.get(f"/api/v1/cases/{mine['id']}/documents", headers=api.h(user))).json()
    assert docs_mine == []
    only_mine = (
        await api.client.get(
            f"/api/v1/cases?person_id={(await api.client.get('/api/v1/people', headers=api.h(user))).json()['people'][0]['id']}",
            headers=api.h(user),
        )
    ).json()
    assert [c["id"] for c in only_mine] == [mine["id"]] and "knee" not in str(only_mine)


async def test_a_case_made_before_family_members_still_opens(
    api: Api, make_user: MakeUser, admin: Any
) -> None:
    """2.0: no case can be without a profile any more (cases.person_id is NOT NULL, migration 20261201000001). The
    earlier "case without a person" state is gone: the migration moved such cases to their owner's own profile, and a
    new row is bound by default. The case still opens and lists, and is linked to its owner's own profile."""
    user = await make_user()
    case = await api.create_case(user)
    with pytest.raises(Exception, match=r"null value in column|not-null|violates"):
        await admin("alter table public.cases disable trigger cases_person_fixed")
        try:
            await admin("update public.cases set person_id = null where id = :c", {"c": case["id"]})
        finally:
            await admin("alter table public.cases enable trigger cases_person_fixed")
    opened = await api.client.get(f"/api/v1/cases/{case['id']}", headers=api.h(user))
    assert opened.status_code == 200 and opened.json()["person_relation"] == "self"
    assert case["id"] in [
        c["id"] for c in (await api.client.get("/api/v1/cases", headers=api.h(user))).json()
    ]


async def test_the_pipeline_learns_only_whether_the_case_is_for_someone_else(
    api: Api, make_user: MakeUser, database: Any, admin: Any
) -> None:
    """A case for a family member carries a yes/no flag the pipeline (system role) can read. The relation, the name and
    people itself stay out of reach of that role, and the flag cannot be changed after the case is created."""
    from app.orchestration.store import PostgresOrchestrationStore

    user = await make_user()
    papa = (await add(api, user, person())).json()
    mine = await api.create_case(user)
    his = await api.create_case(user, person_id=papa["id"])
    rows = await admin(
        "select id, for_someone_else from public.cases where owner_user_id = :o", {"o": user.user_id}
    )
    flag = {str(r["id"]): r["for_someone_else"] for r in rows}
    assert flag[mine["id"]] is False and flag[his["id"]] is True

    store = PostgresOrchestrationStore(database)
    import uuid

    seen = {}
    for label, case in (("mine", mine), ("his", his)):
        run_id, _ = await store.create_run(
            user.user_id, uuid.UUID(case["id"]), f"key-flag-{label}", "case_analysis", ["only_stage"]
        )
        inputs = await store.load_case_inputs(run_id)
        assert inputs is not None
        seen[label] = inputs.person_relation
    assert seen == {"mine": None, "his": "other"}  # a flag only: never "parent"

    with pytest.raises(Exception, match="immutable"):  # the flag cannot be flipped afterwards, by anyone
        await admin(
            "update public.cases set for_someone_else = not for_someone_else where id = :c",
            {"c": uuid.UUID(his["id"])},
        )
