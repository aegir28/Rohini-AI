"""The usage ledger's own CHECK patterns are what makes a call count against the budget. A call whose `node` or
`purpose` the database rejects is only LOGGED by the sink (a finished call must not fail), so it would silently be
missing from the cumulative spend. The live n8n smoke test found `agent:<id>` doing exactly that."""

from collections.abc import Callable, Coroutine
from typing import Any

import pytest
from sqlalchemy import text

from app.ai.usage import PostgresUsageSink, UsageRecord
from app.auth.dependencies import CurrentUser
from app.db.database import Database, SystemOperation
from tests.integration.conftest import Admin, insert_case

pytestmark = pytest.mark.anyio
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


def record(case: str, owner: str, node: str, purpose: str) -> UsageRecord:
    return UsageRecord(
        purpose=purpose,
        provider="fake",
        model="fake-medium",
        tier=2,
        input_tokens=10,
        output_tokens=5,
        cost_micro_usd=7,
        latency_ms=1,
        attempts=1,
        outcome="success",
        case_id=case,
        owner_user_id=owner,
        node_id=node,
    )


async def test_a_specialist_call_is_persisted_in_the_ledger(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    user = await make_user()
    case = str((await insert_case(database, user))["case"])
    sink = PostgresUsageSink(database)
    await sink.record(
        record(case, str(user.user_id), "agent.general_medicine", "specialist.general_medicine")
    )
    rows = await admin("select node, cost_micro_usd from public.model_usage where case_id = :c", {"c": case})
    assert [(r["node"], r["cost_micro_usd"]) for r in rows] == [("agent.general_medicine", 7)]


async def test_the_old_colon_name_is_rejected_by_the_database(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    """Documents WHY the node name is `agent.<id>`: the ledger refuses `agent:<id>` (and the sink only logs it)."""
    user = await make_user()
    case = str((await insert_case(database, user))["case"])
    async with database.system_session(SystemOperation.AI_USAGE_RECORD) as c:
        with pytest.raises(Exception, match="model_usage_node_check"):
            await c.execute(
                text(
                    "insert into public.model_usage (owner_user_id, case_id, node, purpose, provider, model, tier,"
                    " input_tokens, output_tokens, cost_micro_usd, latency_ms, attempts, outcome)"
                    " values (:o, :c, 'agent:general_medicine', 'specialist.x', 'fake', 'm', 2, 1, 1, 1, 1, 1, 'success')"
                ),
                {"o": user.user_id, "c": case},
            )
