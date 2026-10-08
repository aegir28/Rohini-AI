"""The Gemini adapter and the REAL gateway against a FAKE Gemini (a mock transport).

No network, no key, no Gemini call. These prove the adapter's request shape, parsing, error mapping, accounting and
key hygiene; they do not prove the live API accepts the request. The provider also stays refused by the privacy gate
until the registry holds a verification, which these tests assert."""

import dataclasses
import logging
import re
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.ai.factory import build_gateway, build_provider
from app.ai.gateway import GatewayConfig, GatewayRequest, PromptSegment
from app.ai.providers.gemini import GeminiProvider
from app.ai.registry import ModelRegistry
from app.ai.status import activation_checklist
from app.ai.types import (
    AIConfigError,
    CallContext,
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
from tests.gemini_support import (
    GEMINI_IN_USD_PER_MTOK,
    GEMINI_KEY,
    GEMINI_MODEL,
    GEMINI_OUT_USD_PER_MTOK,
    FakeGeminiTransport,
    gemini_body,
    gemini_gateway,
    gemini_provider,
)

pytestmark = pytest.mark.anyio

REQ = ModelRequest(
    model=GEMINI_MODEL,
    messages=(ChatMessage("system", "be careful"), ChatMessage("user", "synthetic text")),
    response_schema=Summary.model_json_schema(),
    schema_name="Summary",
    max_output_tokens=300,
    timeout_s=5,
)
SYSTEM_URL = "postgresql+asyncpg://app_system@localhost/advisorai"


def settings(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[arg-type]


# ── request construction ─────────────────────────────────────────────────────────────────────────────────────
async def test_the_request_is_a_generate_content_call_with_the_key_in_a_header_only() -> None:
    transport = FakeGeminiTransport()
    await gemini_provider(transport).complete(REQ)
    (http,) = transport.requests
    (body,) = transport.bodies
    assert http.method == "POST"
    assert (
        str(http.url)
        == f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    )
    assert http.headers["x-goog-api-key"] == GEMINI_KEY
    assert GEMINI_KEY not in str(http.url) and GEMINI_KEY not in http.content.decode(), (
        "never in the URL or body"
    )
    assert "key=" not in str(http.url)
    assert body["systemInstruction"] == {"parts": [{"text": "be careful"}]}
    assert body["contents"] == [{"role": "user", "parts": [{"text": "synthetic text"}]}]
    generation = body["generationConfig"]
    assert generation["maxOutputTokens"] == 300 and generation["responseMimeType"] == "application/json"
    assert generation["responseJsonSchema"]["properties"].keys() == {"headline", "items"}
    assert "store" not in body, "no such flag exists, and none is claimed as zero retention"


async def test_a_request_without_a_system_message_or_schema_omits_them() -> None:
    transport = FakeGeminiTransport()
    plain = dataclasses.replace(REQ, messages=(ChatMessage("user", "hi"),), response_schema=None)
    await gemini_provider(transport).complete(plain)
    (body,) = transport.bodies
    assert "systemInstruction" not in body
    assert (
        "responseJsonSchema" not in body["generationConfig"]
        and "responseMimeType" not in body["generationConfig"]
    )


# ── structured output through the gateway, for every workload ────────────────────────────────────────────────
async def test_structured_output_is_validated_into_the_schema() -> None:
    gateway, _, _ = gemini_gateway(FakeGeminiTransport())
    result = await gateway.invoke(request())
    assert isinstance(result.output, Summary) and result.output.items == ["a", "b"]
    assert (result.provider, result.model, result.attempts) == ("gemini", GEMINI_MODEL, 1)


@pytest.mark.parametrize(
    "task",
    [
        "extraction",
        "routing_assist",
        "specialist",
        "verification",
        "review",
        "report",
        "questions",
        "second_opinion",
    ],
)
async def test_every_workload_routes_to_the_gemini_model_and_returns_validated_json(task: str) -> None:
    """Case reasoning, specialists, medication-safety style specialists, verification, reviewer synthesis, the
    patient report, personalised questions and second-opinion comparison all go through the same gateway path."""
    transport = FakeGeminiTransport()
    gateway, sink, _ = gemini_gateway(transport)
    req = GatewayRequest(
        schema=Summary,
        system="Return the requested JSON.",
        segments=(PromptSegment("synthetic text", "free_text"),),
        task=task,
        context=CallContext(purpose=f"test.{task}"),
    )
    result = await gateway.invoke(req)
    assert result.output.headline == "ok" and result.provider == "gemini"
    assert transport.requests[0].url.path.endswith(f"/models/{GEMINI_MODEL}:generateContent")
    assert sink.records[-1].outcome == "success" and sink.records[-1].purpose == f"test.{task}"


async def test_output_that_violates_the_schema_is_re_asked_once_then_refused() -> None:
    transport = FakeGeminiTransport(
        httpx.Response(200, json=gemini_body('{"headline": 5}')),
        httpx.Response(200, json=gemini_body(GOOD)),
    )
    gateway, sink, _ = gemini_gateway(transport)
    result = await gateway.invoke(request())
    assert result.output.headline == "ok" and len(transport.requests) == 2 and result.attempts == 2
    assert len(sink.records) == 1, "one ledger row carrying both calls' tokens"

    bad = FakeGeminiTransport(httpx.Response(200, json=gemini_body("not json at all")))
    gateway, _, _ = gemini_gateway(bad)
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert caught.value.code == "schema_validation_failed" and len(bad.requests) == 2


async def test_thought_summaries_are_not_part_of_the_answer() -> None:
    parts: list[dict[str, object]] = [{"text": "I will think about this", "thought": True}, {"text": GOOD}]
    out = await gemini_provider(
        FakeGeminiTransport(httpx.Response(200, json=gemini_body(parts=parts)))
    ).complete(REQ)
    assert out.text == GOOD and out.finish_reason == "stop"


async def test_a_blocked_prompt_a_safety_stop_and_a_truncated_answer_are_never_returned_as_output() -> None:
    blocked = {"promptFeedback": {"blockReason": "SAFETY"}, "usageMetadata": {"promptTokenCount": 12}}
    out = await gemini_provider(FakeGeminiTransport(httpx.Response(200, json=blocked))).complete(REQ)
    assert (
        out.finish_reason == "refusal"
        and out.text == ""
        and out.usage.output_tokens == 0
        and out.usage.input_tokens == 12
    )
    for finish in ("SAFETY", "PROHIBITED_CONTENT", "RECITATION", "BLOCKLIST", "SPII"):
        out = await gemini_provider(
            FakeGeminiTransport(httpx.Response(200, json=gemini_body(finish=finish)))
        ).complete(REQ)
        assert out.finish_reason == "refusal" and out.text == "", finish
    cut = gemini_body('{"headline": "x"', finish="MAX_TOKENS")
    out = await gemini_provider(FakeGeminiTransport(httpx.Response(200, json=cut))).complete(REQ)
    assert out.finish_reason == "length"
    with pytest.raises(ProviderAmbiguousError) as caught:
        await gemini_provider(
            FakeGeminiTransport(httpx.Response(200, json=gemini_body(finish="OTHER")))
        ).complete(REQ)
    assert caught.value.code == "provider_generation_failed"


# ── timeout and retries ──────────────────────────────────────────────────────────────────────────────────────
async def test_a_read_timeout_is_ambiguous_and_never_retried() -> None:
    with pytest.raises(ProviderTimeoutError) as caught:
        await gemini_provider(FakeGeminiTransport(httpx.ReadTimeout("slow"))).complete(REQ)
    assert caught.value.ambiguous and not caught.value.retryable
    gateway, sink, _ = gemini_gateway(FakeGeminiTransport(httpx.ReadTimeout("slow")))
    with pytest.raises(GatewayError):
        await gateway.invoke(request())
    assert len(sink.records) == 1


async def test_the_timeout_is_sent_to_the_transport_per_request() -> None:
    seen: list[float] = []

    def handler(http: httpx.Request) -> httpx.Response:
        seen.append(http.extensions["timeout"]["read"])
        return httpx.Response(200, json=gemini_body())

    await gemini_provider(FakeGeminiTransport(handler)).complete(REQ)
    assert seen == [5]


async def test_a_connect_failure_429_and_503_are_retried_with_backoff_then_succeed() -> None:
    transport = FakeGeminiTransport(
        httpx.ConnectError("down"),
        httpx.Response(429, headers={"retry-after": "2"}),
        httpx.Response(503),
        httpx.Response(200, json=gemini_body()),
    )
    gateway, _, sleeper = gemini_gateway(
        transport, config=GatewayConfig(max_attempts=4, backoff_base_s=0.5, request_timeout_s=2.0)
    )
    result = await gateway.invoke(request())
    assert result.attempts == 4 and len(transport.requests) == 4
    assert len(sleeper.delays) == 3 and sleeper.delays[1] >= 2.0, "the provider's retry-after is honoured"


async def test_retries_are_bounded_and_a_server_error_is_not_retried() -> None:
    busy = FakeGeminiTransport(httpx.Response(503))
    gateway, _, _ = gemini_gateway(busy, config=GatewayConfig(max_attempts=3, backoff_base_s=0.0))
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert caught.value.code == "retries_exhausted" and len(busy.requests) == 3
    for status in (500, 504):
        boom = FakeGeminiTransport(httpx.Response(status, text="oops"))
        gateway, _, _ = gemini_gateway(boom)
        with pytest.raises(GatewayError):
            await gateway.invoke(request())
        assert len(boom.requests) == 1, f"a {status} may have been billed: never retried"


# ── malformed provider responses ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>not json</html>"),
        httpx.Response(200, json=["a", "list"]),
        httpx.Response(200, json={"candidates": []}),  # no usage
        httpx.Response(200, json={**gemini_body(), "usageMetadata": {"promptTokenCount": "5"}}),
        httpx.Response(200, json={**gemini_body(), "usageMetadata": {"promptTokenCount": -1}}),
        httpx.Response(
            200, json={**gemini_body(), "usageMetadata": {"promptTokenCount": 5, "thoughtsTokenCount": "x"}}
        ),
        httpx.Response(200, json={**gemini_body(), "candidates": "text"}),
        httpx.Response(200, json={**gemini_body(), "candidates": ["text"]}),
        httpx.Response(200, json=gemini_body(parts=[{"text": 7}])),
        httpx.Response(200, json=gemini_body(parts=["text"])),  # type: ignore[list-item]
        httpx.Response(200, json={**gemini_body(), "candidates": [{"content": "x", "finishReason": "STOP"}]}),
    ],
)
async def test_a_malformed_provider_response_is_ambiguous_and_never_fabricates_usage(
    response: httpx.Response,
) -> None:
    with pytest.raises(ProviderAmbiguousError) as caught:
        await gemini_provider(FakeGeminiTransport(response)).complete(REQ)
    assert caught.value.ambiguous and not caught.value.retryable


# ── provider error normalisation ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("response", "error", "code"),
    [
        (
            httpx.Response(401, json={"error": {"message": f"API key {GEMINI_KEY} not valid"}}),
            ProviderRejectedError,
            "provider_auth_failed",
        ),
        (
            httpx.Response(403, json={"error": {"status": "PERMISSION_DENIED"}}),
            ProviderRejectedError,
            "provider_auth_failed",
        ),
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
        (httpx.Response(504), ProviderAmbiguousError, "provider_server_error"),
        (httpx.Response(204), ProviderAmbiguousError, "provider_unexpected_status"),
    ],
)
async def test_every_failure_maps_to_one_fixed_code_without_provider_text(
    response: httpx.Response, error: type[ProviderError], code: str
) -> None:
    with pytest.raises(error) as caught:
        await gemini_provider(FakeGeminiTransport(response)).complete(REQ)
    assert caught.value.code == code
    text = f"{caught.value!r} {caught.value}"
    assert GEMINI_KEY not in text and "synthetic text" not in text and "evil.invalid" not in text


async def test_transport_errors_are_classified_by_whether_the_request_was_sent() -> None:
    with pytest.raises(ProviderUnavailableError):
        await gemini_provider(FakeGeminiTransport(httpx.ConnectTimeout("x"))).complete(REQ)
    with pytest.raises(ProviderAmbiguousError) as caught:
        await gemini_provider(FakeGeminiTransport(httpx.RemoteProtocolError("dropped"))).complete(REQ)
    assert caught.value.code == "provider_connection_lost"


# ── the model id is checked before anything is sent ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("bad", ["../v1/other", "models/x", "x?key=1", "x:y z", "", "-x", "a" * 101])
async def test_a_model_id_that_is_not_a_plain_token_never_reaches_the_network(bad: str) -> None:
    transport = FakeGeminiTransport()
    with pytest.raises(ProviderRejectedError) as caught:
        await gemini_provider(transport).complete(dataclasses.replace(REQ, model=bad))
    assert caught.value.code == "provider_model_mismatch" and transport.requests == []


async def test_gemini_model_must_equal_the_registry_model_or_nothing_is_sent() -> None:
    transport = FakeGeminiTransport()
    with pytest.raises(ProviderRejectedError) as caught:
        await gemini_provider(transport, expected_model="some-other-model").complete(REQ)
    assert caught.value.code == "provider_model_mismatch" and transport.requests == []
    await gemini_provider(FakeGeminiTransport(), expected_model=GEMINI_MODEL).complete(REQ)
    with pytest.raises(ValueError, match="plain identifier"):
        GeminiProvider(SecretStr(GEMINI_KEY), expected_model="a/b")


# ── configuration: key, model, default provider, and the gate that stays closed ──────────────────────────────
def test_the_fake_provider_is_still_the_default_and_needs_no_gemini_setting() -> None:
    s = settings()
    assert s.ai_provider == "fake" and s.gemini_api_key is None and s.gemini_model is None


def test_the_key_and_model_are_read_from_gemini_api_key_and_gemini_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setenv("ADVISORAI_GEMINI_API_KEY", GEMINI_KEY)  # a prefixed name is not a source
    assert settings().gemini_api_key is None
    monkeypatch.setenv("GEMINI_API_KEY", GEMINI_KEY)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    s = settings()
    assert s.gemini_api_key is not None and s.gemini_api_key.get_secret_value() == GEMINI_KEY
    assert s.gemini_model == "gemini-test-model"


def test_a_missing_or_malformed_key_or_model_is_refused() -> None:
    with pytest.raises(ValidationError, match="GEMINI_API_KEY and GEMINI_MODEL"):
        settings(ai_provider="gemini", system_database_url=SYSTEM_URL)
    with pytest.raises(ValidationError, match="GEMINI_API_KEY and GEMINI_MODEL"):
        settings(ai_provider="gemini", gemini_api_key=GEMINI_KEY, system_database_url=SYSTEM_URL)
    with pytest.raises(ValidationError):
        settings(gemini_api_key="short")
    with pytest.raises(ValidationError, match="plain model id"):
        settings(gemini_model="a/b?c")
    with pytest.raises(AIConfigError):
        build_provider(Settings.model_construct(ai_provider="gemini", gemini_api_key=None, gemini_model=None))
    with pytest.raises(ValueError, match="API key is required"):
        GeminiProvider(SecretStr(""))
    with pytest.raises(ValueError, match="https"):
        GeminiProvider(SecretStr(GEMINI_KEY), base_url="http://example.invalid/v1beta")


def test_the_factory_builds_the_gemini_adapter_with_the_configured_model() -> None:
    live = Settings.model_construct(
        ai_provider="gemini",
        gemini_api_key=SecretStr(GEMINI_KEY),
        gemini_model=GEMINI_MODEL,
        gemini_base_url="https://generativelanguage.googleapis.com/v1beta",
    )  # validation bypassed on purpose: Settings refuses a live provider that is not verified
    built = build_provider(live)
    assert isinstance(built, GeminiProvider) and built.name == "gemini"
    assert built._expected_model == GEMINI_MODEL


def test_the_shipped_registry_never_verifies_gemini_and_the_default_configuration_refuses_it() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    policy = registry.provider_policy("gemini")
    assert policy.synthetic_test_only and not policy.permitted and not policy.strictly_verified
    assert {m.id for m in registry.configured("gemini")} == {"gemini-3.1-flash-lite"}
    # By default (synthetic data mode but no opt-in) startup and the factory both refuse the provider.
    with pytest.raises(ValidationError, match="available only for synthetic testing"):
        settings(
            ai_provider="gemini", gemini_api_key=GEMINI_KEY, gemini_model="x", system_database_url=SYSTEM_URL
        )
    with pytest.raises(AIConfigError):
        build_gateway(
            Settings.model_construct(
                ai_provider="gemini", gemini_api_key=SecretStr(GEMINI_KEY), gemini_model="x"
            ).model_copy(update={"data_mode": "synthetic_only", "system_database_url": SYSTEM_URL})
        )


def test_the_status_report_lists_gemini_as_synthetic_testing_only_and_never_prints_a_key() -> None:
    checks = {c.name: c for c in activation_checklist(settings(gemini_api_key=GEMINI_KEY))}
    assert checks["gemini key and model"].ok is False  # the key is set but the model is not
    assert checks["gemini routed model"].ok is True  # the registry routes gemini-3.1-flash-lite
    gate = checks["gemini synthetic testing"]
    assert gate.ok is False and "Gemini: Synthetic testing only" in gate.detail
    assert GEMINI_KEY not in " ".join(f"{c.name} {c.detail}" for c in checks.values())


# ── token and cost accounting, latency ───────────────────────────────────────────────────────────────────────
async def test_tokens_cost_and_latency_come_from_the_provider_usage_and_the_registry_price() -> None:
    body = gemini_body(prompt_tokens=2000, candidate_tokens=500, thought_tokens=300)
    gateway, sink, _ = gemini_gateway(FakeGeminiTransport(httpx.Response(200, json=body)))
    result = await gateway.invoke(request())
    assert (result.usage.input_tokens, result.usage.output_tokens) == (2000, 800), (
        "thinking is billed as output"
    )
    expected = round(2000 * GEMINI_IN_USD_PER_MTOK + 800 * GEMINI_OUT_USD_PER_MTOK)  # micro-USD
    assert result.cost_micro_usd == expected == 2600
    (row,) = sink.records
    assert (row.provider, row.model, row.outcome) == ("gemini", GEMINI_MODEL, "success")
    assert (row.input_tokens, row.output_tokens, row.cost_micro_usd) == (2000, 800, expected)
    assert isinstance(result.latency_ms, int) and result.latency_ms >= 0 and row.latency_ms >= 0


async def test_missing_thinking_and_candidate_counts_are_zero_not_an_error() -> None:
    body = gemini_body()
    body["usageMetadata"] = {"promptTokenCount": 40, "candidatesTokenCount": 9}
    out = await gemini_provider(FakeGeminiTransport(httpx.Response(200, json=body))).complete(REQ)
    assert (out.usage.input_tokens, out.usage.output_tokens) == (40, 9)


# ── secret hygiene ───────────────────────────────────────────────────────────────────────────────────────────
async def test_the_key_never_appears_in_repr_errors_logs_or_ledger_rows(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    provider = gemini_provider(FakeGeminiTransport())
    assert GEMINI_KEY not in repr(provider) and "[redacted]" in repr(provider)
    echoing = httpx.Response(400, json={"error": {"message": f"API key not valid: {GEMINI_KEY}"}})
    gateway, sink, _ = gemini_gateway(FakeGeminiTransport(echoing))
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    surfaces = [
        repr(caught.value),
        str(caught.value),
        repr(caught.value.__cause__ or ""),
        caplog.text,
        repr(sink.records),
    ]
    assert all(GEMINI_KEY not in s for s in surfaces)
    s = settings(gemini_api_key=GEMINI_KEY)
    assert GEMINI_KEY not in repr(s) and GEMINI_KEY not in repr(s.model_dump())


def test_the_key_name_appears_only_where_it_is_declared_and_never_in_the_frontend_or_n8n() -> None:
    repo = Path(__file__).resolve().parents[3]
    name = re.compile(r"GEMINI_API_KEY|generativelanguage\.googleapis\.com|AIza[0-9A-Za-z_-]{35}")
    scanned = 0
    for folder in ("frontend/src", "n8n", "workflows"):
        for path in (repo / folder).rglob("*"):
            if path.is_file() and path.suffix in {".ts", ".tsx", ".js", ".json", ".yaml", ".yml"}:
                scanned += 1
                assert not name.search(path.read_text(encoding="utf-8", errors="ignore")), path
    assert scanned > 20
    example = (repo / "backend" / ".env.example").read_text(encoding="utf-8")
    line = next(row for row in example.splitlines() if row.startswith("GEMINI_API_KEY="))
    assert line.strip() == "GEMINI_API_KEY=", "the example env file holds no key"
    # n8n holds no provider key and never calls a provider: it only calls the backend.
    assert "gemini" not in (repo / "registry" / "workflows.yaml").read_text(encoding="utf-8").lower()


# ── the day's quota is spent: fail at once, honestly, instead of retrying for minutes ──────────────────────────
DAILY_QUOTA_429 = {
    "error": {
        "code": 429,
        "message": "You exceeded your current quota. Please retry in 17h58m26s.",
        "status": "RESOURCE_EXHAUSTED",
        "details": [
            {
                "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                "violations": [
                    {
                        "quotaMetric": "generativelanguage.googleapis.com/generate_content_free_tier_requests",
                        "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
                    }
                ],
            }
        ],
    }
}
PER_MINUTE_429 = {
    "error": {
        "code": 429,
        "status": "RESOURCE_EXHAUSTED",
        "details": [
            {
                "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}],
            }
        ],
    }
}


async def test_a_spent_daily_quota_is_rejected_at_once_and_never_retried() -> None:
    transport = FakeGeminiTransport(httpx.Response(429, json=DAILY_QUOTA_429))
    gateway, sink, sleeper = gemini_gateway(
        transport, config=GatewayConfig(max_attempts=4, backoff_base_s=0.5, request_timeout_s=2.0)
    )
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert len(transport.requests) == 1, "one request: a spent day cannot be retried into success"
    assert sleeper.delays == [], "no waiting"
    assert caught.value.code == "provider_daily_quota_exhausted"
    assert "17h58m" not in repr(caught.value), "no text from the provider's body"
    assert len(sink.records) == 1


async def test_a_per_minute_429_and_an_unreadable_429_are_still_retried() -> None:
    for first in (
        httpx.Response(429, json=PER_MINUTE_429),
        httpx.Response(429, text="not json"),
        httpx.Response(429, json={"error": {"details": "not a list"}}),
        httpx.Response(429, json=["unexpected"]),
        httpx.Response(429, json={"error": {"details": [{"violations": "nope"}, 7, None]}}),
    ):
        transport = FakeGeminiTransport(first, httpx.Response(200, json=gemini_body()))
        gateway, _, _ = gemini_gateway(
            transport, config=GatewayConfig(max_attempts=3, backoff_base_s=0.0, request_timeout_s=2.0)
        )
        result = await gateway.invoke(request())
        assert result.attempts == 2 and len(transport.requests) == 2


async def test_the_provider_classifies_a_daily_quota_429_as_a_rejection() -> None:
    from app.ai.types import ProviderRejectedError

    provider = gemini_provider(FakeGeminiTransport(httpx.Response(429, json=DAILY_QUOTA_429)))
    with pytest.raises(ProviderRejectedError) as caught:
        await provider.complete(REQ)
    assert str(caught.value) == "provider_daily_quota_exhausted"
