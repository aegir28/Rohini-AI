import json
import os
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

# Charging is covered by its own tests; every other test starts analyses freely.
os.environ.setdefault("ADVISORAI_CREDITS_ENABLED", "false")
os.environ.setdefault(
    "ADVISORAI_RATE_LIMITS_ENABLED", "false"
)  # tests that need limits build the middleware themselves
# Older tests describe the registry policy (all enabled specialists); the routed default has its own tests.
os.environ.setdefault("SEVOAI_SPECIALIST_PLAN", "policy")
os.environ.setdefault("SPECIALIST_SKIP_NO_SIGNAL", "false")

with warnings.catch_warnings():
    # Starlette's TestClient currently prefers `httpx2`; the httpx path still works.
    warnings.simplefilter("ignore")
    from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

FIXTURES = Path(__file__).parent / "fixtures" / "contracts"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def settings() -> Settings:
    return Settings(environment="test", cors_origins=["http://localhost:3000"], _env_file=None)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as c:
        yield c


def scenario_names() -> list[str]:
    return sorted(p.name for p in FIXTURES.iterdir() if p.is_dir())


def load_fixture(scenario: str, name: str) -> Any:
    return json.loads((FIXTURES / scenario / name).read_text(encoding="utf-8"))
