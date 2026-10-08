"""The sandbox OpenRouter adapter: wire format, failure classes, secrecy, and its place behind the unchanged gateway."""

import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.ai.gateway import GatewayRequest, PromptSegment
from app.ai.providers.openrouter import SCHEMA_INSTRUCTION, OpenRouterProvider, clean_answer
from app.ai.types import (
    CallContext,
    ChatMessage,
    GatewayError,
    ImagePart,
    ModelRequest,
    ProviderAmbiguousError,
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderUnavailableError,
)
from app.orchestration.contracts import SpecialistModelOutput
from tests.journey_support import quiet
from tests.openrouter_support import NEMOTRON, sandbox_gateway, sandbox_registry

pytestmark = pytest.mark.anyio

KEY = "sk-or-v1-TEST-NOT-A-REAL-KEY-0123456789"


def provider(handler: Any, **kwargs: Any) -> OpenRouterProvider:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OpenRouterProvider(SecretStr(KEY), client=client, expected_model=NEMOTRON, **kwargs)


def ok_body(
    content: str | None, *, finish: str = "stop", usage: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "id": "gen-abc123",
        "model": NEMOTRON,
        "choices": [{"finish_reason": finish, "message": {"role": "assistant", "content": content}}],
        "usage": usage if usage is not None else {"prompt_tokens": 120, "completion_tokens": 30},
    }


def request(**kw: Any) -> ModelRequest:
    return ModelRequest(
        model=NEMOTRON,
        messages=(ChatMessage("system", "Be brief."), ChatMessage("user", "Say hi.")),
        max_output_tokens=256,
        **kw,
    )


async def test_the_wire_format_is_chat_completions_with_the_schema_in_the_system_message() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["auth"], seen["body"] = (
            str(req.url),
            req.headers.get("authorization"),
            json.loads(req.content),
        )
        return httpx.Response(200, json=ok_body('{"a": 1}'))

    schema = {"type": "object", "properties": {"a": {"type": "integer"}}}
    out = await provider(handler).complete(request(response_schema=schema))
    assert seen["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert seen["auth"] == f"Bearer {KEY}"
    body = seen["body"]
    assert body["model"] == NEMOTRON and body["max_tokens"] == 256
    assert "response_format" not in body  # the free endpoint has no API-level structured output
    system = body["messages"][0]
    assert system["role"] == "system" and system["content"].startswith("Be brief.")
    assert SCHEMA_INSTRUCTION in system["content"] and '"a":{"type":"integer"}' in system["content"]
    assert body["messages"][1] == {"role": "user", "content": "Say hi."}
    assert out.text == '{"a": 1}' and out.usage.input_tokens == 120 and out.usage.output_tokens == 30
    assert (
        out.provider == "openrouter"
        and out.finish_reason == "stop"
        and out.provider_request_id == "gen-abc123"
    )


@pytest.mark.parametrize(
    ("raw", "cleaned"),
    [
        ('{"a": 1}', '{"a": 1}'),
        ('```json\n{"a": 1}\n```', '{"a": 1}'),
        ('```\n{"a": 1}\n```\n', '{"a": 1}'),
        ('<think>let me think</think>\n{"a": 1}', '{"a": 1}'),
        ('<think>x</think>```json\n{"a": 1}\n```', '{"a": 1}'),
        ('Here you go: {"a": 1}', 'Here you go: {"a": 1}'),  # prose is NOT stripped: the gateway refuses it
        ('{"a": "```json x```"}', '{"a": "```json x```"}'),  # a fence inside the JSON is left alone
    ],
)
def test_only_a_fence_and_a_think_block_are_removed(raw: str, cleaned: str) -> None:
    assert clean_answer(raw) == cleaned


@pytest.mark.parametrize(
    ("status", "headers", "error", "code"),
    [
        (429, {"retry-after": "7"}, ProviderRateLimitedError, "provider_rate_limited"),
        (503, {}, ProviderUnavailableError, "provider_unavailable"),
        (500, {}, ProviderAmbiguousError, "provider_server_error"),
        (408, {}, ProviderAmbiguousError, "provider_server_error"),
        (401, {}, ProviderRejectedError, "provider_auth_failed"),
        (403, {}, ProviderRejectedError, "provider_auth_failed"),
        (402, {}, ProviderRejectedError, "provider_payment_required"),
        (400, {}, ProviderRejectedError, "provider_bad_request"),
        (
            302,
            {"location": "https://elsewhere.example"},
            ProviderRejectedError,
            "provider_unexpected_redirect",
        ),
    ],
)
async def test_each_failure_is_classified_by_status(
    status: int, headers: dict[str, str], error: type, code: str
) -> None:
    p = provider(lambda _: httpx.Response(status, headers=headers, text=f"secret prompt echo {KEY}"))
    with pytest.raises(error) as info:
        await p.complete(request())
    assert str(info.value) == code or code in str(info.value.args)
    assert KEY not in repr(info.value) and "secret prompt echo" not in repr(info.value)


async def test_a_200_with_an_error_object_is_not_an_answer() -> None:
    p = provider(lambda _: httpx.Response(200, json={"error": {"code": 502, "message": f"upstream {KEY}"}}))
    with pytest.raises(ProviderAmbiguousError) as info:
        await p.complete(request())
    assert KEY not in repr(info.value) and "upstream" not in repr(info.value)
    p = provider(lambda _: httpx.Response(200, json={"error": {"code": 429}}))
    with pytest.raises(ProviderRateLimitedError):
        await p.complete(request())


@pytest.mark.parametrize(
    "usage",
    [
        None,
        {},
        {"prompt_tokens": 5},
        {"prompt_tokens": "5", "completion_tokens": 1},
        {"prompt_tokens": -1, "completion_tokens": 1},
    ],
)
async def test_usage_is_never_fabricated(usage: Any) -> None:
    body = ok_body("{}")
    if usage is None:
        del body["usage"]
    else:
        body["usage"] = usage
    with pytest.raises(ProviderAmbiguousError) as info:
        await provider(lambda _: httpx.Response(200, json=body)).complete(request())
    assert "provider_usage_missing" in str(info.value.args)


async def test_finish_reasons() -> None:
    length = await provider(lambda _: httpx.Response(200, json=ok_body('{"a":', finish="length"))).complete(
        request()
    )
    assert length.finish_reason == "length"
    refusal = await provider(
        lambda _: httpx.Response(200, json=ok_body(None, finish="content_filter"))
    ).complete(request())
    assert refusal.finish_reason == "refusal" and refusal.text == ""
    with pytest.raises(ProviderAmbiguousError):
        await provider(lambda _: httpx.Response(200, json=ok_body("x", finish="tool_calls"))).complete(
            request()
        )


async def test_nothing_is_sent_for_an_image_or_a_model_mismatch() -> None:
    calls = {"n": 0}

    def handler(_: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json=ok_body("{}"))

    p = provider(handler)
    with pytest.raises(ProviderRejectedError):
        await p.complete(request(images=(ImagePart(mime_type="image/png", data=b"\x89PNG-synthetic"),)))
    with pytest.raises(ProviderRejectedError):
        await p.complete(ModelRequest(model="other/model:free", messages=(ChatMessage("user", "x"),)))
    with pytest.raises(ProviderRejectedError):
        await p.complete(ModelRequest(model="bad id!", messages=(ChatMessage("user", "x"),)))
    assert calls["n"] == 0 and p.supports_images is False


def test_the_key_is_never_visible_and_the_url_must_be_https() -> None:
    p = OpenRouterProvider(SecretStr(KEY))
    assert KEY not in repr(p) and KEY not in str(p.__dict__.get("_base_url", ""))
    with pytest.raises(ValueError):
        OpenRouterProvider(SecretStr(KEY), base_url="http://openrouter.ai/api/v1")
    with pytest.raises(ValueError):
        OpenRouterProvider(SecretStr(""))
    OpenRouterProvider(
        SecretStr(KEY), base_url="http://127.0.0.1:9/api/v1"
    )  # loopback test server is allowed


def test_the_project_registry_is_unchanged_and_the_overlay_is_synthetic_only() -> None:
    from tests.ai_support import REGISTRY_FILE

    assert "openrouter" not in REGISTRY_FILE.read_text(encoding="utf-8")
    registry = sandbox_registry()
    policy = registry.provider_policy("openrouter")
    assert policy.synthetic_test_only and not policy.strictly_verified
    assert registry.resolve("openrouter", 2).id == NEMOTRON
    assert registry.resolve("gemini", 2).id == "gemini-3.1-flash-lite"  # untouched


async def test_behind_the_unchanged_gateway_a_valid_specialist_answer_passes_and_a_malformed_one_is_refused() -> (
    None
):
    answers = iter([json.dumps(quiet()), "this is not json", "still not json"])
    gw, sink = sandbox_gateway(provider(lambda _: httpx.Response(200, json=ok_body(next(answers)))))
    req: GatewayRequest[SpecialistModelOutput] = GatewayRequest(
        schema=SpecialistModelOutput,
        system="You are a specialist.",
        segments=[PromptSegment("case", "free_text")],
        task="specialist",
        tier=2,
        context=CallContext(purpose="test.specialist"),
    )
    good = await gw.invoke(req)
    assert good.model == NEMOTRON and good.provider == "openrouter" and good.output.status == "complete"
    with pytest.raises(
        GatewayError
    ) as info:  # strict JSON + schema validation, then one bounded re-ask, then refusal
        await gw.invoke(req)
    assert "schema_validation_failed" in str(info.value.args)
    assert [r.provider for r in sink.records] == ["openrouter", "openrouter"]
    assert [r.attempts for r in sink.records] == [1, 2]  # the refused answer was re-asked exactly once


async def test_pixels_are_never_routed_to_it() -> None:
    gw, _ = sandbox_gateway(provider(lambda _: httpx.Response(200, json=ok_body("{}"))))
    from app.orchestration.image_evidence import ImageAnalysisOutput

    with pytest.raises(GatewayError):  # image_analysis is routed to Gemini, which is not configured here
        await gw.invoke(
            GatewayRequest(
                schema=ImageAnalysisOutput,
                system="x",
                segments=[PromptSegment("y", "template")],
                images=(ImagePart(mime_type="image/png", data=b"\x89PNG-synthetic"),),
                task="image_analysis",
                tier=2,
                context=CallContext(purpose="test.image"),
            )
        )
