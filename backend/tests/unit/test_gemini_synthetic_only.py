"""Gemini may run ONLY for synthetic data, and only when the deployment opts in explicitly.

Three things must all hold: the registry records the provider as `synthetic_test_only`, the data mode is
`synthetic_only`, and `ADVISORAI_GEMINI_SYNTHETIC_ONLY=true`. Anything else is refused, loudly, at startup, in the
factory and in the gateway. No test here calls Gemini (a mock transport answers) and no key is real."""

from decimal import Decimal

import pytest
from pydantic import SecretStr, ValidationError

from app.ai.factory import build_gateway, build_provider
from app.ai.gateway import GatewayConfig
from app.ai.privacy_gate import GateInputs, blockers, require_permitted_provider
from app.ai.providers.fake import FakeProvider
from app.ai.registry import ModelRegistry, ProviderPolicy
from app.ai.smoke import smoke
from app.ai.status import activation_checklist
from app.ai.types import AIConfigError, GatewayError
from app.core.config import Settings
from tests.ai_support import REGISTRY_FILE, request, verified_registry_raw
from tests.gemini_support import (
    GEMINI_KEY,
    GEMINI_MODEL,
    FakeGeminiTransport,
    gemini_gateway,
    gemini_synthetic_registry_raw,
)
from tests.luna_support import FakeLunaTransport, luna_gateway

pytestmark = pytest.mark.anyio
SYSTEM_URL = "postgresql+asyncpg://app_system@localhost/advisorai"
SYNTHETIC_ONLY_MESSAGE = "available only for synthetic testing"


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


def gemini_settings(**kw: object) -> Settings:
    base: dict[str, object] = {
        "ai_provider": "gemini",
        "gemini_api_key": GEMINI_KEY,
        "gemini_model": "gemini-3.1-flash-lite",  # must equal the shipped registry's model
        "system_database_url": SYSTEM_URL,
    }
    return settings(**{**base, **kw})


# ── the rule, as a matrix ────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("data_mode", "opt_in", "allowed"),
    [
        ("synthetic_only", True, True),  # the only way in
        ("synthetic_only", False, False),  # no opt-in
        ("real_data", True, False),  # real data, even with the flag
        ("real_data", False, False),
        ("unknown", True, False),  # an unknown data mode is never synthetic
        ("", True, False),
        (None, True, False),
    ],
)
def test_the_policy_allows_a_synthetic_test_only_provider_in_exactly_one_configuration(
    data_mode: str | None, opt_in: bool, allowed: bool
) -> None:
    policy = ProviderPolicy("gemini", zero_retention="synthetic_test_only")
    assert policy.permitted_in(data_mode, opt_in) is allowed
    assert policy.strictly_verified is False and policy.permitted is False, "it is never verified"


def test_no_other_state_gains_the_exception() -> None:
    for state in ("unverified", "requestable", "unsuitable"):
        policy = ProviderPolicy("x", zero_retention=state)
        assert not policy.permitted_in("synthetic_only", True), state
    assert ProviderPolicy("fake", zero_retention="not_applicable").permitted_in("synthetic_only", False)
    assert ProviderPolicy("p", zero_retention="verified").permitted_in("real_data", False)


# ── startup (Settings) ───────────────────────────────────────────────────────────────────────────────────────
def test_gemini_with_synthetic_data_and_the_flag_is_allowed() -> None:
    s = gemini_settings(gemini_synthetic_only=True)
    assert s.ai_provider == "gemini" and s.data_mode == "synthetic_only" and s.gemini_synthetic_only is True


def test_gemini_without_the_flag_is_blocked_with_a_clear_message() -> None:
    for flag in ({}, {"gemini_synthetic_only": False}):
        with pytest.raises(ValidationError) as caught:
            gemini_settings(**flag)
        text = str(caught.value)
        assert SYNTHETIC_ONLY_MESSAGE in text and "ADVISORAI_GEMINI_SYNTHETIC_ONLY=true" in text
        assert "never allowed for real or patient data" in text
        assert GEMINI_KEY not in text, "the error never echoes the key"


@pytest.mark.parametrize("flag", [True, False])
def test_gemini_with_real_data_mode_is_blocked_whatever_the_flag(flag: bool) -> None:
    with pytest.raises(ValidationError) as caught:
        gemini_settings(data_mode="real_data", gemini_synthetic_only=flag)
    assert SYNTHETIC_ONLY_MESSAGE in str(caught.value) and GEMINI_KEY not in str(caught.value)


def test_the_default_configuration_stays_blocked_and_the_fake_is_still_the_default() -> None:
    s = settings()
    assert s.ai_provider == "fake" and s.gemini_synthetic_only is False and s.data_mode == "synthetic_only"
    assert isinstance(build_provider(s), FakeProvider)


def test_the_flag_is_read_from_the_prefixed_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADVISORAI_GEMINI_SYNTHETIC_ONLY", raising=False)
    assert settings().gemini_synthetic_only is False
    monkeypatch.setenv("ADVISORAI_GEMINI_SYNTHETIC_ONLY", "true")
    assert settings().gemini_synthetic_only is True


def test_the_flag_does_not_open_any_other_provider() -> None:
    """Gemini's flag changes nothing for OpenAI (GPT-6 Luna): it has its own flag, ADVISORAI_OPENAI_SYNTHETIC_ONLY."""
    with pytest.raises(ValidationError, match="ADVISORAI_OPENAI_SYNTHETIC_ONLY=true"):
        settings(
            ai_provider="openai",
            openai_api_key="sk-" + "x" * 40,
            system_database_url=SYSTEM_URL,
            gemini_synthetic_only=True,
        )


def test_the_shipped_registry_records_gemini_as_synthetic_test_only_never_verified() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    policy = registry.provider_policy("gemini")
    assert policy.synthetic_test_only and not policy.strictly_verified and not policy.permitted
    assert policy.privacy_status == "unverified" and policy.zdr_status != "approved"
    assert {m.id for m in registry.configured("gemini")} == {"gemini-3.1-flash-lite"}, (
        "enabled only under that policy"
    )
    # In the real-data check it counts as unverified: the exception never reaches real data.
    found = blockers(
        GateInputs("real_data", "gemini", total_budget_inr_positive=True, system_database_configured=True),
        registry,
    )
    assert "active_provider_not_verified" in found


# ── factory (defence in depth: the factory refuses even when Settings is bypassed) ───────────────────────────
def bypassed(**kw: object) -> Settings:
    base = Settings.model_construct(
        ai_provider="gemini",
        gemini_api_key=SecretStr(GEMINI_KEY),
        gemini_model=GEMINI_MODEL,
        gemini_synthetic_only=False,
        data_mode="synthetic_only",
        system_database_url=SecretStr(SYSTEM_URL),
        ai_total_budget_inr=Decimal(5000),
        ai_models_file=REGISTRY_FILE,
    )
    return base.model_copy(update=kw)


def test_the_factory_refuses_gemini_without_the_opt_in_or_in_any_other_data_mode() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    for kwargs in (
        {"gemini_synthetic_only": False, "data_mode": "synthetic_only"},
        {"gemini_synthetic_only": True, "data_mode": "real_data"},
        {"gemini_synthetic_only": False, "data_mode": "real_data"},
    ):
        with pytest.raises(AIConfigError):
            build_gateway(bypassed(**kwargs))
    with pytest.raises(AIConfigError) as caught:
        require_permitted_provider("gemini", registry, data_mode="synthetic_only", synthetic_opt_in=False)
    assert caught.value.code == "provider_synthetic_testing_only"
    # Called the old way (no data mode, no opt-in) it can never pass: existing callers keep today's behaviour.
    with pytest.raises(AIConfigError):
        require_permitted_provider("gemini", registry)
    with pytest.raises(AIConfigError) as other:  # OpenAI is synthetic-test-only too: no opt-in, no way in
        require_permitted_provider("openai", registry, data_mode="synthetic_only", synthetic_opt_in=False)
    assert other.value.code == "provider_synthetic_testing_only"
    with pytest.raises(AIConfigError):
        require_permitted_provider("openai", registry, data_mode="real_data", synthetic_opt_in=True)
    require_permitted_provider("gemini", registry, data_mode="synthetic_only", synthetic_opt_in=True)
    require_permitted_provider("fake", registry)


# ── gateway: allowed, blocked, and no request is ever sent when blocked ──────────────────────────────────────
async def test_gemini_with_synthetic_data_and_the_opt_in_runs() -> None:
    transport = FakeGeminiTransport()
    gateway, sink, _ = gemini_gateway(
        transport,
        registry_raw=gemini_synthetic_registry_raw(),
        config=GatewayConfig(
            backoff_base_s=0.0, request_timeout_s=2.0, data_mode="synthetic_only", synthetic_test_opt_in=True
        ),
    )
    result = await gateway.invoke(request())
    assert result.provider == "gemini" and result.output.headline == "ok" and len(transport.requests) == 1
    assert sink.records[-1].outcome == "success"


@pytest.mark.parametrize(
    ("data_mode", "opt_in"),
    [("synthetic_only", False), ("real_data", True), ("real_data", False)],
)
async def test_the_gateway_blocks_gemini_and_sends_nothing(data_mode: str, opt_in: bool) -> None:
    transport = FakeGeminiTransport()
    gateway, _, _ = gemini_gateway(
        transport,
        registry_raw=gemini_synthetic_registry_raw(),
        config=GatewayConfig(backoff_base_s=0.0, data_mode=data_mode, synthetic_test_opt_in=opt_in),
    )
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert caught.value.code == "privacy_policy_blocked" and transport.requests == []


def test_an_unknown_data_mode_cannot_even_build_a_gateway_configuration() -> None:
    with pytest.raises(AIConfigError):
        GatewayConfig(data_mode="staging", synthetic_test_opt_in=True)


# ── the other providers are unaffected ───────────────────────────────────────────────────────────────────────
async def test_the_fake_provider_still_works_offline() -> None:
    lines = await smoke(Settings(environment="test", _env_file=None))
    assert lines[0].startswith("ok: provider=fake")


async def test_gpt_6_luna_still_works_through_the_same_gateway() -> None:
    gateway, _, _ = luna_gateway(FakeLunaTransport())
    result = await gateway.invoke(request())
    assert result.provider == "openai" and result.model == "gpt-6-luna"


async def test_the_existing_verified_provider_path_is_unchanged() -> None:
    """A verified test provider still passes without any opt-in, and real data still needs `strictly_verified`."""
    raw = verified_registry_raw()
    registry = ModelRegistry.from_dict(raw)
    assert registry.provider_policy("openai").permitted_in("synthetic_only", False)
    assert registry.provider_policy("openai").permitted_in("real_data", False)
    assert not registry.provider_policy("gemini").permitted_in("synthetic_only", False)


# ── readiness status ─────────────────────────────────────────────────────────────────────────────────────────
def test_the_status_says_gemini_is_synthetic_testing_only_in_every_state() -> None:
    blocked = {c.name: c for c in activation_checklist(settings())}["gemini synthetic testing"]
    assert blocked.ok is False
    assert "Gemini: Synthetic testing only" in blocked.detail and "Blocked" in blocked.detail
    assert "set ADVISORAI_GEMINI_SYNTHETIC_ONLY=true" in blocked.detail

    real = {c.name: c for c in activation_checklist(Settings.model_construct(data_mode="real_data"))}[
        "gemini synthetic testing"
    ]
    assert real.ok is False and "data mode is not synthetic_only" in real.detail

    # The opt-in is recorded without a provider switch: the status reads the flag, it never enables anything.
    on = {c.name: c for c in activation_checklist(settings(gemini_synthetic_only=True))}[
        "gemini synthetic testing"
    ]
    assert on.ok is True and "Gemini: Synthetic testing only" in on.detail and "Allowed here" in on.detail
    assert "Never for real or patient data" in on.detail


def test_nothing_in_the_status_or_the_errors_leaks_a_key() -> None:
    s = gemini_settings(gemini_synthetic_only=True)
    text = " ".join(f"{c.name} {c.detail}" for c in activation_checklist(s))
    assert GEMINI_KEY not in text
    assert GEMINI_KEY not in repr(s) and GEMINI_KEY not in repr(s.model_dump())
