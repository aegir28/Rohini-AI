"""The shipped registry's Gemini 3.1 Flash-Lite entry: exact id, official sources, paid prices for cost accounting, enabled
only under the synthetic-test-only policy, and a configured GEMINI_MODEL that must equal it exactly.

No test here calls Gemini: a mock transport answers, and no key is real."""

from decimal import Decimal

import httpx
import pytest
import yaml
from pydantic import SecretStr, ValidationError

from app.ai.factory import build_gateway
from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.privacy_gate import GateInputs, blockers
from app.ai.providers.fake import FakeProvider
from app.ai.providers.gemini import GeminiProvider
from app.ai.registry import ModelRegistry
from app.ai.types import AIConfigError, ChatMessage, GatewayError, ModelRequest, ProviderRejectedError, Usage
from app.ai.usage import AIMetrics, InMemoryUsageSink
from app.core.config import Settings
from tests.ai_support import REGISTRY_FILE, request
from tests.gemini_support import GEMINI_KEY, FakeGeminiTransport, gemini_body

pytestmark = pytest.mark.anyio
MODEL = "gemini-3.1-flash-lite"
SYSTEM_URL = "postgresql+asyncpg://app_system@localhost/advisorai"
OFFICIAL_PRICING = "https://ai.google.dev/gemini-api/docs/pricing"


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


def synthetic(**kw: object) -> Settings:
    base: dict[str, object] = {
        "ai_provider": "gemini",
        "gemini_api_key": GEMINI_KEY,
        "gemini_model": MODEL,
        "gemini_synthetic_only": True,
        "system_database_url": SYSTEM_URL,
    }
    return settings(**{**base, **kw})


def shipped() -> dict:  # type: ignore[type-arg]
    return yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


# ── what the registry records ────────────────────────────────────────────────────────────────────────────────
def test_every_gemini_tier_routes_to_exactly_gemini_3_1_flash_lite() -> None:
    raw = shipped()
    assert raw["routes"]["gemini"] == {1: MODEL, 2: MODEL, 3: MODEL}
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    for tier in (1, 2, 3):
        assert registry.resolve("gemini", tier).id == MODEL
    assert [m for m, spec in raw["models"].items() if spec["provider"] == "gemini"] == [MODEL], (
        "one Gemini model"
    )
    assert not any(m.startswith("REPLACE_ME_GEMINI") for m in raw["models"])


def test_the_model_carries_the_official_paid_price_source_and_verification_date() -> None:
    spec = ModelRegistry.from_file(REGISTRY_FILE).resolve("gemini", 1)
    assert spec.enabled and spec.priced and spec.currency == "USD"
    assert spec.input_per_mtok_usd == Decimal("0.25") and spec.output_per_mtok_usd == Decimal("1.50")
    assert spec.pricing_source == OFFICIAL_PRICING and spec.pricing_verified_at == "2026-10-07"


def test_the_free_tier_is_not_recorded_as_the_price_and_cost_accounting_uses_the_paid_price() -> None:
    spec = ModelRegistry.from_file(REGISTRY_FILE).resolve("gemini", 1)
    assert spec.input_per_mtok_usd > 0 and spec.output_per_mtok_usd > 0, "a zero price is never recorded"
    # 1M input + 1M output tokens at the paid price: 0.25 + 1.50 = $1.75 = 1,750,000 micro-USD.
    assert spec.cost_micro_usd(Usage(1_000_000, 1_000_000)) == 1_750_000
    text = REGISTRY_FILE.read_text(encoding="utf-8")
    assert "FREE tier" in text and "NOT a production price" in text, "the registry says so in plain words"


def test_the_previous_model_is_gone_and_gemini_has_exactly_one_enabled_model() -> None:
    """gemini-3.6-flash (5 RPM / 20 RPD on the free tier) was replaced; nothing references it any more."""
    raw = shipped()
    assert "gemini-3.6-flash" not in raw["models"]
    assert "gemini-3.6-flash" not in {m for tiers in raw["routes"].values() for m in tiers.values()}
    assert [m for m, spec in raw["models"].items() if spec["provider"] == "gemini" and spec["enabled"]] == [
        MODEL
    ]


def test_the_model_is_enabled_only_because_gemini_is_synthetic_test_only() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    policy = registry.provider_policy("gemini")
    assert policy.synthetic_test_only and not policy.strictly_verified and not policy.permitted
    # Flip the policy to anything else and the registry refuses to load an enabled Gemini model.
    raw = shipped()
    for state in ("unverified", "requestable", "unsuitable"):
        raw["providers"]["gemini"]["data_handling"]["zero_retention"] = state
        with pytest.raises(AIConfigError):
            ModelRegistry.from_dict(raw)


def test_only_gemini_and_the_synthetic_gated_luna_are_enabled_and_luna_has_its_official_price() -> None:
    raw = shipped()
    enabled = {m for m, spec in raw["models"].items() if spec["provider"] != "fake" and spec["enabled"]}
    assert enabled == {MODEL, "gpt-6-luna"}
    luna = raw["models"]["gpt-6-luna"]
    assert luna["enabled"] is True and luna["priced"] is True
    assert luna["pricing"]["pricing_source"].startswith("https://developers.openai.com/")
    assert luna["pricing"]["verified_at"] == "2026-10-10" and luna["pricing"]["currency"] == "USD"
    # ... but only because the provider is recorded synthetic-test-only: it is never verified, never for real data.
    assert raw["providers"]["openai"]["data_handling"]["zero_retention"] == "synthetic_test_only"
    assert raw["routes"]["openai"] == {1: "gpt-6-luna", 2: "gpt-6-luna", 3: "gpt-6-luna"}


# ── GEMINI_MODEL must equal the registry model exactly ───────────────────────────────────────────────────────
def test_the_exact_model_id_is_accepted_at_startup() -> None:
    assert synthetic().gemini_model == MODEL


@pytest.mark.parametrize(
    "wrong",
    [
        "gemini-other-model",
        "gemini-3.1-flash-lite-preview",
        "Gemini-3.1-Flash-Lite",
        "gemini-3.1",
        "gemini-3.1-flash-lite.1",
    ],
)
def test_any_other_model_id_is_refused_at_startup_with_the_registry_model_named(wrong: str) -> None:
    with pytest.raises(ValidationError) as caught:
        synthetic(gemini_model=wrong)
    text = str(caught.value)
    assert "GEMINI_MODEL must equal the model registry/models.yaml routes" in text and MODEL in text
    assert GEMINI_KEY not in text


def test_a_model_id_with_whitespace_or_url_syntax_is_refused_before_the_registry_is_even_asked() -> None:
    for bad in (
        "gemini-3.1-flash-lite ",
        " gemini-3.1-flash-lite",
        "gemini-3.1-flash-lite/../x",
        "gemini-3.1-flash-lite?x=1",
    ):
        with pytest.raises(ValidationError):
            synthetic(gemini_model=bad)


async def test_the_adapter_sends_nothing_when_its_model_is_not_the_registry_model() -> None:
    transport = FakeGeminiTransport()
    provider = GeminiProvider(
        SecretStr(GEMINI_KEY),
        client=httpx.AsyncClient(transport=transport),
        expected_model="gemini-other-model",
    )
    req = ModelRequest(model=MODEL, messages=(ChatMessage("user", "synthetic"),), schema_name="x")
    with pytest.raises(ProviderRejectedError) as caught:
        await provider.complete(req)
    assert caught.value.code == "provider_model_mismatch" and transport.requests == []


# ── the shipped registry through the real gateway (mock transport; no Gemini call) ───────────────────────────
def gateway(
    transport: FakeGeminiTransport, *, data_mode: str, opt_in: bool
) -> tuple[AIGateway, InMemoryUsageSink]:
    sink = InMemoryUsageSink()
    gw = AIGateway(
        GeminiProvider(
            SecretStr(GEMINI_KEY), client=httpx.AsyncClient(transport=transport), expected_model=MODEL
        ),
        ModelRegistry.from_file(REGISTRY_FILE),
        default_provider="gemini",
        config=GatewayConfig(
            backoff_base_s=0.0, request_timeout_s=2.0, data_mode=data_mode, synthetic_test_opt_in=opt_in
        ),
        sink=sink,
        metrics=AIMetrics(),
    )
    return gw, sink


async def test_synthetic_data_with_the_opt_in_runs_the_exact_model_and_counts_the_paid_price() -> None:
    transport = FakeGeminiTransport(
        httpx.Response(200, json=gemini_body(prompt_tokens=2000, candidate_tokens=500, thought_tokens=300))
    )
    gw, sink = gateway(transport, data_mode="synthetic_only", opt_in=True)
    result = await gw.invoke(request())
    assert result.provider == "gemini" and result.model == MODEL
    assert transport.requests[0].url.path.endswith(f"/models/{MODEL}:generateContent")
    # 2,000 in x $0.25 + 800 out x $1.50 = $0.5e-3 + $1.2e-3 = $0.0017 = 1,700 micro-USD, never zero.
    assert result.cost_micro_usd == 1_700 and sink.records[-1].cost_micro_usd == 1_700


@pytest.mark.parametrize(
    ("data_mode", "opt_in"), [("synthetic_only", False), ("real_data", True), ("real_data", False)]
)
async def test_without_the_opt_in_or_with_real_data_nothing_is_sent(data_mode: str, opt_in: bool) -> None:
    transport = FakeGeminiTransport()
    gw, _ = gateway(transport, data_mode=data_mode, opt_in=opt_in)
    with pytest.raises(GatewayError) as caught:
        await gw.invoke(request())
    assert caught.value.code == "privacy_policy_blocked" and transport.requests == []


# ── the defaults and the real-data gate ──────────────────────────────────────────────────────────────────────
def test_the_fake_provider_is_still_the_default() -> None:
    s = settings()
    assert s.ai_provider == "fake" and s.gemini_synthetic_only is False and s.data_mode == "synthetic_only"
    assert isinstance(
        __import__("app.ai.factory", fromlist=["build_provider"]).build_provider(s), FakeProvider
    )


def test_gemini_without_the_opt_in_is_still_refused_even_with_the_right_model() -> None:
    with pytest.raises(ValidationError, match="available only for synthetic testing"):
        synthetic(gemini_synthetic_only=False)


@pytest.mark.parametrize("flag", [True, False])
def test_real_data_mode_stays_blocked_for_gemini(flag: bool) -> None:
    with pytest.raises(ValidationError, match="available only for synthetic testing"):
        synthetic(data_mode="real_data", gemini_synthetic_only=flag)
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    found = blockers(GateInputs("real_data", "gemini", True, True), registry)
    assert "active_provider_not_verified" in found
    assert any(b.startswith("task_uses_unverified_provider") for b in found)
    with pytest.raises(AIConfigError):
        build_gateway(synthetic().model_copy(update={"data_mode": "real_data"}))
