"""GPT-6 Luna integration skeleton: the real adapter and the real gateway against a FAKE Luna (a mock transport).

No network, no key, no provider call. These tests prove the adapter is ready for the Responses API; they do not
prove the live API accepts the request, and the provider stays disabled until ZDR is approved."""

import dataclasses
import logging

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.ai.factory import build_gateway, build_provider
from app.ai.gateway import GatewayConfig
from app.ai.providers.openai import OpenAIProvider
from app.ai.registry import ModelRegistry
from app.ai.types import (
    AIConfigError,
    ChatMessage,
    GatewayError,
    ModelRequest,
    ProviderAmbiguousError,
    ProviderError,
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.core.config import Settings
from tests.ai_support import GOOD, REGISTRY_FILE, Summary, request
from tests.luna_support import (
    LUNA_IN_USD_PER_MTOK,
    LUNA_KEY,
    LUNA_MODEL,
    LUNA_OUT_USD_PER_MTOK,
    FakeLunaTransport,
    luna_body,
    luna_gateway,
    luna_provider,
)

pytestmark = pytest.mark.anyio

REQ = ModelRequest(
    model=LUNA_MODEL,
    messages=(ChatMessage("system", "sys"), ChatMessage("user", "synthetic text")),
    response_schema=Summary.model_json_schema(),
    schema_name="Summary",
    max_output_tokens=300,
    timeout_s=5,
)


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


# ── request construction ─────────────────────────────────────────────────────────────────────────────────────
async def test_the_request_targets_the_responses_api_with_luna_schema_and_store_false() -> None:
    transport = FakeLunaTransport()
    await luna_provider(transport, reasoning_effort="low").complete(REQ)
    (http,) = transport.requests
    (body,) = transport.bodies
    assert http.method == "POST" and str(http.url) == "https://api.openai.com/v1/responses"
    assert http.headers["authorization"] == f"Bearer {LUNA_KEY}"
    assert body["model"] == "gpt-6-luna" and body["store"] is False and body["max_output_tokens"] == 300
    assert body["input"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "synthetic text"},
    ]
    fmt = body["text"]["format"]
    assert fmt["type"] == "json_schema" and fmt["name"] == "Summary"
    assert fmt["schema"]["properties"].keys() == {"headline", "items"}
    assert LUNA_KEY not in http.content.decode(), "the key travels in the header only, never in the body"


async def test_reasoning_effort_comes_from_config_and_can_be_overridden_or_omitted() -> None:
    sent: list[object] = []
    for kwargs, req in [
        ({"reasoning_effort": "medium"}, REQ),
        ({"reasoning_effort": "medium"}, dataclasses.replace(REQ, reasoning_effort="high")),
        ({"reasoning_effort": "none"}, REQ),
        ({}, REQ),
    ]:
        transport = FakeLunaTransport()
        await luna_provider(transport, **kwargs).complete(req)
        sent.append(transport.bodies[0].get("reasoning"))
    assert sent == [{"effort": "medium"}, {"effort": "high"}, None, None]


def test_the_default_reasoning_effort_is_one_setting_not_scattered() -> None:
    assert settings().ai_reasoning_effort == "low"
    assert settings(ai_reasoning_effort="high").ai_reasoning_effort == "high"
    with pytest.raises(ValidationError):
        settings(ai_reasoning_effort="turbo")
    live = Settings.model_construct(
        ai_provider="openai",
        openai_api_key=SecretStr(LUNA_KEY),
        openai_base_url="https://api.openai.com/v1",
        ai_reasoning_effort="high",
    )  # validation bypassed on purpose: Settings refuses a live provider that is not verified
    built = build_provider(live)
    assert built._effort == "high"  # type: ignore[attr-defined]


# ── structured output ────────────────────────────────────────────────────────────────────────────────────────
async def test_structured_output_is_validated_into_the_schema() -> None:
    gateway, _, _ = luna_gateway(FakeLunaTransport())
    result = await gateway.invoke(request())
    assert isinstance(result.output, Summary) and result.output.items == ["a", "b"]
    assert (result.provider, result.model, result.attempts) == ("openai", LUNA_MODEL, 1)


async def test_output_that_violates_the_schema_is_re_asked_once_then_refused() -> None:
    transport = FakeLunaTransport(
        httpx.Response(200, json=luna_body('{"headline": 5}')),
        httpx.Response(200, json=luna_body(GOOD)),
    )
    gateway, sink, _ = luna_gateway(transport)
    result = await gateway.invoke(request())
    # Two provider calls inside one gateway call: one ledger row carrying both calls' tokens.
    assert result.output.headline == "ok" and len(transport.requests) == 2 and result.attempts == 2
    assert len(sink.records) == 1 and sink.records[0].output_tokens == 800

    bad = FakeLunaTransport(httpx.Response(200, json=luna_body("not json at all")))
    gateway, _, _ = luna_gateway(bad)
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert caught.value.code == "schema_validation_failed" and len(bad.requests) == 2


async def test_a_refusal_and_a_truncated_answer_are_never_returned_as_output() -> None:
    refusal = luna_body("")
    refusal["output"] = [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]
    out = await luna_provider(FakeLunaTransport(httpx.Response(200, json=refusal))).complete(REQ)
    assert out.finish_reason == "refusal"
    cut = luna_body('{"headline": "x"', status="incomplete")
    out = await luna_provider(FakeLunaTransport(httpx.Response(200, json=cut))).complete(REQ)
    assert out.finish_reason == "length"


# ── timeout and retries ──────────────────────────────────────────────────────────────────────────────────────
async def test_a_read_timeout_is_ambiguous_and_never_retried() -> None:
    transport = FakeLunaTransport(httpx.ReadTimeout("slow"))
    with pytest.raises(ProviderTimeoutError) as caught:
        await luna_provider(transport).complete(REQ)
    assert caught.value.ambiguous and not caught.value.retryable
    gateway, sink, _ = luna_gateway(FakeLunaTransport(httpx.ReadTimeout("slow")))
    with pytest.raises(GatewayError):
        await gateway.invoke(request())
    assert len(sink.records) == 1, "one call, one row: a timeout may have been billed, so it is not retried"


async def test_the_timeout_is_sent_to_the_transport_per_request() -> None:
    seen: list[float] = []

    def handler(http: httpx.Request) -> httpx.Response:
        seen.append(http.extensions["timeout"]["read"])
        return httpx.Response(200, json=luna_body())

    await luna_provider(FakeLunaTransport(handler)).complete(REQ)
    assert seen == [5]


async def test_a_connect_failure_429_and_503_are_retried_with_backoff_then_succeed() -> None:
    transport = FakeLunaTransport(
        httpx.ConnectError("down"),
        httpx.Response(429, headers={"retry-after": "2"}),
        httpx.Response(503),
        httpx.Response(200, json=luna_body()),
    )
    gateway, sink, sleeper = luna_gateway(
        transport, config=GatewayConfig(max_attempts=4, backoff_base_s=0.5, request_timeout_s=2.0)
    )
    result = await gateway.invoke(request())
    assert result.attempts == 4 and len(transport.requests) == 4
    assert len(sleeper.delays) == 3 and sleeper.delays[1] >= 2.0, "the provider's retry-after is honoured"
    assert [r.outcome for r in sink.records][-1] == "success"


async def test_retries_are_bounded_and_a_server_error_is_not_retried() -> None:
    always_busy = FakeLunaTransport(httpx.Response(503))
    gateway, _, _ = luna_gateway(always_busy, config=GatewayConfig(max_attempts=3, backoff_base_s=0.0))
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert caught.value.code == "retries_exhausted" and len(always_busy.requests) == 3
    boom = FakeLunaTransport(httpx.Response(500, text="oops"))
    gateway, _, _ = luna_gateway(boom)
    with pytest.raises(GatewayError):
        await gateway.invoke(request())
    assert len(boom.requests) == 1, "a 5xx other than 503 may have been billed: never retried"


# ── malformed provider responses ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>not json</html>"),
        httpx.Response(200, json=["a", "list"]),
        httpx.Response(200, json={"status": "completed", "output": []}),  # no usage
        httpx.Response(200, json={**luna_body(), "usage": {"input_tokens": "5", "output_tokens": 1}}),
        httpx.Response(200, json={**luna_body(), "usage": {"input_tokens": -1, "output_tokens": 1}}),
        httpx.Response(200, json={**luna_body(), "output": "text"}),
        httpx.Response(200, json={**luna_body(), "status": "failed"}),
        httpx.Response(
            200,
            json={
                **luna_body(),
                "output": [{"type": "message", "content": [{"type": "output_text", "text": 7}]}],
            },
        ),
    ],
)
async def test_a_malformed_provider_response_is_ambiguous_and_never_fabricates_usage(
    response: httpx.Response,
) -> None:
    with pytest.raises(ProviderAmbiguousError) as caught:
        await luna_provider(FakeLunaTransport(response)).complete(REQ)
    assert caught.value.ambiguous and not caught.value.retryable


# ── provider error normalisation ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("response", "error", "code"),
    [
        (
            httpx.Response(401, json={"error": {"message": "bad key sk-leak"}}),
            ProviderRejectedError,
            "provider_auth_failed",
        ),
        (httpx.Response(403), ProviderRejectedError, "provider_auth_failed"),
        (
            httpx.Response(400, json={"error": {"message": "echo: synthetic text"}}),
            ProviderRejectedError,
            "provider_bad_request",
        ),
        (httpx.Response(404), ProviderRejectedError, "provider_bad_request"),
        (
            httpx.Response(302, headers={"location": "http://evil.invalid"}),
            ProviderRejectedError,
            "provider_unexpected_redirect",
        ),
        (
            httpx.Response(429, headers={"retry-after": "7"}),
            ProviderRateLimitedError,
            "provider_rate_limited",
        ),
        (httpx.Response(503), ProviderUnavailableError, "provider_unavailable"),
        (httpx.Response(500), ProviderAmbiguousError, "provider_server_error"),
        (httpx.Response(408), ProviderAmbiguousError, "provider_server_error"),
        (httpx.Response(204), ProviderAmbiguousError, "provider_unexpected_status"),
    ],
)
async def test_every_failure_maps_to_one_fixed_code_without_provider_text(
    response: httpx.Response, error: type[ProviderError], code: str
) -> None:
    with pytest.raises(error) as caught:
        await luna_provider(FakeLunaTransport(response)).complete(REQ)
    assert caught.value.code == code
    text = f"{caught.value!r} {caught.value}"
    assert "sk-leak" not in text and "synthetic text" not in text and "evil.invalid" not in text


async def test_transport_errors_are_classified_by_whether_the_request_was_sent() -> None:
    with pytest.raises(ProviderUnavailableError):
        await luna_provider(FakeLunaTransport(httpx.ConnectTimeout("x"))).complete(REQ)
    with pytest.raises(ProviderAmbiguousError) as caught:
        await luna_provider(FakeLunaTransport(httpx.RemoteProtocolError("dropped"))).complete(REQ)
    assert caught.value.code == "provider_connection_lost"
    gateway, _, _ = luna_gateway(FakeLunaTransport(httpx.Response(401)))
    with pytest.raises(GatewayError) as gateway_error:
        await gateway.invoke(request())
    assert gateway_error.value.code == "provider_auth_failed"


# ── missing API key and activation ───────────────────────────────────────────────────────────────────────────
def test_a_missing_or_empty_key_is_refused_everywhere() -> None:
    with pytest.raises(ValueError, match="API key is required"):
        OpenAIProvider(SecretStr(""))
    with pytest.raises(ValidationError, match="OPENAI_API_KEY"):
        settings(ai_provider="openai")
    with pytest.raises(AIConfigError):
        build_provider(Settings.model_construct(ai_provider="openai", openai_api_key=None))
    with pytest.raises(ValidationError):
        settings(openai_api_key="short")


def test_the_key_is_read_from_openai_api_key_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("ADVISORAI_OPENAI_API_KEY", LUNA_KEY)
    assert settings().openai_api_key is None, "the old prefixed name is no longer a source of the key"
    monkeypatch.setenv("OPENAI_API_KEY", LUNA_KEY)
    key = settings().openai_api_key
    assert key is not None and key.get_secret_value() == LUNA_KEY


def test_the_shipped_registry_keeps_luna_off_so_no_real_call_can_happen() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    luna = registry.get(LUNA_MODEL)
    assert luna is not None
    assert luna.provider == "openai" and not luna.enabled and not luna.priced
    assert not registry.provider_policy("openai").strictly_verified
    assert registry.configured("openai") == [], "disabled and unpriced: the gateway refuses the model"
    with pytest.raises(ValidationError, match="not verified"):
        settings(
            ai_provider="openai",
            openai_api_key=LUNA_KEY,
            system_database_url="postgresql+asyncpg://app_system@localhost/advisorai",
        )
    with pytest.raises(AIConfigError):  # belt to Settings' braces: the factory refuses too
        build_gateway(
            settings().model_copy(update={"ai_provider": "openai", "openai_api_key": SecretStr(LUNA_KEY)})
        )


# ── token and cost accounting, latency ───────────────────────────────────────────────────────────────────────
async def test_tokens_cost_and_latency_come_from_the_provider_usage_and_the_registry_price() -> None:
    transport = FakeLunaTransport(
        httpx.Response(200, json=luna_body(input_tokens=2000, output_tokens=700, reasoning_tokens=300))
    )
    gateway, sink, _ = luna_gateway(transport)
    result = await gateway.invoke(request())
    assert (result.usage.input_tokens, result.usage.output_tokens) == (2000, 700), (
        "reasoning is inside output"
    )
    expected = round(2000 * LUNA_IN_USD_PER_MTOK + 700 * LUNA_OUT_USD_PER_MTOK)  # micro-USD
    assert result.cost_micro_usd == expected == 550
    (row,) = sink.records
    assert (row.provider, row.model, row.outcome) == ("openai", LUNA_MODEL, "success")
    assert (row.input_tokens, row.output_tokens, row.cost_micro_usd) == (2000, 700, expected)
    assert isinstance(result.latency_ms, int) and result.latency_ms >= 0 and row.latency_ms >= 0


# ── secret redaction ─────────────────────────────────────────────────────────────────────────────────────────
async def test_the_key_never_appears_in_repr_errors_logs_or_ledger_rows(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    provider = luna_provider(FakeLunaTransport())
    assert LUNA_KEY not in repr(provider) and "[redacted]" in repr(provider)
    echoing = httpx.Response(401, json={"error": {"message": f"Incorrect API key provided: {LUNA_KEY}"}})
    gateway, sink, _ = luna_gateway(FakeLunaTransport(echoing))
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    surfaces = [
        repr(caught.value),
        str(caught.value),
        repr(caught.value.__cause__ or ""),
        caplog.text,
        repr(sink.records),
    ]
    assert all(LUNA_KEY not in s for s in surfaces)
    assert LUNA_KEY not in repr(settings(openai_api_key=LUNA_KEY)), "SecretStr in the settings repr"
    assert LUNA_KEY not in repr(settings(openai_api_key=LUNA_KEY).model_dump())


def test_a_plain_http_base_url_is_refused_so_the_key_never_travels_in_clear() -> None:
    with pytest.raises(ValueError, match="https"):
        OpenAIProvider(SecretStr(LUNA_KEY), base_url="http://example.invalid/v1")
