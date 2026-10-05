"""The transaction-pooler settings still work on direct Postgres: many concurrent connections, repeated statements,
no 'prepared statement already exists' collision. (A real Supavisor is not available in CI.)"""

import asyncio

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app.db.database import create_engine

pytestmark = pytest.mark.anyio


async def test_repeated_concurrent_statements_work_with_the_pooler_settings(
    app_database_url: SecretStr,
) -> None:
    engine = create_engine(app_database_url)
    try:

        async def work(i: int) -> int:
            total = 0
            for _ in range(20):
                async with engine.connect() as conn:
                    total += (
                        await conn.execute(text("select cast(:n as integer) + 1"), {"n": i})
                    ).scalar_one()
            return total

        results = await asyncio.gather(*(work(i) for i in range(12)))
        assert results == [20 * (i + 1) for i in range(12)]
    finally:
        await engine.dispose()
