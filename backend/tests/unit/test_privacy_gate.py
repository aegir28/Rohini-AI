"""The structural privacy gate (hardening gap 3): real data is impossible unless EVERY condition holds.

The prototype is synthetic-only. A `real_data` mode exists only as a value that fails closed. These tests build a
registry that is open on purpose (a test fixture: nothing like it is in registry/models.yaml, where no provider is
verified) and then break exactly one condition at a time: each must close the gate again."""

import copy
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import SecretStr, ValidationError

from app.ai.factory import build_gateway
from app.ai.gateway import GatewayConfig, GatewayRequest, PromptSegment
from app.ai.privacy_gate import GateInputs, blockers, require_open
from app.ai.providers.fake import FakeProvider
from app.ai.registry import ModelRegistry
from app.ai.types import AIConfigError, GatewayError
from app.core.config import Settings
from tests.ai_support import REGISTRY_FILE, Summary, make_gateway

pytestmark = pytest.mark.anyio
KEY = SecretStr("k" * 40)
SYSTEM_DB = SecretStr("postgresql+asyncpg://app_system:pw2@db.example:5432/postgres")
VERIFIED = {
    "zero_retention": "verified",
    "source": "test-fixture://agreement",
    "checked_on": "2026-01-01",
    "approval_reference": "TEST-FIXTURE-ONLY",
}


def shipped() -> dict[str, Any]:
    raw: dict[str, Any] = yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8"))
    return raw


def open_registry() -> dict[str, Any]:
    """A registry in which openai IS verified, with real-looking enabled, priced models. Test fixture only."""
    raw = copy.deepcopy(shipped())
    raw["providers"]["openai"] = {"data_handling": dict(VERIFIED)}
    for tier in (1, 2, 3):
        raw["routes"]["openai"][tier] = f"test-fixture-model-{tier}"
        raw["models"][f"test-fixture-model-{tier}"] = {
            "provider": "openai",
            "enabled": True,
            "priced": True,
            "input_per_mtok_usd": 1.0,
            "output_per_mtok_usd": 2.0,
            "max_output_tokens": 4096,
        }
    for placeholder in [m for m in raw["models"] if m.startswith("REPLACE_ME")]:
        del raw["models"][placeholder]
    return raw


def inputs(**over: Any) -> GateInputs:
    base: dict[str, Any] = {
        "data_mode": "real_data",
        "privacy_policy": "require_verified",
        "provider": "openai",
        "total_budget_inr_positive": True,
        "system_database_configured": True,
    }
    return GateInputs(**{**base, **over})


def write(tmp_path: Path, raw: dict[str, Any]) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def settings(path: Path, **over: Any) -> Settings:
    base: dict[str, Any] = {
        "data_mode": "real_data",
        "ai_provider": "openai",
        "openai_api_key": KEY,
        "system_database_url": SYSTEM_DB,
        "ai_models_file": path,
        "ai_privacy_policy": "require_verified",
    }
    return Settings(_env_file=None, **{**base, **over})


# ── the gate itself ─────────────────────────────────────────────────────────────────────────────────
def test_synthetic_mode_is_always_open() -> None:
    reg = ModelRegistry.from_dict(shipped())
    assert (
        blockers(inputs(data_mode="synthetic_only", privacy_policy="allow_unverified_synthetic"), reg) == []
    )


def test_an_unknown_data_mode_is_a_blocker_not_a_pass() -> None:
    assert blockers(inputs(data_mode="anything_else"), ModelRegistry.from_dict(shipped())) == [
        "unknown_data_mode"
    ]


def test_the_shipped_registry_can_never_open_real_data_because_no_provider_is_verified() -> None:
    reg = ModelRegistry.from_dict(shipped())
    for provider in ("fake", "openai"):
        found = blockers(inputs(provider=provider), reg)
        assert "active_provider_not_verified" in found, provider
    with pytest.raises(AIConfigError):
        require_open(inputs(), reg)


def test_a_fully_verified_and_valid_configuration_is_the_only_thing_that_opens_the_gate() -> None:
    reg = ModelRegistry.from_dict(open_registry())
    assert blockers(inputs(), reg) == []
    require_open(inputs(), reg)  # does not raise


@pytest.mark.parametrize(
    ("over", "expected"),
    [
        ({"privacy_policy": "allow_unverified_synthetic"}, "privacy_policy_must_be_require_verified"),
        ({"provider": "fake"}, "active_provider_not_verified"),
        ({"total_budget_inr_positive": False}, "budget_guard_disabled"),
        ({"system_database_configured": False}, "budget_ledger_unavailable"),
    ],
)
def test_each_unsafe_input_closes_the_gate(over: dict[str, Any], expected: str) -> None:
    assert expected in blockers(inputs(**over), ModelRegistry.from_dict(open_registry()))


def test_an_unverified_or_requestable_provider_closes_the_gate_whatever_else_is_right() -> None:
    for state in ("requestable", "unverified", "unsuitable", "not_applicable"):
        raw = open_registry()
        raw["providers"]["openai"] = {"data_handling": {**VERIFIED, "zero_retention": state}}
        assert "active_provider_not_verified" in blockers(inputs(), ModelRegistry.from_dict(raw)), state


def test_a_task_that_can_fall_back_to_an_unverified_provider_closes_the_gate() -> None:
    raw = open_registry()
    raw["tasks"]["review"] = [{"tier": 2}, {"provider": "fake", "tier": 2}]  # fake is not a verified provider
    assert "task_uses_unverified_provider:review" in blockers(inputs(), ModelRegistry.from_dict(raw))


def test_an_unpriced_model_on_a_route_closes_the_gate() -> None:
    raw = open_registry()
    raw["models"]["test-fixture-model-2"]["priced"] = False
    found = blockers(inputs(), ModelRegistry.from_dict(raw))
    assert any(b.startswith("task_uses_unpriced_model:") for b in found)


def test_a_task_with_no_usable_model_closes_the_gate() -> None:
    raw = open_registry()
    raw["models"]["test-fixture-model-1"]["enabled"] = False
    assert "task_without_usable_model:extraction" in blockers(inputs(), ModelRegistry.from_dict(raw))


def test_verified_without_evidence_is_not_accepted_when_the_registry_loads() -> None:
    for missing in ("source", "checked_on", "approval_reference"):
        raw = open_registry()
        del raw["providers"]["openai"]["data_handling"][missing]
        with pytest.raises(AIConfigError):
            ModelRegistry.from_dict(raw)


# ── Settings: the configuration cannot be built unsafely ────────────────────────────────────────────
def test_real_data_is_refused_by_default_configuration() -> None:
    with pytest.raises(ValidationError, match="privacy gate"):
        Settings(_env_file=None, data_mode="real_data")


def test_real_data_with_the_shipped_registry_is_refused_even_with_a_key_and_the_strict_policy() -> None:
    with pytest.raises(ValidationError, match="active_provider_not_verified"):
        settings(REGISTRY_FILE)


def test_real_data_settings_open_only_with_the_fully_verified_registry(tmp_path: Path) -> None:
    path = write(tmp_path, open_registry())
    assert settings(path).data_mode == "real_data"


@pytest.mark.parametrize(
    "over",
    [
        {"ai_privacy_policy": "allow_unverified_synthetic"},
        {"ai_total_budget_inr": 0},
        {"system_database_url": None},
        {"ai_provider": "fake", "openai_api_key": None},
    ],
)
def test_each_unsafe_setting_closes_real_data_even_with_a_verified_registry(
    tmp_path: Path, over: dict[str, Any]
) -> None:
    path = write(tmp_path, open_registry())
    with pytest.raises(ValidationError):
        settings(path, **over)


def test_an_unreadable_registry_closes_real_data(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        settings(tmp_path / "missing.yaml")


# ── The gateway: structurally strict even if built by hand ──────────────────────────────────────────
def test_a_gateway_config_for_real_data_without_the_strict_policy_cannot_exist() -> None:
    with pytest.raises(AIConfigError):
        GatewayConfig(data_mode="real_data", privacy_policy="allow_unverified_synthetic")
    with pytest.raises(AIConfigError):
        GatewayConfig(data_mode="whatever")
    GatewayConfig(data_mode="real_data", privacy_policy="require_verified")


async def test_a_real_data_gateway_never_routes_to_the_offline_fake() -> None:
    """`not_applicable` passes `require_verified` for synthetic work, but is not a verified real-data provider."""
    gateway, _, _, _ = make_gateway(
        FakeProvider(), config=GatewayConfig(data_mode="real_data", privacy_policy="require_verified")
    )
    with pytest.raises(GatewayError) as blocked:
        await gateway.invoke(
            GatewayRequest(schema=Summary, system="s", segments=[PromptSegment("x", "free_text")])
        )
    assert blocked.value.code == "privacy_policy_blocked"


def test_building_a_gateway_for_real_data_fails_closed_even_if_settings_validation_is_bypassed() -> None:
    bypassed = Settings.model_construct(
        data_mode="real_data",
        ai_provider="fake",
        ai_privacy_policy="require_verified",
        ai_models_file=REGISTRY_FILE,
        ai_total_budget_inr=Decimal(5000),
        system_database_url=SYSTEM_DB,
    )
    with pytest.raises(AIConfigError) as closed:
        build_gateway(bypassed)
    assert closed.value.args[0] == "real_data_gate_closed"
