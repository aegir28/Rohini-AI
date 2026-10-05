"""The engine must be safe behind a transaction-mode pooler (Supabase Supavisor, port 6543): no prepared-statement
cache anywhere and no reusable statement names. No database or network is needed."""

from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy.engine import make_url

from app.db import database
from app.db.database import connect_args, create_engine

URL = "postgresql+asyncpg://app_backend.projref:placeholder@pooler.example.invalid:6543/postgres"


def test_both_statement_caches_are_off() -> None:
    args = connect_args()
    assert args["statement_cache_size"] == 0  # asyncpg's own cache
    assert args["prepared_statement_cache_size"] == 0  # SQLAlchemy's asyncpg dialect cache (default 100)


def test_statement_names_are_unique_per_call() -> None:
    name_func = connect_args()["prepared_statement_name_func"]
    names = {name_func() for _ in range(1000)}
    assert len(names) == 1000
    assert all(n.startswith("__asyncpg_") and n.endswith("__") for n in names)


def test_the_application_name_is_kept() -> None:
    assert connect_args()["server_settings"] == {"application_name": "advisorai-backend"}


def test_create_engine_passes_exactly_these_arguments_and_leaves_the_url_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    def fake(url: str, **kwargs: Any) -> object:
        seen["url"], seen["kwargs"] = url, kwargs
        return object()

    monkeypatch.setattr(database, "create_async_engine", fake)
    create_engine(SecretStr(URL))
    assert seen["url"] == URL  # unchanged: no query parameter added (in particular no sslmode)
    assert make_url(seen["url"]).query == {}
    assert set(seen["kwargs"]["connect_args"]) == set(connect_args())
    assert seen["kwargs"]["pool_pre_ping"] is True


def test_the_real_engine_accepts_the_arguments_without_connecting() -> None:
    engine = create_engine(SecretStr(URL))  # building an engine opens no connection
    assert engine.dialect.name == "postgresql"
    assert engine.url.render_as_string(hide_password=True).count("placeholder") == 0
