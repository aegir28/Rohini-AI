"""The structural privacy gate: real data is impossible unless EVERY condition holds, and an unverified provider
is refused in EVERY data mode (there is no "synthetic data, so unverified is fine" setting).

These tests build a registry that is open on purpose (a test fixture: nothing like it is in registry/models.yaml,
where no provider is verified) and then break exactly one condition at a time: each must close the gate again."""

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
from tests.ai_support import (
    REGISTRY_FILE,
    VERIFIED_FIXTURE,
    Summary,
    make_gateway,
    verified_registry_raw,
    write_registry,
)

pytestmark = pytest.mark.anyio
KEY = SecretStr("k" * 40)
SYSTEM_DB = SecretStr("postgresql+asyncpg://app_system:pw2@db.example:5432/postgres")


def shipped() -> dict[str, Any]:
    raw: dict[str, Any] = yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8"))
    return raw


def inputs(**over: Any) -> GateInputs:
    base: dict[str, Any] = {
        "data_mode": "real_data",
        "provider": "openai",
        "total_budget_inr_positive": True,
        "system_database_configured": True,
    }
    return GateInputs(**{**base, **over})


def settings(path: Path, monkeypatch: pytest.MonkeyPatch, **over: Any) -> Settings:
    monkeypatch.setattr("app.core.config.REPOSITORY_REGISTRY", path)
    base: dict[str, Any] = {
        "data_mode": "real_data",
        "ai_provider": "openai",
        "openai_api_key": KEY,
        "system_database_url": SYSTEM_DB,
        "ai_models_file": path,
    }
    return Settings(_env_file=None, **{**base, **over})


# ── the gate itself ─────────────────────────────────────────────────────────────────────────────────
def test_synthetic_mode_is_always_open() -> None:
    assert blockers(inputs(data_mode="synthetic_only"), ModelRegistry.from_dict(shipped())) == []


def test_an_unknown_data_mode_is_a_blocker_not_a_pass() -> None:
    assert blockers(inputs(data_mode="anything_else"), ModelRegistry.from_dict(shipped())) == [
        "unknown_data_mode"
    ]


def test_the_shipped_registry_can_never_open_real_data_because_no_provider_is_verified() -> None:
    reg = ModelRegistry.from_dict(shipped())
    for provider in ("fake", "openai"):
        assert "active_provider_not_verified" in blockers(inputs(provider=provider), reg), provider
    with pytest.raises(AIConfigError):
        require_open(inputs(), reg)


def test_a_fully_verified_and_valid_configuration_is_the_only_thing_that_opens_the_gate() -> None:
    reg = ModelRegistry.from_dict(verified_registry_raw())
    assert blockers(inputs(), reg) == []
    require_open(inputs(), reg)  # does not raise


@pytest.mark.parametrize(
    ("over", "expected"),
    [
        ({"provider": "fake"}, "active_provider_not_verified"),
        ({"total_budget_inr_positive": False}, "budget_guard_disabled"),
        ({"system_database_configured": False}, "budget_ledger_unavailable"),
    ],
)
def test_each_unsafe_input_closes_the_gate(over: dict[str, Any], expected: str) -> None:
    assert expected in blockers(inputs(**over), ModelRegistry.from_dict(verified_registry_raw()))


def test_an_unverified_or_requestable_provider_closes_the_gate_whatever_else_is_right() -> None:
    for state in ("requestable", "unverified", "unsuitable", "not_applicable"):
        raw = verified_registry_raw()
        raw["providers"]["openai"] = {"data_handling": {**VERIFIED_FIXTURE, "zero_retention": state}}
        raw["models"] = {k: v for k, v in raw["models"].items() if v["provider"] == "fake"}
        raw["routes"].pop("openai")
        raw["tasks"] = {}
        assert "active_provider_not_verified" in blockers(inputs(), ModelRegistry.from_dict(raw)), state


def test_a_task_that_can_fall_back_to_an_unverified_provider_closes_the_gate() -> None:
    raw = verified_registry_raw()
    raw["tasks"]["review"] = [{"tier": 2}, {"provider": "fake", "tier": 2}]  # fake is not a verified provider
    assert "task_uses_unverified_provider:review" in blockers(inputs(), ModelRegistry.from_dict(raw))


def test_an_unpriced_model_on_a_route_closes_the_gate() -> None:
    raw = verified_registry_raw()
    raw["models"]["test-fixture-model-2"].update(
        {"priced": False, "input_per_mtok_usd": 0, "output_per_mtok_usd": 0, "pricing": {}}
    )
    found = blockers(inputs(), ModelRegistry.from_dict(raw))
    assert any(b.startswith("task_uses_unpriced_model:") for b in found)


def test_a_task_with_no_usable_model_closes_the_gate() -> None:
    raw = verified_registry_raw()
    raw["models"]["test-fixture-model-1"]["enabled"] = False
    assert "task_without_usable_model:extraction" in blockers(inputs(), ModelRegistry.from_dict(raw))


# ── what the registry refuses to LOAD ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "missing",
    [
        "verification_source",
        "verified_at",
        "approval_reference",
        "privacy_status",
        "retention_status",
        "training_status",
        "zdr_status",
    ],
)
def test_verified_without_complete_evidence_is_not_accepted_when_the_registry_loads(missing: str) -> None:
    raw = verified_registry_raw()
    del raw["providers"]["openai"]["data_handling"][missing]
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw)


@pytest.mark.parametrize(
    ("field", "weak"),
    [
        ("privacy_status", "unverified"),
        ("retention_status", "default_retention_documented"),
        ("training_status", "training_possible"),
        ("zdr_status", "requestable"),
        ("verification_source", "http://not-https.example"),
        ("verified_at", "yesterday"),
        ("approval_reference", "   "),
    ],
)
def test_verified_with_any_weak_evidence_value_is_not_accepted(field: str, weak: str) -> None:
    raw = verified_registry_raw()
    raw["providers"]["openai"]["data_handling"][field] = weak
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw)


def test_an_enabled_model_of_an_unverified_provider_does_not_load() -> None:
    raw = verified_registry_raw()
    raw["providers"]["openai"] = {"data_handling": {"zero_retention": "requestable"}}
    with pytest.raises(AIConfigError):
        ModelRegistry.from_dict(raw)


# ── Settings: the configuration cannot be built unsafely ────────────────────────────────────────────
def test_real_data_is_refused_by_default_configuration() -> None:
    with pytest.raises(ValidationError, match="privacy gate"):
        Settings(_env_file=None, data_mode="real_data")


def test_real_data_with_the_shipped_registry_is_refused_even_with_a_key() -> None:
    with pytest.raises(
        ValidationError, match=r"not verified|available only for synthetic testing|privacy gate"
    ):
        Settings(
            _env_file=None,
            data_mode="real_data",
            ai_provider="openai",
            openai_api_key=KEY,
            system_database_url=SYSTEM_DB,
        )


def test_real_data_settings_open_only_with_the_fully_verified_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The PROVIDER gate in isolation: the separate release checklist is held open here (it has its own tests).
    monkeypatch.setattr("app.core.release_gate.blockers", lambda *a, **k: [])
    path = write_registry(tmp_path, verified_registry_raw())
    assert settings(path, monkeypatch).data_mode == "real_data"


def test_a_fully_verified_provider_still_cannot_open_real_data_while_the_release_checklist_is_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = write_registry(tmp_path, verified_registry_raw())
    with pytest.raises(ValidationError, match="release gate"):
        settings(path, monkeypatch)


@pytest.mark.parametrize(
    "over",
    [
        {"ai_total_budget_inr": Decimal(0)},
        {"system_database_url": None},
        {"ai_provider": "fake", "openai_api_key": None},
    ],
)
def test_each_unsafe_setting_closes_real_data_even_with_a_verified_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, over: dict[str, Any]
) -> None:
    path = write_registry(tmp_path, verified_registry_raw())
    with pytest.raises(ValidationError):
        settings(path, monkeypatch, **over)


def test_an_unreadable_registry_closes_real_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError):
        settings(tmp_path / "missing.yaml", monkeypatch)


# ── The gateway: structurally strict even if built by hand ──────────────────────────────────────────
def test_a_gateway_config_with_an_unknown_data_mode_cannot_exist() -> None:
    with pytest.raises(AIConfigError):
        GatewayConfig(data_mode="whatever")
    GatewayConfig(data_mode="real_data")


async def test_a_real_data_gateway_never_routes_to_the_offline_fake() -> None:
    """`not_applicable` is a permitted provider for synthetic work, but is not a verified real-data provider."""
    gateway, _, _, _ = make_gateway(FakeProvider(), config=GatewayConfig(data_mode="real_data"))
    with pytest.raises(GatewayError) as blocked:
        await gateway.invoke(
            GatewayRequest(schema=Summary, system="s", segments=[PromptSegment("x", "free_text")])
        )
    assert blocked.value.code == "privacy_policy_blocked"


def test_building_a_gateway_for_real_data_fails_closed_even_if_settings_validation_is_bypassed() -> None:
    bypassed = Settings.model_construct(
        data_mode="real_data",
        ai_provider="fake",
        ai_models_file=REGISTRY_FILE,
        ai_total_budget_inr=Decimal(5000),
        system_database_url=SYSTEM_DB,
    )
    with pytest.raises(AIConfigError) as closed:
        build_gateway(bypassed)
    assert closed.value.args[0] == "real_data_gate_closed"


def test_building_a_gateway_for_an_unverified_provider_fails_closed_even_if_settings_validation_is_bypassed() -> (
    None
):
    bypassed = Settings.model_construct(
        data_mode="synthetic_only",
        ai_provider="openai",
        openai_api_key=KEY,
        ai_models_file=REGISTRY_FILE,
        ai_total_budget_inr=Decimal(5000),
        ai_inr_per_usd=Decimal(95),
        ai_budget_reserve_fraction=0.1,
        ai_budget_reservation_ttl_seconds=1800,
        ai_request_timeout_seconds=60.0,
        ai_max_attempts=3,
        ai_schema_retries=1,
        ai_run_budget_usd=Decimal("0.5"),
        system_database_url=SYSTEM_DB,
    )
    with pytest.raises(AIConfigError) as closed:
        build_gateway(bypassed)
    # OpenAI is a synthetic-test-only provider: without the opt-in the factory refuses it as such.
    assert closed.value.args[0] in ("provider_not_verified", "provider_synthetic_testing_only")
