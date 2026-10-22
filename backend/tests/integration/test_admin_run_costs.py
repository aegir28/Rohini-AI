"""Admin cost views on real Postgres: per run and per stage, numbers only, administrators only."""

import uuid
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app
from app.orchestration.store import PostgresOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from tests.integration.conftest import Admin, insert_case
from tests.integration.test_cases_and_documents import HMAC, MakeUser
from tests.support import ISSUER, StaticKeyProvider, claims, make_keypair, mint

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_admin_cost_views(
    app_database_url: SecretStr, system_database_url: SecretStr, make_user: MakeUser, admin: Admin
) -> None:
    keys = make_keypair("cost-key")
    admin_id = uuid.uuid4()
    settings = Settings(
        environment="test",
        database_url=app_database_url,
        system_database_url=system_database_url,
        supabase_jwt_issuer=ISSUER,
        audit_ip_hmac_secret=HMAC,
        admin_user_ids=[admin_id],
        _env_file=None,
    )
    app = create_app(settings, key_provider=StaticKeyProvider(keys))
    user = await make_user()
    database = app.state.database
    case_id = (await insert_case(database, user, with_document=True))["case"]
    definition = WorkflowRegistry.from_file().get("case_analysis")
    run_id, _ = await PostgresOrchestrationStore(database).create_run(
        user.user_id, case_id, "cost-key-0001", definition.id, definition.stage_ids, definition.version
    )
    for node, cost, tin, tout, ms in (
        ("specialist_fanout", 900, 100, 50, 30),
        ("final_report", 300, 40, 20, 10),
    ):
        await admin(
            "insert into public.model_usage (owner_user_id, case_id, run_id, node, purpose, provider, model, tier,"
            " input_tokens, output_tokens, cost_micro_usd, latency_ms, attempts, outcome, entry_key)"
            " values (:o, :c, :r, :n, 'p', 'fake', 'm', 1, :ti, :to, :cost, :ms, 1, 'success', :k)",
            {
                "o": user.user_id,
                "c": case_id,
                "r": run_id,
                "n": node,
                "ti": tin,
                "to": tout,
                "cost": cost,
                "ms": ms,
                "k": uuid.uuid4().hex,
            },
        )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

        def h(uid: uuid.UUID) -> dict[str, str]:
            return {"Authorization": f"Bearer {mint(keys, claims(uid))}"}

        assert (await client.get("/api/v1/admin/costs/runs", headers=h(user.user_id))).status_code == 404
        runs: list[dict[str, Any]] = (
            await client.get("/api/v1/admin/costs/runs", headers=h(admin_id))
        ).json()
        mine = next(r for r in runs if r["run_id"] == str(run_id))
        assert (mine["calls"], mine["cost_micro_usd"], mine["latency_ms"]) == (2, 1200, 40)
        stages = (await client.get(f"/api/v1/admin/runs/{run_id}/cost", headers=h(admin_id))).json()
        assert [s["stage"] for s in stages] == ["specialist_fanout", "final_report"]  # most expensive first
        assert stages[0]["input_tokens"] == 100 and stages[1]["cost_micro_usd"] == 300
        assert "owner_user_id" not in str(runs) and "case_id" not in str(runs)  # numbers only
        assert (
            await client.get(f"/api/v1/admin/runs/{run_id}/cost", headers=h(user.user_id))
        ).status_code == 404
    await app.state.database.dispose()
