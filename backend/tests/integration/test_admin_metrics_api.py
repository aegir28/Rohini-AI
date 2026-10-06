"""GET /admin/metrics and the daily spend reader against the real roles (system path, SECURITY DEFINER functions)."""

from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.ai.usage import PostgresDailySpendReader
from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.db.database import Database, create_engine
from app.main import create_app
from app.metrics.admin import AdminMetrics
from tests.integration.test_cases_and_documents import HMAC, Api
from tests.support import ISSUER, InMemoryStorage, StaticKeyProvider, make_keypair

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


@pytest.fixture
async def rig(
    app_database_url: SecretStr, system_database_url: SecretStr, make_user: MakeUser
) -> AsyncIterator[tuple[Api, CurrentUser, CurrentUser]]:
    boss, other = await make_user(), await make_user()
    keys = make_keypair("admin-metrics-key")
    settings = Settings(
        environment="test",
        database_url=app_database_url,
        system_database_url=system_database_url,
        supabase_jwt_issuer=ISSUER,
        audit_ip_hmac_secret=HMAC,
        admin_user_ids=[boss.user_id],
        _env_file=None,
    )
    app = create_app(settings, key_provider=StaticKeyProvider(keys), storage=InMemoryStorage())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield Api(client, keys, InMemoryStorage()), boss, other
    await app.state.database.dispose()


async def test_an_administrator_reads_the_counters(rig: tuple[Api, CurrentUser, CurrentUser]) -> None:
    api, boss, _ = rig
    r = await api.client.get("/api/v1/admin/metrics?days=7", headers=api.h(boss))
    assert r.status_code == 200, r.text
    metrics = AdminMetrics.model_validate(r.json())
    assert metrics.days == 7
    assert metrics.schema_version == "admin_metrics.v1"
    assert metrics.runs.total >= metrics.runs.complete >= 0


async def test_anyone_else_gets_the_not_found_of_a_missing_route(
    rig: tuple[Api, CurrentUser, CurrentUser],
) -> None:
    api, _, other = rig
    r = await api.client.get("/api/v1/admin/metrics", headers=api.h(other))
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


async def test_an_unauthenticated_caller_is_refused(rig: tuple[Api, CurrentUser, CurrentUser]) -> None:
    api, _, _ = rig
    assert (await api.client.get("/api/v1/admin/metrics")).status_code == 401


@pytest.mark.parametrize("days", ["0", "367", "x"])
async def test_the_window_is_bounded(rig: tuple[Api, CurrentUser, CurrentUser], days: str) -> None:
    api, boss, _ = rig
    r = await api.client.get(f"/api/v1/admin/metrics?days={days}", headers=api.h(boss))
    assert r.status_code in (400, 422)


async def test_the_response_has_no_identifiers_or_text(rig: tuple[Api, CurrentUser, CurrentUser]) -> None:
    api, boss, _ = rig
    body = (await api.client.get("/api/v1/admin/metrics", headers=api.h(boss))).text
    for forbidden in ("case_id", "run_id", "user_id", "payload", str(boss.user_id)):
        assert forbidden not in body


async def test_the_daily_spend_reader_returns_a_non_negative_number(system_database_url: SecretStr) -> None:
    db = Database(create_engine(system_database_url), create_engine(system_database_url))
    try:
        assert await PostgresDailySpendReader(db).spent_today_micro_usd() >= 0
    finally:
        await db.dispose()
