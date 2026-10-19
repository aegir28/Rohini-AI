# ruff: noqa: F811
"""The demographic snapshot of a case: stored with the case, exact, frozen, and independent of later profile edits."""

import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.database import Database
from tests.integration.test_cases_and_documents import Api, MakeUser, api  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_the_snapshot_is_stored_with_the_case_and_derived_when_the_group_is_not_given(
    api: Api, make_user: MakeUser
) -> None:
    user = await make_user()
    infant = await api.create_case(user, age_years=0, age_months=7, age_group="infant", sex="F")
    assert (infant["age_years"], infant["age_months"], infant["age_group"], infant["sex"]) == (
        0,
        7,
        "infant",
        "F",
    )
    adult = await api.create_case(user, age_years=41, sex="M")
    assert adult["age_group"] == "adult" and "age_months" not in adult
    older = await api.create_case(user, age_years=71, sex="F")
    assert older["age_group"] == "older_adult"
    got = await api.client.get(f"/api/v1/cases/{infant['id']}", headers=api.h(user))
    assert got.json()["age_months"] == 7


async def test_editing_the_saved_profile_never_changes_an_existing_case(
    api: Api, make_user: MakeUser
) -> None:
    user = await make_user()
    case = await api.create_case(user, age_years=30, sex="F")
    edit = await api.client.put(
        "/api/v1/me/patient-profile",
        json={"patient_age_years": 55, "patient_sex": "M", "patient_age_group": "adult"},
        headers=api.h(user),
    )
    assert edit.status_code == 200, edit.text
    after = (await api.client.get(f"/api/v1/cases/{case['id']}", headers=api.h(user))).json()
    assert (after["age_years"], after["sex"], after["age_group"]) == (30, "F", "adult")


async def test_the_database_refuses_to_change_a_snapshot(
    api: Api, make_user: MakeUser, app_database_url: Any, system_database_url: Any
) -> None:
    from app.db.database import create_engine

    user = await make_user()
    case = await api.create_case(user, age_years=30, sex="F")
    db = Database(create_engine(app_database_url), create_engine(system_database_url))
    try:
        async with db.user_session(user) as conn:
            patient = (
                await conn.execute(
                    text("select patient_id from public.cases where id = :c"), {"c": uuid.UUID(case["id"])}
                )
            ).scalar_one()
        with pytest.raises(DBAPIError):
            async with db.user_session(user) as conn:
                await conn.execute(
                    text("update public.patients set age_years = 31 where id = :p"), {"p": patient}
                )
    finally:
        await db.dispose()
