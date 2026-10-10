"""Attempts to bypass the privacy gate. Every one must fail closed.

The rule under test: a provider other than the offline fake can be used ONLY if the repository's own
registry/models.yaml holds its complete verification record. There is no setting, environment variable,
environment name or alternative registry file that relaxes that, for synthetic data or otherwise."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import SecretStr, ValidationError

from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment
from app.ai.providers.fake import FakeProvider
from app.ai.registry import ModelRegistry
from app.ai.types import GatewayError
from app.core.config import Settings
from tests.ai_support import (
    REGISTRY_FILE,
    VERIFIED_FIXTURE,
    Summary,
    verified_registry_raw,
    write_registry,
)

pytestmark = pytest.mark.anyio
KEY = "sk-bypass-canary-" + "b" * 24
SYSTEM_DB = "postgresql+asyncpg://app_system:pw2@db.example:5432/postgres"
REPO = Path(__file__).resolve().parents[3]


def real_provider_env(monkeypatch: pytest.MonkeyPatch, **extra: str) -> None:
    for name, value in {
        "ADVISORAI_AI_PROVIDER": "openai",
        "OPENAI_API_KEY": KEY,
        "ADVISORAI_SYSTEM_DATABASE_URL": SYSTEM_DB,
        **extra,
    }.items():
        monkeypatch.setenv(name, value)


def build() -> Settings:
    return Settings(_env_file=None)


# ── environment variables ───────────────────────────────────────────────────────────────────────────
def test_a_real_provider_with_a_key_is_refused_while_the_registry_does_not_verify_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_provider_env(monkeypatch)
    with pytest.raises(ValidationError, match=r"not verified|available only for synthetic testing"):
        build()


def test_the_old_allow_unverified_synthetic_policy_is_gone_and_fails_loudly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ADVISORAI_AI_PRIVACY_POLICY", "allow_unverified_synthetic")
    with pytest.raises(ValidationError):
        build()
    real_provider_env(monkeypatch)
    with pytest.raises(ValidationError):
        build()


@pytest.mark.parametrize(
    "name",
    [
        "ADVISORAI_ALLOW_UNVERIFIED_PROVIDER",
        "ADVISORAI_ALLOW_UNVERIFIED_SYNTHETIC",
        "ADVISORAI_ALLOW_REAL_PROVIDER",
        "ADVISORAI_ALLOW_REAL_PROVIDER_CALLS",
        "ADVISORAI_AI_ALLOW_UNVERIFIED",
        "ADVISORAI_AI_SKIP_PRIVACY_CHECK",
        "ADVISORAI_AI_BYPASS_PRIVACY_GATE",
        "ADVISORAI_UNSAFE_PROVIDER_OK",
        "ADVISORAI_AI_PROVIDER_VERIFIED",
        "ADVISORAI_AI_ZERO_RETENTION",
        "ALLOW_UNVERIFIED_PROVIDER",
        "ALLOW_REAL_PROVIDER",
    ],
)
def test_no_environment_variable_can_switch_the_check_off(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    real_provider_env(monkeypatch, **{name: "true"})
    with pytest.raises(ValidationError, match=r"not verified|available only for synthetic testing"):
        build()


def test_there_is_no_setting_whose_name_suggests_a_bypass() -> None:
    suspicious = [
        field
        for field in Settings.model_fields
        if any(word in field for word in ("allow", "bypass", "skip", "unsafe", "unverified", "override"))
    ]
    assert suspicious == []


@pytest.mark.parametrize("environment", ["local", "test", "production"])
def test_pointing_the_backend_at_another_registry_file_cannot_verify_a_provider(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, environment: str
) -> None:
    """A registry file somebody wrote that claims complete evidence is exactly what must not be believed just
    because an environment variable names it."""
    permissive = write_registry(tmp_path, verified_registry_raw())
    real_provider_env(
        monkeypatch, ADVISORAI_AI_MODELS_FILE=str(permissive), ADVISORAI_ENVIRONMENT=environment
    )
    with pytest.raises(ValidationError, match="no redirection"):
        build()


def test_real_data_mode_by_environment_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADVISORAI_DATA_MODE", "real_data")
    with pytest.raises(ValidationError, match="privacy gate"):
        build()
    real_provider_env(monkeypatch, ADVISORAI_DATA_MODE="real_data")
    with pytest.raises(ValidationError):
        build()


def test_synthetic_data_is_not_a_reason_to_accept_an_unverified_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_provider_env(monkeypatch, ADVISORAI_DATA_MODE="synthetic_only")
    with pytest.raises(ValidationError, match=r"not verified|available only for synthetic testing"):
        build()


def test_the_default_configuration_is_the_offline_fake_and_stays_that_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ADVISORAI_ALLOW_UNVERIFIED_PROVIDER", "true")
    s = build()
    assert s.ai_provider == "fake" and s.openai_api_key is None


# ── the registry file and the gateway ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "tamper",
    [
        {"zero_retention": "verified"},  # a bare flip: no evidence at all
        {**VERIFIED_FIXTURE, "approval_reference": ""},
        {**VERIFIED_FIXTURE, "approval_reference": None},
        {**VERIFIED_FIXTURE, "zdr_status": "requestable"},
        {**VERIFIED_FIXTURE, "verification_source": ""},
    ],
)
def test_flipping_a_provider_to_verified_without_the_evidence_does_not_load(tamper: dict[str, Any]) -> None:
    raw = verified_registry_raw()
    raw["providers"]["openai"] = {"data_handling": tamper}
    with pytest.raises(Exception, match="model_registry_invalid"):
        ModelRegistry.from_dict(raw)


def test_the_gateway_has_no_policy_argument_to_relax() -> None:
    with pytest.raises(TypeError):
        GatewayConfig(privacy_policy="allow_unverified_synthetic")  # type: ignore[call-arg]


async def test_an_unverified_provider_in_a_hand_built_gateway_is_still_refused_per_call() -> None:
    from unittest.mock import patch

    raw = verified_registry_raw()
    raw["providers"]["openai"] = {"data_handling": {"zero_retention": "requestable"}}
    with patch("app.ai.registry._check_models_against_providers"):
        registry = ModelRegistry.from_dict(raw)
    provider = FakeProvider(name="openai")
    gateway = AIGateway(provider, registry, default_provider="openai")
    with pytest.raises(GatewayError) as blocked:
        await gateway.invoke(
            GatewayRequest(schema=Summary, system="s", segments=[PromptSegment("x", "free_text")])
        )
    assert blocked.value.code == "privacy_policy_blocked" and provider.requests == []


# ── what the repository ships ───────────────────────────────────────────────────────────────────────
def test_the_shipped_registry_verifies_no_provider_and_enables_no_real_model() -> None:
    """If this fails, someone changed the registry. That is only legitimate WITH official evidence (docs/provider-
    research.md lists exactly what), and this test must then be updated in the same change, on purpose."""
    raw: dict[str, Any] = yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8"))
    for name, entry in raw["providers"].items():
        handling = entry["data_handling"]
        if name == "fake":
            assert handling["zero_retention"] == "not_applicable"
            continue
        assert handling["zero_retention"] != "verified", name
        for field in ("privacy_status", "retention_status", "training_status"):
            assert handling.get(field, "unverified") == "unverified", (name, field)
        assert handling.get("zdr_status", "unverified") in ("unverified", "requestable", "not_available")
        for field in ("verification_source", "verified_at", "approval_reference"):
            assert not handling.get(field), (name, field)
    for mid, model in raw["models"].items():
        if model["provider"] == "fake":
            continue
        if raw["providers"][model["provider"]]["data_handling"]["zero_retention"] == "synthetic_test_only":
            # The narrow, recorded exceptions (Gemini, OpenAI/Luna): enabled and priced for SYNTHETIC testing only,
            # with an official price source and date. The provider is still never verified (asserted above).
            assert model["pricing"]["pricing_source"].startswith("https://"), mid
            assert model["pricing"]["verified_at"], mid
            assert (model["provider"], mid) in {
                ("gemini", "gemini-3.1-flash-lite"),
                ("openai", "gpt-6-luna"),
            }, mid
            continue
        assert model["enabled"] is False and model["priced"] is False, mid
        assert model["input_per_mtok_usd"] == 0 and model["output_per_mtok_usd"] == 0, mid
        assert not (model.get("pricing") or {}).get("pricing_source"), mid


def test_no_code_or_config_mentions_an_unverified_shortcut() -> None:
    needles = ("allow_unverified", "ALLOW_UNVERIFIED")
    roots = [REPO / "backend" / "app", REPO / "registry", REPO / "n8n", REPO / "frontend" / "src"]
    files = [REPO / "backend" / ".env.example"]
    for root in roots:
        files += [
            p
            for p in root.rglob("*")
            if p.is_file() and p.suffix in {".py", ".yaml", ".yml", ".json", ".ts", ".tsx"}
        ]
    offenders = [
        str(p.relative_to(REPO)) for p in files if any(n in p.read_text(errors="ignore") for n in needles)
    ]
    assert offenders == []


def test_the_secret_type_is_used_for_the_provider_key() -> None:
    s = Settings(_env_file=None, openai_api_key=KEY)
    assert isinstance(s.openai_api_key, SecretStr) and KEY not in repr(s)
