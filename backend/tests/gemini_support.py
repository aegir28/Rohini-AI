"""A safe fake of the Gemini API for tests: an `httpx.MockTransport` that answers in `generateContent` wire format.

Nothing here touches the network and nothing here is a credential: the key is an obvious canary constant. The real
`GeminiProvider` adapter and the real gateway run against it, so request construction, response parsing, error
mapping, retries and accounting are exercised without any Gemini call."""

import json
from collections.abc import Callable
from typing import Any

import httpx
from pydantic import SecretStr

from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.providers.gemini import GeminiProvider
from app.ai.registry import ModelRegistry
from app.ai.usage import AIMetrics, InMemoryUsageSink
from tests.ai_support import GOOD, VERIFIED_FIXTURE, Sleeper, fixture_model, verified_registry_raw

GEMINI_KEY = "AIza-test-canary-" + "g" * 24  # a CANARY: it exists only in tests and is not a credential
GEMINI_MODEL = "gemini-test-model"  # a TEST FIXTURE id: the shipped registry names no Gemini model
GEMINI_IN_USD_PER_MTOK = 0.30  # TEST FIXTURE prices (the shipped registry holds no verified price)
GEMINI_OUT_USD_PER_MTOK = 2.50

Step = httpx.Response | Exception | Callable[[httpx.Request], httpx.Response]


def gemini_body(
    text: str = GOOD,
    *,
    prompt_tokens: int = 1000,
    candidate_tokens: int = 300,
    thought_tokens: int = 100,
    finish: str = "STOP",
    parts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """What `generateContent` returns: one candidate with text parts, and usage metadata. Thinking tokens are
    reported separately from the candidate tokens and are billed as output."""
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": parts if parts is not None else [{"text": text}]},
                "finishReason": finish,
            }
        ],
        "usageMetadata": {
            "promptTokenCount": prompt_tokens,
            "candidatesTokenCount": candidate_tokens,
            "thoughtsTokenCount": thought_tokens,
            "totalTokenCount": prompt_tokens + candidate_tokens + thought_tokens,
        },
        "modelVersion": GEMINI_MODEL,
        "responseId": "resp_gemini_fake_1",
    }


class FakeGeminiTransport(httpx.MockTransport):
    """Scripted answers, in order (the last repeats). Every request is recorded for assertions."""

    def __init__(self, *steps: Step) -> None:
        self.requests: list[httpx.Request] = []
        self._steps: list[Step] = list(steps) or [httpx.Response(200, json=gemini_body())]
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        step = self._steps.pop(0) if len(self._steps) > 1 else self._steps[0]
        if isinstance(step, Exception):
            raise step
        if callable(step):
            return step(request)
        return step

    @property
    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(r.content) for r in self.requests]


def gemini_registry_raw() -> dict[str, Any]:
    """The shipped registry with gemini TEST-verified and a priced, enabled fixture model on every tier. For tests
    of the OPEN path only: the shipped registry keeps Gemini unverified and its model disabled."""
    raw = verified_registry_raw()
    raw["providers"]["gemini"] = {"data_handling": dict(VERIFIED_FIXTURE)}
    for tier in (1, 2, 3):
        raw.setdefault("routes", {}).setdefault("gemini", {})[tier] = GEMINI_MODEL
    raw["models"][GEMINI_MODEL] = fixture_model(
        "gemini", GEMINI_IN_USD_PER_MTOK, GEMINI_OUT_USD_PER_MTOK, max_output_tokens=4096
    )
    return raw


def gemini_synthetic_registry_raw() -> dict[str, Any]:
    """Gemini recorded as `synthetic_test_only` (never verified) with a priced, enabled fixture model: how the
    shipped registry records it, plus a model. For testing the synthetic-only opt-in; no verification evidence
    exists or is needed for this state."""
    raw = gemini_registry_raw()
    raw["providers"]["gemini"] = {"data_handling": {"zero_retention": "synthetic_test_only"}}
    return raw


def gemini_provider(transport: FakeGeminiTransport, **kwargs: Any) -> GeminiProvider:
    return GeminiProvider(SecretStr(GEMINI_KEY), client=httpx.AsyncClient(transport=transport), **kwargs)


def gemini_gateway(
    transport: FakeGeminiTransport,
    *,
    config: GatewayConfig | None = None,
    registry_raw: dict[str, Any] | None = None,
    **provider_kwargs: Any,
) -> tuple[AIGateway, InMemoryUsageSink, Sleeper]:
    sink = InMemoryUsageSink()
    sleeper = Sleeper()
    gateway = AIGateway(
        gemini_provider(transport, **provider_kwargs),
        ModelRegistry.from_dict(registry_raw or gemini_registry_raw()),
        default_provider="gemini",
        config=config or GatewayConfig(backoff_base_s=0.0, request_timeout_s=2.0),
        sink=sink,
        metrics=AIMetrics(),
        sleep=sleeper,
    )
    return gateway, sink, sleeper
