"""OpenAI (GPT-6 Luna) may run ONLY for synthetic data, and only when the deployment opts in explicitly.

The rule mirrors Gemini's. All of these must hold: the registry records the provider as `synthetic_test_only`, a model
is enabled and priced, `ADVISORAI_DATA_MODE=synthetic_only`, `ADVISORAI_AI_PROVIDER=openai` and
`ADVISORAI_OPENAI_SYNTHETIC_ONLY=true`. The shipped registry holds NONE of the registry facts, so OpenAI stays refused
in production until a person records an official price and the provider state. No test here reaches OpenAI: a mock
transport answers, and every key is a canary."""

import copy
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.ai.factory import build_gateway
from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.privacy_gate import GateInputs, blockers, require_permitted_provider
from app.ai.providers.openai import OpenAIProvider
from app.ai.registry import ModelRegistry, ProviderPolicy
from app.ai.status import activation_checklist
from app.ai.types import AIConfigError, GatewayError
from app.core import config as config_module
from app.core.config import Settings
from tests.ai_support import REGISTRY_FILE, request, write_registry
from tests.luna_support import LUNA_KEY, FakeLunaTransport, luna_registry_raw

pytestmark = pytest.mark.anyio
SYSTEM_URL = "postgresql+asyncpg://app_system@localhost/advisorai"
ONLY_SYNTHETIC = "available only for synthetic testing"


def synthetic_openai_raw() -> dict[str, Any]:
    """Luna enabled and priced at FIXTURE prices, and the provider recorded `synthetic_test_only` (never verified)."""
    raw = copy.deepcopy(luna_registry_raw())
    raw["providers"]["openai"] = {"data_handling": {"zero_retention": "synthetic_test_only"}}
    return raw


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


def openai_settings(registry_file: Path | None = None, **kw: object) -> Settings:
    base: dict[str, object] = {
        "ai_provider": "openai",
        "openai_api_key": LUNA_KEY,
        "system_database_url": SYSTEM_URL,
        "ai_total_budget_inr": Decimal(5000),
    }
    if registry_file is not None:
        base["ai_models_file"] = registry_file
    return settings(**{**base, **kw})


@pytest.fixture
def synthetic_registry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Settings only accepts the repository's own registry file (no redirection), so the test registry is made to
    be that file for the duration of one test."""
    path = write_registry(tmp_path, synthetic_openai_raw())
    monkeypatch.setattr(config_module, "REPOSITORY_REGISTRY", path)
    return path


# ── the shipped registry: Luna is enabled and priced ONLY behind the synthetic-testing gate ───────────────────
def test_the_shipped_registry_records_openai_as_synthetic_test_only_never_verified() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    policy = registry.provider_policy("openai")
    assert policy.synthetic_test_only and not policy.strictly_verified and not policy.permitted
    assert policy.privacy_status == policy.retention_status == policy.training_status == "unverified"
    assert not policy.verification_source and not policy.verified_at and not policy.approval_reference
    assert {m.id for m in registry.configured("openai")} == {"gpt-6-luna"}
    # In the real-data check it counts as unverified: the exception never reaches real data.
    found = blockers(
        GateInputs("real_data", "openai", total_budget_inr_positive=True, system_database_configured=True),
        registry,
    )
    assert "active_provider_not_verified" in found


def test_the_default_provider_is_not_openai_and_the_blueprint_selects_openai_with_the_opt_in() -> None:
    assert settings().ai_provider == "fake"
    blueprint = (REGISTRY_FILE.parents[1] / "render.yaml").read_text(encoding="utf-8")
    assert "{key: ADVISORAI_AI_PROVIDER, value: openai}" in blueprint
    assert '{key: ADVISORAI_OPENAI_SYNTHETIC_ONLY, value: "true"}' in blueprint
    assert "{key: ADVISORAI_DATA_MODE, value: synthetic_only}" in blueprint


@pytest.mark.parametrize(
    ("data_mode", "opt_in", "allowed"),
    [
        ("synthetic_only", True, True),  # the only way in
        ("synthetic_only", False, False),
        ("real_data", True, False),  # real data, even with the flag
        ("real_data", False, False),
    ],
)
def test_with_the_shipped_registry_openai_starts_only_for_synthetic_data_with_the_flag(
    data_mode: str, opt_in: bool, allowed: bool
) -> None:
    if allowed:
        s = openai_settings(data_mode=data_mode, openai_synthetic_only=opt_in)
        assert s.ai_provider == "openai" and s.synthetic_opt_in is True
        return
    with pytest.raises(ValidationError) as caught:
        openai_settings(data_mode=data_mode, openai_synthetic_only=opt_in)
    assert LUNA_KEY not in str(caught.value), "the error never echoes the key"


def test_the_shipped_registry_gives_the_gate_exactly_one_way_through() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    require_permitted_provider("openai", registry, data_mode="synthetic_only", synthetic_opt_in=True)
    for data_mode, opt_in in (("synthetic_only", False), ("real_data", True), ("real_data", False)):
        with pytest.raises(AIConfigError) as caught:
            require_permitted_provider("openai", registry, data_mode=data_mode, synthetic_opt_in=opt_in)
        assert caught.value.code == "provider_synthetic_testing_only"


# ── startup: the rule as a matrix, against a registry that records openai as synthetic_test_only ──────────────
def test_openai_with_synthetic_data_and_the_flag_is_allowed(synthetic_registry: Path) -> None:
    s = openai_settings(synthetic_registry, openai_synthetic_only=True)
    assert s.ai_provider == "openai" and s.data_mode == "synthetic_only" and s.synthetic_opt_in is True


def test_openai_without_the_flag_is_blocked_with_a_clear_message(synthetic_registry: Path) -> None:
    with pytest.raises(ValidationError) as caught:
        openai_settings(synthetic_registry)
    text = str(caught.value)
    assert ONLY_SYNTHETIC in text and "ADVISORAI_OPENAI_SYNTHETIC_ONLY=true" in text
    assert "never allowed for real or patient data" in text and LUNA_KEY not in text


@pytest.mark.parametrize("flag", [True, False])
def test_openai_with_real_data_mode_is_blocked_whatever_the_flag(
    synthetic_registry: Path, flag: bool
) -> None:
    with pytest.raises(ValidationError) as caught:
        openai_settings(synthetic_registry, data_mode="real_data", openai_synthetic_only=flag)
    assert LUNA_KEY not in str(caught.value)


def test_the_two_flags_do_not_open_each_others_provider(synthetic_registry: Path) -> None:
    # Gemini's flag does nothing for OpenAI ...
    with pytest.raises(ValidationError, match="ADVISORAI_OPENAI_SYNTHETIC_ONLY=true"):
        openai_settings(synthetic_registry, gemini_synthetic_only=True)


def test_the_openai_flag_does_not_open_gemini() -> None:
    with pytest.raises(ValidationError, match="ADVISORAI_GEMINI_SYNTHETIC_ONLY=true"):
        settings(
            ai_provider="gemini",
            gemini_api_key="AIza" + "x" * 35,
            gemini_model="gemini-3.1-flash-lite",
            system_database_url=SYSTEM_URL,
            ai_total_budget_inr=Decimal(5000),
            openai_synthetic_only=True,
        )


def test_the_opt_in_alone_is_not_enough_without_an_enabled_priced_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = synthetic_openai_raw()
    raw["models"]["gpt-6-luna"].update(
        enabled=False, priced=False, input_per_mtok_usd=0, output_per_mtok_usd=0, pricing={}
    )
    for tier in (1, 2, 3):
        raw["routes"]["openai"][tier] = "gpt-6-luna"
    path = write_registry(tmp_path, raw)
    monkeypatch.setattr(config_module, "REPOSITORY_REGISTRY", path)
    with pytest.raises(ValidationError, match="no enabled, priced model"):
        openai_settings(path, openai_synthetic_only=True)


def test_the_opt_in_defaults_to_off_and_is_read_from_the_prefixed_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ADVISORAI_OPENAI_SYNTHETIC_ONLY", raising=False)
    assert settings().openai_synthetic_only is False and settings().synthetic_opt_in is False
    monkeypatch.setenv("ADVISORAI_OPENAI_SYNTHETIC_ONLY", "true")
    assert settings().openai_synthetic_only is True
    assert settings().synthetic_opt_in is False, "the flag counts only for the selected provider (fake here)"


def test_the_default_provider_stays_offline_and_unaffected() -> None:
    s = settings()
    assert s.ai_provider == "fake" and s.openai_synthetic_only is False and s.gemini_synthetic_only is False


# ── factory: defence in depth when Settings is bypassed ───────────────────────────────────────────────────────
def bypassed(registry_file: Path, **kw: object) -> Settings:
    base = Settings.model_construct(
        ai_provider="openai",
        openai_api_key=SecretStr(LUNA_KEY),
        openai_api="responses",
        ai_reasoning_effort="low",
        openai_synthetic_only=False,
        gemini_synthetic_only=False,
        data_mode="synthetic_only",
        system_database_url=SecretStr(SYSTEM_URL),
        ai_total_budget_inr=Decimal(5000),
        ai_models_file=registry_file,
    )
    return base.model_copy(update=kw)


def test_the_factory_refuses_openai_without_the_opt_in_or_in_any_other_data_mode(
    synthetic_registry: Path,
) -> None:
    for kwargs in (
        {"openai_synthetic_only": False, "data_mode": "synthetic_only"},
        {"openai_synthetic_only": True, "data_mode": "real_data"},
        {"openai_synthetic_only": False, "data_mode": "real_data"},
        {"gemini_synthetic_only": True, "data_mode": "synthetic_only"},  # the other provider's flag
    ):
        with pytest.raises(AIConfigError):
            build_gateway(bypassed(synthetic_registry, **kwargs))


class NoSpend:
    """A budget ledger with nothing spent (the factory refuses a live provider without one)."""

    async def total_micro_usd(self) -> int:
        return 0


def test_the_factory_with_the_shipped_registry_builds_openai_only_with_both_conditions() -> None:
    gateway = build_gateway(bypassed(REGISTRY_FILE, openai_synthetic_only=True), spend_reader=NoSpend())
    assert gateway is not None
    for kwargs in (
        {"openai_synthetic_only": False},
        {"openai_synthetic_only": True, "data_mode": "real_data"},
        {"openai_synthetic_only": False, "data_mode": "real_data"},
    ):
        with pytest.raises(AIConfigError):
            build_gateway(bypassed(REGISTRY_FILE, **kwargs), spend_reader=NoSpend())


# ── gateway: allowed, blocked, and no request is ever sent when blocked ───────────────────────────────────────
def openai_gateway(transport: FakeLunaTransport, config: GatewayConfig) -> AIGateway:
    return AIGateway(
        OpenAIProvider(SecretStr(LUNA_KEY), client=httpx.AsyncClient(transport=transport)),
        ModelRegistry.from_dict(synthetic_openai_raw()),
        default_provider="openai",
        config=config,
    )


async def test_openai_with_synthetic_data_and_the_opt_in_runs() -> None:
    transport = FakeLunaTransport()
    gateway = openai_gateway(
        transport,
        GatewayConfig(
            backoff_base_s=0.0, request_timeout_s=2.0, data_mode="synthetic_only", synthetic_test_opt_in=True
        ),
    )
    result = await gateway.invoke(request())
    assert result.provider == "openai" and len(transport.requests) == 1


@pytest.mark.parametrize(
    ("data_mode", "opt_in"),
    [("synthetic_only", False), ("real_data", True), ("real_data", False)],
)
async def test_the_gateway_blocks_openai_and_sends_nothing(data_mode: str, opt_in: bool) -> None:
    transport = FakeLunaTransport()
    gateway = openai_gateway(
        transport, GatewayConfig(backoff_base_s=0.0, data_mode=data_mode, synthetic_test_opt_in=opt_in)
    )
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert caught.value.code == "privacy_policy_blocked" and transport.requests == []


def test_a_synthetic_test_only_state_is_never_verification() -> None:
    policy = ProviderPolicy("openai", zero_retention="synthetic_test_only")
    assert policy.permitted_in("synthetic_only", True) and not policy.permitted_in("real_data", True)
    assert not policy.strictly_verified and not policy.permitted


# ── readiness status ──────────────────────────────────────────────────────────────────────────────────────────
def test_the_status_reports_the_opt_in_without_switching_the_provider() -> None:
    def row(**kw: object) -> Any:
        return {c.name: c for c in activation_checklist(settings(**kw))}

    on = row(openai_synthetic_only=True)
    assert on["openai synthetic testing"].ok is True
    assert on["provider"].ok is False, "the flag is recorded without a provider switch"
    assert row()["openai synthetic testing"].ok is False


def test_the_status_reports_the_opt_in_states_for_a_synthetic_registry(synthetic_registry: Path) -> None:
    def row(**kw: object) -> Any:
        s = settings(ai_models_file=synthetic_registry, **kw)
        return {c.name: c for c in activation_checklist(s)}["openai synthetic testing"]

    assert row().ok is False and "set ADVISORAI_OPENAI_SYNTHETIC_ONLY=true" in row().detail
    on = row(openai_synthetic_only=True)
    assert on.ok is True and "Never for real or patient data" in on.detail
    real = Settings.model_construct(
        ai_models_file=synthetic_registry, openai_synthetic_only=True, data_mode="real_data"
    )
    off = {c.name: c for c in activation_checklist(real)}["openai synthetic testing"]
    assert off.ok is False and "data mode is not synthetic_only" in off.detail


def test_nothing_in_the_status_or_the_errors_leaks_a_key(synthetic_registry: Path) -> None:
    s = openai_settings(synthetic_registry, openai_synthetic_only=True)
    text = " ".join(f"{c.name} {c.detail}" for c in activation_checklist(s))
    assert LUNA_KEY not in text and LUNA_KEY not in repr(s) and LUNA_KEY not in repr(s.model_dump())
