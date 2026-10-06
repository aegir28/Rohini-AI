"""The admin metrics derivation, the admin allow-list setting and the daily budget cap (offline)."""

import uuid
from typing import Any

import pytest

from app.ai.budget import DailyCappedGuard
from app.ai.types import GatewayError
from app.core.config import Settings
from app.metrics.admin import build_metrics

pytestmark = pytest.mark.anyio


def raw(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "since": "2026-10-01T00:00:00+00:00",
        "runs": {
            "total": 10, "complete": 6, "partial": 1, "failed": 2, "cancelled": 1, "in_progress": 0,
            "avg_duration_seconds": 12.5,
        },
        "model_calls": {
            "calls": 40, "input_tokens": 1000, "output_tokens": 500, "cost_micro_usd": 8000,
            "unpriced_calls": 0, "cases_with_calls": 4, "avg_latency_ms": 100, "p50_latency_ms": 90,
            "p95_latency_ms": 300, "retries": 3, "provider_errors": 4,
            "by_model": [{"provider": "fake", "model": "m", "calls": 40, "cost_micro_usd": 8000}],
            "daily": [{"day": "2026-10-01", "calls": 40, "cost_micro_usd": 8000}],
        },
        "verification": {
            "runs": 7, "claims_supported": 20, "claims_partially_supported": 5, "claims_unclear": 5,
            "claims_contradicted": 3, "claims_insufficient": 7, "stage_failures": 1,
        },
    }  # fmt: skip
    base.update(over)
    return base


def test_rates_are_derived_from_the_counters() -> None:
    m = build_metrics(raw(), 30)
    assert m.runs.success_rate == round(7 / 9, 4)
    assert m.model_calls.cost_per_case_micro_usd == 2000
    assert m.model_calls.provider_error_rate == 0.1
    assert m.verification.claims_total == 40
    assert m.verification.unsupported_claim_rate == 0.25
    assert m.verification.verification_failure_rate == round(1 / 8, 4)


def test_a_rate_with_nothing_to_divide_is_not_applicable_not_zero() -> None:
    empty = raw(
        runs={
            "total": 0, "complete": 0, "partial": 0, "failed": 0, "cancelled": 0, "in_progress": 0,
            "avg_duration_seconds": None,
        },
        model_calls={
            "calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_micro_usd": 0, "unpriced_calls": 0,
            "cases_with_calls": 0, "avg_latency_ms": None, "p50_latency_ms": None, "p95_latency_ms": None,
            "retries": 0, "provider_errors": 0, "by_model": [], "daily": [],
        },
        verification={
            "runs": 0, "claims_supported": 0, "claims_partially_supported": 0, "claims_unclear": 0,
            "claims_contradicted": 0, "claims_insufficient": 0, "stage_failures": 0,
        },
    )  # fmt: skip
    m = build_metrics(empty, 7)
    assert m.runs.success_rate is None
    assert m.model_calls.cost_per_case_micro_usd is None
    assert m.model_calls.provider_error_rate is None
    assert m.model_calls.p95_latency_ms is None
    assert m.verification.unsupported_claim_rate is None
    assert m.verification.verification_failure_rate is None


def test_the_metrics_carry_no_identifier_or_text_fields() -> None:
    dumped = build_metrics(raw(), 30).model_dump_json()
    for forbidden in ("case_id", "run_id", "user_id", "payload", "prompt", "text"):
        assert forbidden not in dumped


def test_admin_ids_are_parsed_from_a_comma_separated_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = uuid.uuid4(), uuid.uuid4()
    monkeypatch.setenv("ADVISORAI_ADMIN_USER_IDS", f"{a}, {b} ,")
    assert Settings(_env_file=None).admin_user_ids == [a, b]


def test_nobody_is_an_admin_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADVISORAI_ADMIN_USER_IDS", raising=False)
    assert Settings(_env_file=None).admin_user_ids == []


def test_a_malformed_admin_id_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADVISORAI_ADMIN_USER_IDS", "not-a-uuid")
    with pytest.raises(ValueError):
        Settings(_env_file=None)


class Inner:
    def __init__(self) -> None:
        self.reserved: list[int | None] = []

    async def reserve(self, estimated_micro_usd: int | None) -> str:
        self.reserved.append(estimated_micro_usd)
        return "r1"

    async def release(self, reservation: str) -> None: ...

    async def hold(self, reservation: str) -> None: ...


class Spent:
    def __init__(self, micro: int) -> None:
        self.micro = micro

    async def spent_today_micro_usd(self) -> int:
        return self.micro


async def test_a_call_inside_the_daily_cap_reaches_the_inner_guard() -> None:
    inner = Inner()
    guard = DailyCappedGuard(inner, Spent(100), 1000)
    assert await guard.reserve(500) == "r1"
    assert inner.reserved == [500]


async def test_a_call_that_would_pass_the_daily_cap_is_refused_before_the_inner_guard() -> None:
    inner = Inner()
    guard = DailyCappedGuard(inner, Spent(900), 1000)
    with pytest.raises(GatewayError) as err:
        await guard.reserve(200)
    assert "daily_budget_exceeded" in str(err.value) or err.value.args[0] == "daily_budget_exceeded"
    assert inner.reserved == []


async def test_an_unpriced_call_is_left_to_the_inner_guard() -> None:
    inner = Inner()
    guard = DailyCappedGuard(inner, Spent(10**9), 1000)
    await guard.reserve(None)
    assert inner.reserved == [None]


def test_a_non_positive_daily_cap_is_refused() -> None:
    with pytest.raises(ValueError):
        DailyCappedGuard(Inner(), Spent(0), 0)
