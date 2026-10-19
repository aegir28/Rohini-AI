"""A case named by Agent Jenny is renamed after its review (main problem + creation date); one the person named never is."""

from collections.abc import Callable, Coroutine
from typing import Any

import pytest

from app.auth.dependencies import CurrentUser
from app.db.database import Database
from app.orchestration.store import PostgresOrchestrationStore
from tests.integration.conftest import Admin, insert_case

pytestmark = pytest.mark.anyio
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


async def test_only_an_auto_title_is_replaced(database: Database, make_user: MakeUser, admin: Admin) -> None:
    store = PostgresOrchestrationStore(database)
    user = await make_user()
    case_id = (await insert_case(database, user))["case"]
    assert await store.set_auto_case_title(case_id, "Fever and cough")
    row = (
        await admin(
            "select title, title_source, to_char(created_at, 'FMDD Mon') as d from public.cases where id = :c",
            {"c": case_id},
        )
    )[0]
    assert row["title"] == f"Fever and cough ({row['d']})" and row["title_source"] == "auto"
    await admin(
        "update public.cases set title = 'My knee', title_source = 'user' where id = :c", {"c": case_id}
    )
    assert not await store.set_auto_case_title(case_id, "Fever and cough")
    assert (await admin("select title from public.cases where id = :c", {"c": case_id}))[0][
        "title"
    ] == "My knee"
