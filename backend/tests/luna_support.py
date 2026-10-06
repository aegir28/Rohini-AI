"""A safe fake of GPT-6 Luna for tests: an `httpx.MockTransport` that answers in the Responses API wire format.

Nothing here touches the network and nothing here is a credential: the key is an obvious canary constant. The
real `OpenAIProvider` adapter and the real gateway run against it, so request construction, response parsing, error
mapping, retries and accounting are exercised without any provider call."""

import json
from collections.abc import Callable
from typing import Any

import httpx
from pydantic import SecretStr

from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.providers.openai import OpenAIProvider
from app.ai.registry import ModelRegistry
from app.ai.usage import AIMetrics, InMemoryUsageSink
from tests.ai_support import GOOD, Sleeper, fixture_model, verified_registry_raw

LUNA_KEY = "sk-luna-test-canary-" + "k" * 24  # a CANARY: it exists only in tests and is not a credential
LUNA_MODEL = "gpt-6-luna"
LUNA_IN_USD_PER_MTOK = 0.10  # TEST FIXTURE prices (the shipped registry holds no verified price)
LUNA_OUT_USD_PER_MTOK = 0.50

Step = httpx.Response | Exception | Callable[[httpx.Request], httpx.Response]


def luna_body(
    text: str = GOOD,
    *,
    input_tokens: int = 1000,
    output_tokens: int = 400,
    reasoning_tokens: int = 150,
    status: str = "completed",
) -> dict[str, Any]:
    """What the Responses API returns: a reasoning item, then a message; `output_tokens` already includes the
    reasoning tokens (they are billed as output)."""
    return {
        "id": "resp_luna_fake_1",
        "model": "gpt-6-luna-fake",
        "status": status,
        "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [{"type": "output_text", "text": text}]},
        ],
        "usage": {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "output_tokens_details": {"reasoning_tokens": reasoning_tokens},
        },
    }


class FakeLunaTransport(httpx.MockTransport):
    """Scripted answers, in order (the last repeats). Every request is recorded for assertions."""

    def __init__(self, *steps: Step) -> None:
        self.requests: list[httpx.Request] = []
        self._steps: list[Step] = list(steps) or [httpx.Response(200, json=luna_body())]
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


def luna_registry_raw() -> dict[str, Any]:
    """The shipped registry with openai TEST-verified and `gpt-6-luna` enabled and priced at fixture prices. The
    shipped registry keeps `gpt-6-luna` disabled and unpriced; this exists to test the OPEN path only."""
    raw = verified_registry_raw()
    for tier in (1, 2, 3):
        raw["routes"]["openai"][tier] = LUNA_MODEL
    raw["models"][LUNA_MODEL] = fixture_model(
        "openai", LUNA_IN_USD_PER_MTOK, LUNA_OUT_USD_PER_MTOK, max_output_tokens=4096
    )
    return raw


def luna_provider(transport: FakeLunaTransport, **kwargs: Any) -> OpenAIProvider:
    return OpenAIProvider(SecretStr(LUNA_KEY), client=httpx.AsyncClient(transport=transport), **kwargs)


def luna_gateway(
    transport: FakeLunaTransport,
    *,
    config: GatewayConfig | None = None,
    **provider_kwargs: Any,
) -> tuple[AIGateway, InMemoryUsageSink, Sleeper]:
    sink = InMemoryUsageSink()
    sleeper = Sleeper()
    gateway = AIGateway(
        luna_provider(transport, **provider_kwargs),
        ModelRegistry.from_dict(luna_registry_raw()),
        default_provider="openai",
        config=config or GatewayConfig(backoff_base_s=0.0, request_timeout_s=2.0),
        sink=sink,
        metrics=AIMetrics(),
        sleep=sleeper,
    )
    return gateway, sink, sleeper
