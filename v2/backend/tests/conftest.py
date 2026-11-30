import os
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch, tmp_path):
    # Never real paid calls or real ledger in tests.
    monkeypatch.delenv("ROHINI_ALLOW_PAID", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("ROHINI_BUDGET_LEDGER", str(tmp_path / "ledger.json"))
    yield


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES

from tests.pgfixture import pg_app_url, pg_url  # noqa: E402,F401
