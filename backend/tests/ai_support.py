"""Shared helpers for the AI tests: a tiny output schema, a gateway wired to the fake provider, a no-wait sleep."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.registry import ModelRegistry
from app.ai.types import CallContext
from app.ai.usage import AIMetrics, InMemoryUsageSink
from app.audit.writer import AuditAction

REGISTRY_FILE = Path(__file__).resolve().parents[2] / "registry" / "models.yaml"


class Summary(BaseModel):
    """A neutral output schema for infrastructure tests. It is not a clinical contract."""

    headline: str
    items: list[str]


GOOD = json.dumps({"headline": "ok", "items": ["a", "b"]})


class RecordingAudit:
    def __init__(self) -> None:
        self.events: list[tuple[AuditAction, dict[str, Any]]] = []

    async def record_completed(self, action: AuditAction, **kwargs: Any) -> None:
        self.events.append((action, kwargs))


class Sleeper:
    """Records requested sleeps instead of waiting, so retry tests are instant and exact."""

    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)


def make_gateway(
    provider: FakeProvider | None = None,
    *,
    config: GatewayConfig | None = None,
    audit: RecordingAudit | None = None,
) -> tuple[AIGateway, FakeProvider, InMemoryUsageSink, Sleeper]:
    provider = provider or FakeProvider()
    sink = InMemoryUsageSink()
    sleeper = Sleeper()
    gateway = AIGateway(
        provider,
        ModelRegistry.from_file(REGISTRY_FILE),
        config=config or GatewayConfig(),
        sink=sink,
        audit=audit,
        metrics=AIMetrics(),
        sleep=sleeper,
    )
    return gateway, provider, sink, sleeper


def request(
    *segments: PromptSegment,
    tier: int = 1,
    context: CallContext | None = None,
    known: tuple[str, ...] = (),
) -> GatewayRequest[Summary]:
    return GatewayRequest(
        schema=Summary,
        system="Return the requested JSON.",
        segments=segments or (PromptSegment("synthetic text", "free_text"),),
        tier=tier,
        context=context or CallContext(purpose="test.step"),
        known_identifiers=known,
    )


def step(text: str = GOOD, **kwargs: Any) -> FakeStep:
    return FakeStep(text=text, **kwargs)


# ── registry fixtures (TEST ONLY) ────────────────────────────────────────────────────────────────────────────────
# A provider "verified" with COMPLETE evidence. Every value is an obvious placeholder (`example.invalid`,
# `TEST-FIXTURE-ONLY`): nothing like it exists in registry/models.yaml, where no provider is verified.
VERIFIED_FIXTURE: dict[str, Any] = {
    "zero_retention": "verified",
    "privacy_status": "verified",
    "retention_status": "zero_retention_verified",
    "training_status": "no_training_verified",
    "zdr_status": "approved",
    "verification_source": "https://example.invalid/test-fixture/privacy",
    "verified_at": "2026-01-01",
    "approval_reference": "TEST-FIXTURE-ONLY",
    "source": "https://example.invalid/test-fixture/privacy",
    "checked_on": "2026-01-01",
}
PRICING_FIXTURE: dict[str, Any] = {
    "currency": "USD",
    "pricing_source": "https://example.invalid/test-fixture/pricing",
    "verified_at": "2026-01-01",
}


def fixture_model(provider: str, in_price: float = 1.0, out_price: float = 4.0, **kw: Any) -> dict[str, Any]:
    """A priced, enabled model of a (test-)verified provider, with its pricing record."""
    return {
        "provider": provider,
        "enabled": True,
        "priced": True,
        "input_per_mtok_usd": in_price,
        "output_per_mtok_usd": out_price,
        "max_output_tokens": 2048,
        "pricing": dict(PRICING_FIXTURE),
        **kw,
    }


def verified_registry_raw() -> dict[str, Any]:
    """The shipped registry with openai TEST-verified and three priced, enabled fixture models. For tests of the
    gate's OPEN path only. Nothing like it is in registry/models.yaml."""
    import copy

    import yaml

    raw: dict[str, Any] = copy.deepcopy(yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8")))
    raw["providers"]["openai"] = {"data_handling": dict(VERIFIED_FIXTURE)}
    for placeholder in [m for m in raw["models"] if m.startswith("REPLACE_ME")]:
        del raw["models"][placeholder]
    raw["routes"].pop("gemini", None)  # its routes name a placeholder model that was just removed
    for tier in (1, 2, 3):
        raw["routes"]["openai"][tier] = f"test-fixture-model-{tier}"
        raw["models"][f"test-fixture-model-{tier}"] = fixture_model(
            "openai", 1.0, 2.0, max_output_tokens=4096
        )
    return raw


def write_registry(directory: Path, raw: dict[str, Any]) -> Path:
    import yaml

    path = directory / "models.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


WIRE_KEY = "sk-wire-test-canary-" + "c" * 24  # a CANARY: it exists only in tests and is not a credential


def wire_gateway(  # type: ignore[no-untyped-def]
    server,
    *,
    sink=None,
    guard=None,
    config=None,
    registry_raw: dict[str, Any] | None = None,
    key: str = WIRE_KEY,
    client=None,
):
    """The REAL adapter and the REAL gateway against the local wire server (NOT a real provider)."""
    from pydantic import SecretStr

    from app.ai.gateway import AIGateway, GatewayConfig
    from app.ai.providers.openai import OpenAIProvider
    from app.ai.registry import ModelRegistry
    from app.ai.usage import AIMetrics, InMemoryUsageSink

    sink = sink or InMemoryUsageSink()
    gateway = AIGateway(
        OpenAIProvider(SecretStr(key), base_url=server.base_url, client=client),
        ModelRegistry.from_dict(registry_raw or verified_registry_raw()),
        default_provider="openai",
        config=config or GatewayConfig(backoff_base_s=0.0, request_timeout_s=2.0),
        sink=sink,
        guard=guard,
        metrics=AIMetrics(),
    )
    return gateway, sink
