"""The written activation checklist, connected to `app.ai.status`: closed by default, never opens by itself."""

from typing import Any

import pytest

from app.ai import status
from app.core.config import Settings


def _settings(**over: Any) -> Settings:
    return Settings(_env_file=None, **over)


def test_five_gates_in_order() -> None:
    assert [g.code for g in status.activation_gates(_settings())] == list(status.GATE_CODES)


def test_default_state_blocks_activation() -> None:
    closed = status.activation_blockers(_settings())
    # Luna's official prices are recorded (2026-10-10), so the pricing gate is open; the REAL-DATA gates are not:
    # zero retention is not verified and the provider configuration is not approved.
    assert {"zero_retention_verified", "provider_configuration_approved"} <= set(closed)
    assert "pricing_verified" not in closed
    assert "safety_and_privacy_pass" in closed  # nothing is benchmarked or reviewed


def test_budget_gate_follows_the_budget_settings() -> None:
    gates = {g.code: g for g in status.activation_gates(_settings())}
    assert gates["budget_configured"].ok
    off = {g.code: g for g in status.activation_gates(_settings(ai_total_budget_inr=0))}
    assert not off["budget_configured"].ok


def test_a_key_does_not_open_any_gate() -> None:
    base = set(status.activation_blockers(_settings()))
    keyed = set(status.activation_blockers(_settings(openai_api_key="sk-" + "x" * 40)))
    assert base <= keyed


def test_main_reports_blocked_and_enables_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    status.main()
    out = capsys.readouterr().out
    assert "ACTIVATION GATES" in out
    assert "PROVIDER ACTIVATION IS BLOCKED" in out
    assert "sk-" not in out


def test_a_live_provider_is_refused_without_the_ledger_database() -> None:
    with pytest.raises(ValueError, match="system_database_url"):
        _settings(ai_provider="openai", openai_api_key="sk-" + "x" * 40)
