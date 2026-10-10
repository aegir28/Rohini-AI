"""The OpenAI adapter against a MOCKED transport. No network and no real key are involved; the key used here is
an obviously fake constant. These tests prove request shape, response parsing, error mapping and key hygiene;
they do not prove the live API accepts the request (that is the smoke test in docs/handoff-ai-phase.md)."""

import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.ai.providers.openai import OpenAIProvider
from app.ai.types import (
    ChatMessage,
    ModelRequest,
    ProviderAmbiguousError,
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)

pytestmark = pytest.mark.anyio

FAKE_KEY = SecretStr("sk-test-" + "x" * 32)
REQUEST = ModelRequest(
    model="some-model",
    messages=(ChatMessage("system", "sys"), ChatMessage("user", "hello")),
    response_schema={"type": "object", "properties": {"a": {"type": "string"}}},
    schema_name="Out",
    max_output_tokens=321,
    timeout_s=5,
)
OK_BODY = {
    "id": "resp_1",
    "model": "some-model-2026",
    "status": "completed",
    "output": [
        {"type": "reasoning", "summary": []},
        {"type": "message", "content": [{"type": "output_text", "text": '{"a": "b"}'}]},
    ],
    "usage": {"input_tokens": 11, "output_tokens": 7},
}


def provider(handler: httpx.MockTransport, **kwargs: object) -> OpenAIProvider:
    return OpenAIProvider(FAKE_KEY, client=httpx.AsyncClient(transport=handler), **kwargs)  # type: ignore[arg-type]


async def test_request_shape_store_false_schema_and_bearer_header() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=OK_BODY)

    out = await provider(httpx.MockTransport(handler)).complete(REQUEST)
    body = seen["body"]
    assert isinstance(body, dict)
    assert seen["url"] == "https://api.openai.com/v1/responses"
    assert seen["auth"] == "Bearer " + FAKE_KEY.get_secret_value()
    assert body["store"] is False and body["max_output_tokens"] == 321 and body["model"] == "some-model"
    assert body["input"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "hello"}]
    fmt = body["text"]["format"]
    assert fmt["type"] == "json_schema" and fmt["name"] == "Out" and fmt["strict"] is False
    assert (out.text, out.usage.input_tokens, out.usage.output_tokens, out.provider) == (
        '{"a": "b"}',
        11,
        7,
        "openai",
    )
    assert out.provider_request_id == "resp_1" and out.finish_reason == "stop"


async def test_a_custom_base_url_and_strict_schema_are_honoured() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        assert json.loads(request.content)["text"]["format"]["strict"] is True
        return httpx.Response(200, json=OK_BODY)

    p = OpenAIProvider(
        FAKE_KEY,
        base_url="https://proxy.example/v1/",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        strict_schema=True,
    )
    await p.complete(REQUEST)
    assert seen == ["https://proxy.example/v1/responses"]


async def test_incomplete_output_is_reported_as_length() -> None:
    body = {**OK_BODY, "status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}
    out = await provider(httpx.MockTransport(lambda r: httpx.Response(200, json=body))).complete(REQUEST)
    assert out.finish_reason == "length"


@pytest.mark.parametrize(
    ("status", "headers", "error"),
    [
        (429, {"retry-after": "12"}, ProviderRateLimitedError),
        (500, {}, ProviderAmbiguousError),
        (502, {}, ProviderAmbiguousError),
        (504, {}, ProviderAmbiguousError),
        (408, {}, ProviderAmbiguousError),
        (404, {}, ProviderRejectedError),
        (503, {}, ProviderUnavailableError),
        (401, {}, ProviderRejectedError),
        (403, {}, ProviderRejectedError),
        (400, {}, ProviderRejectedError),
    ],
)
async def test_http_errors_map_to_the_gateway_error_taxonomy(
    status: int, headers: dict[str, str], error: type[Exception]
) -> None:
    p = provider(httpx.MockTransport(lambda r: httpx.Response(status, headers=headers, json={"error": "x"})))
    with pytest.raises(error) as exc:
        await p.complete(REQUEST)
    if status == 429:
        assert isinstance(exc.value, ProviderRateLimitedError) and exc.value.retry_after_s == 12.0
    if status in (401, 403):
        assert exc.value.code == "provider_auth_failed"  # type: ignore[attr-defined]


async def test_transport_failures_map_to_timeout_and_unavailable() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(ProviderTimeoutError):
        await provider(httpx.MockTransport(timeout)).complete(REQUEST)
    with pytest.raises(ProviderUnavailableError):
        await provider(httpx.MockTransport(refused)).complete(REQUEST)


async def test_a_malformed_success_body_is_ambiguous_because_it_may_have_been_billed() -> None:
    p = provider(httpx.MockTransport(lambda r: httpx.Response(200, text="<html>not json</html>")))
    with pytest.raises(ProviderAmbiguousError) as exc:
        await p.complete(REQUEST)
    assert exc.value.code == "provider_bad_response"


async def test_the_key_never_appears_in_repr_or_in_errors() -> None:
    p = provider(
        httpx.MockTransport(lambda r: httpx.Response(401, json={"error": FAKE_KEY.get_secret_value()}))
    )
    assert FAKE_KEY.get_secret_value() not in repr(p) and FAKE_KEY.get_secret_value() not in str(p)
    with pytest.raises(ProviderRejectedError) as exc:
        await p.complete(REQUEST)
    assert FAKE_KEY.get_secret_value() not in str(exc.value) and FAKE_KEY.get_secret_value() not in repr(
        exc.value
    )


def test_an_empty_key_cannot_build_the_adapter() -> None:
    with pytest.raises(ValueError):
        OpenAIProvider(SecretStr(""))


def test_images_ride_on_last_user_turn_as_input_image_parts() -> None:
    from app.ai.types import ImagePart

    request = ModelRequest(
        model="some-model",
        messages=(ChatMessage("system", "sys"), ChatMessage("user", "describe")),
        images=(ImagePart("image/png", b"\x89PNGfake"),),
    )
    payload = OpenAIProvider(FAKE_KEY).build_payload(request)
    assert payload["input"][0] == {"role": "system", "content": "sys"}
    content = payload["input"][1]["content"]
    assert content[0] == {"type": "input_text", "text": "describe"}
    assert content[1]["type"] == "input_image"
    assert content[1]["image_url"].startswith("data:image/png;base64,")
    assert "\x89PNG" not in json.dumps(payload)  # raw bytes never appear, only base64


def test_text_only_payload_is_unchanged_and_repr_hides_images() -> None:
    from app.ai.types import ImagePart

    payload = OpenAIProvider(FAKE_KEY).build_payload(REQUEST)
    assert payload["input"][1] == {"role": "user", "content": "hello"}
    assert "fake" not in repr(ImagePart("image/png", b"fakebytes"))


# ── the explicit Chat Completions mode (ADVISORAI_OPENAI_API=chat) ────────────────────────────────────
from app.ai.providers.openai import OpenAIChatProvider  # noqa: E402

CHAT_OK = {
    "id": "chatcmpl_1",
    "model": "some-model-2026",
    "choices": [
        {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": '{"a": "b"}'}}
    ],
    "usage": {"prompt_tokens": 11, "completion_tokens": 7},
}


def chat(handler: httpx.MockTransport, **kwargs: object) -> OpenAIChatProvider:
    return OpenAIChatProvider(FAKE_KEY, client=httpx.AsyncClient(transport=handler), **kwargs)  # type: ignore[arg-type]


async def test_chat_mode_posts_to_chat_completions_with_the_chat_payload_shape() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json=CHAT_OK)

    result = await chat(httpx.MockTransport(handler)).complete(REQUEST)
    assert seen["url"].endswith("/chat/completions") and not seen["url"].endswith("/responses")
    body = seen["body"]
    assert body["max_completion_tokens"] == 321 and body["store"] is False and "input" not in body
    assert body["messages"][1] == {"role": "user", "content": "hello"}
    assert (
        body["response_format"]["json_schema"]["name"] == "Out"
        and body["response_format"]["type"] == "json_schema"
    )
    assert seen["auth"] == f"Bearer {FAKE_KEY.get_secret_value()}"
    assert (result.text, result.finish_reason, result.usage.input_tokens, result.usage.output_tokens) == (
        '{"a": "b"}',
        "stop",
        11,
        7,
    )


def test_chat_mode_attaches_images_to_the_last_user_turn_as_image_url_parts() -> None:
    from app.ai.types import ImagePart

    request = ModelRequest(
        model="m",
        messages=(ChatMessage("system", "sys"), ChatMessage("user", "describe")),
        images=(ImagePart("image/png", b"\x89PNGfake"),),
    )
    content = OpenAIChatProvider(FAKE_KEY).build_payload(request)["messages"][1]["content"]
    assert content[0] == {"type": "text", "text": "describe"}
    assert content[1]["type"] == "image_url" and content[1]["image_url"]["url"].startswith(
        "data:image/png;base64,"
    )
    assert "PNGfake" not in json.dumps(content)  # raw bytes never appear, only base64


@pytest.mark.parametrize(
    ("reason", "message", "expected"),
    [
        ("length", {"role": "assistant", "content": "{"}, "length"),
        ("content_filter", {"role": "assistant", "content": None}, "refusal"),
        ("stop", {"role": "assistant", "content": None, "refusal": "no"}, "refusal"),
    ],
)
async def test_chat_mode_never_trusts_truncated_or_refused_output(
    reason: str, message: dict[str, Any], expected: str
) -> None:
    body = {**CHAT_OK, "choices": [{"index": 0, "finish_reason": reason, "message": message}]}
    result = await chat(httpx.MockTransport(lambda r: httpx.Response(200, json=body))).complete(REQUEST)
    assert result.finish_reason == expected


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, ProviderRejectedError),
        (429, ProviderRateLimitedError),
        (503, ProviderUnavailableError),
        (500, ProviderAmbiguousError),
    ],
)
async def test_chat_mode_maps_errors_like_the_responses_mode_and_never_echoes_the_body(
    status: int, error: type[Exception]
) -> None:
    transport = httpx.MockTransport(
        lambda r: httpx.Response(status, json={"error": {"message": "secret prompt text"}})
    )
    with pytest.raises(error) as caught:
        await chat(transport).complete(REQUEST)
    assert "secret prompt text" not in repr(caught.value) and FAKE_KEY.get_secret_value() not in repr(
        caught.value
    )


async def test_chat_mode_a_200_without_usage_or_choices_is_ambiguous_not_a_success() -> None:
    for bad in ({**CHAT_OK, "usage": None}, {**CHAT_OK, "choices": []}):
        with pytest.raises(ProviderAmbiguousError):
            await chat(httpx.MockTransport(lambda r, b=bad: httpx.Response(200, json=b))).complete(REQUEST)


def test_the_default_provider_is_still_the_responses_api_and_chat_is_explicit() -> None:
    from types import SimpleNamespace

    from app.ai.factory import build_provider
    from app.core.config import Settings

    assert Settings(_env_file=None).openai_api == "responses"  # the default never changes by itself
    assert Settings(_env_file=None, openai_api="chat").openai_api == "chat"
    key = SecretStr("x" * 30)

    def settings(api: str) -> Any:
        return SimpleNamespace(
            ai_provider="openai",
            openai_api_key=key,
            openai_base_url="https://api.openai.com/v1",
            openai_api=api,
            ai_reasoning_effort="none",
        )

    assert type(build_provider(settings("responses"))) is OpenAIProvider
    assert type(build_provider(settings("chat"))) is OpenAIChatProvider
    assert "x" * 30 not in repr(OpenAIChatProvider(key))


def test_chat_mode_sends_an_explicit_none_effort_but_responses_mode_still_omits_it() -> None:
    assert (
        OpenAIChatProvider(FAKE_KEY, reasoning_effort="none").build_payload(REQUEST)["reasoning_effort"]
        == "none"
    )
    assert (
        OpenAIChatProvider(FAKE_KEY, reasoning_effort="low").build_payload(REQUEST)["reasoning_effort"]
        == "low"
    )
    assert "reasoning_effort" not in OpenAIChatProvider(FAKE_KEY).build_payload(
        REQUEST
    )  # unset: the model default
    assert "reasoning" not in OpenAIProvider(FAKE_KEY, reasoning_effort="none").build_payload(REQUEST)
