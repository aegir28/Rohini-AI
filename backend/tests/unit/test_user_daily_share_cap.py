"""One account may not use more than its share of the shared daily model budget (QA P1-2c). The check reads the
person's own spend today; 0 turns it off and leaves today's behaviour untouched."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

import pytest

from app.ai.budget import inr_to_micro_usd
from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.core.errors import AppError
from app.orchestration import starter as starter_module
from app.orchestration.starter import AnalysisStarter, user_over_daily_share

OWNER = uuid.UUID("11111111-1111-4111-8111-111111111111")
CASE = uuid.UUID("22222222-2222-4222-8222-222222222222")


class Result:
    def __init__(self, value: Any) -> None:
        self._v = value

    def scalar_one(self) -> Any:
        return self._v

    def first(self) -> Any:
        return None


class Conn:
    def __init__(self, spent: int) -> None:
        self.spent = spent
        self.sql: list[str] = []

    async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Result:
        text = str(statement)
        self.sql.append(text)
        return Result(self.spent if "model_usage" in text else 1)


def test_the_cap_compares_todays_own_spend_with_the_share() -> None:
    assert asyncio.run(user_over_daily_share(Conn(99), OWNER, 100)) is False
    assert asyncio.run(user_over_daily_share(Conn(100), OWNER, 100)) is True


def test_zero_means_off_and_runs_no_query() -> None:
    conn = Conn(10**12)
    assert asyncio.run(user_over_daily_share(conn, OWNER, 0)) is False
    assert conn.sql == []


def test_the_query_is_scoped_to_one_owner_and_today() -> None:
    conn = Conn(0)
    asyncio.run(user_over_daily_share(conn, OWNER, 5))
    assert "owner_user_id = :o" in conn.sql[0] and "created_at >= :s" in conn.sql[0]


class Db:
    def __init__(self, spent: int) -> None:
        self.spent = spent

    @asynccontextmanager
    async def user_session(self, _user: Any) -> Any:
        yield Conn(self.spent)


class Workflows:
    def get(self, _name: str) -> Any:
        return type("D", (), {"id": "case_analysis", "stage_ids": [], "version": 1})()


class Store:
    created = False

    async def create_run(self, *_a: Any, **_k: Any) -> Any:
        Store.created = True
        raise AssertionError("no run may be created for an account over its share")


def _start(spent: int, cap: int, monkeypatch: pytest.MonkeyPatch) -> None:
    async def get_case(*_a: Any) -> Any:
        return object()

    monkeypatch.setattr(starter_module.case_repo, "get_case", get_case)  # type: ignore[attr-defined]
    monkeypatch.setattr(starter_module, "has_written_description", lambda _c: True)
    s = AnalysisStarter(Db(spent), Store(), None, Workflows(), None, 1, user_daily_cap_micro_usd=cap)  # type: ignore[arg-type]
    user = CurrentUser(user_id=OWNER)
    asyncio.run(s._start(user, CASE, "key"))


def test_an_account_over_its_share_is_told_to_try_tomorrow_with_no_run_and_no_charge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(AppError) as exc:
        _start(spent=500, cap=500, monkeypatch=monkeypatch)
    assert exc.value.status_code == 429 and "tomorrow" in exc.value.message
    assert exc.value.headers == {"Retry-After": "3600"}
    assert Store.created is False


def test_an_account_under_its_share_goes_on_to_start_a_run(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(AssertionError):  # the fake store is reached, so the cap did not stop it
        _start(spent=499, cap=500, monkeypatch=monkeypatch)
    assert Store.created is True


def test_the_setting_defaults_to_off_and_derives_from_the_daily_budget() -> None:
    assert Settings(_env_file=None).ai_per_user_daily_share == 0.0
    s = Settings(_env_file=None, ai_daily_budget_inr=Decimal("500"), ai_per_user_daily_share=0.1)
    cap = int(inr_to_micro_usd(s.ai_daily_budget_inr, s.ai_inr_per_usd) * s.ai_per_user_daily_share)
    assert cap == int(500 / 95 * 1_000_000 * 0.1)
