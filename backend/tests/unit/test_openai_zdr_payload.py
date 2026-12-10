"""Both OpenAI adapters only ever send a request shape that keeps application state off the provider.

This does NOT prove Zero Data Retention (that is an account/contract fact: see docs/production-readiness/16). It guards the
code side: `store` is false, only the documented keys are sent, and no feature that stores objects at the provider
(conversations, stored responses, files, vector stores, background jobs, extended prompt caching, tools) can be added
without this test failing and a person re-checking eligibility. No network, no key."""

import pytest
from pydantic import SecretStr

from app.ai.providers.openai import OpenAIChatProvider, OpenAIProvider
from app.ai.types import ChatMessage, ImagePart, ModelRequest

KEY = SecretStr("sk-test-" + "x" * 32)
SCHEMA = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}

RESPONSES_ALLOWED = {"model", "input", "max_output_tokens", "store", "reasoning", "text", "temperature"}
CHAT_ALLOWED = {
    "model",
    "messages",
    "max_completion_tokens",
    "store",
    "reasoning_effort",
    "response_format",
    "temperature",
    "seed",
}
FORBIDDEN = {
    "previous_response_id",
    "conversation",
    "background",
    "prompt_cache_key",
    "prompt_cache_retention",
    "tools",
    "tool_choice",
    "file_ids",
    "vector_store_ids",
    "metadata",
    "include",
    "user",
    "safety_identifier",
    "service_tier",
    "modalities",
    "audio",
}


def request(with_image: bool, schema: bool) -> ModelRequest:
    return ModelRequest(
        model="m",
        messages=(ChatMessage("system", "s"), ChatMessage("user", "describe")),
        images=(ImagePart("image/png", b"\x89PNG-synthetic"),) if with_image else (),
        response_schema=SCHEMA if schema else None,
        schema_name="out" if schema else "",
        reasoning_effort="low",
    )


@pytest.mark.parametrize("with_image", [False, True])
@pytest.mark.parametrize("schema", [False, True])
def test_responses_payload_has_only_known_keys_and_never_stores(with_image: bool, schema: bool) -> None:
    payload = OpenAIProvider(KEY).build_payload(request(with_image, schema))
    assert payload["store"] is False
    assert set(payload) <= RESPONSES_ALLOWED
    assert not (set(payload) & FORBIDDEN)


@pytest.mark.parametrize("with_image", [False, True])
@pytest.mark.parametrize("schema", [False, True])
def test_chat_payload_has_only_known_keys_and_never_stores(with_image: bool, schema: bool) -> None:
    payload = OpenAIChatProvider(KEY).build_payload(request(with_image, schema))
    assert payload["store"] is False
    assert set(payload) <= CHAT_ALLOWED
    assert not (set(payload) & FORBIDDEN)


def test_images_travel_inline_and_never_as_stored_file_references() -> None:
    body = str(OpenAIProvider(KEY).build_payload(request(True, False))["input"])
    assert "data:image/png;base64," in body
    assert "file_id" not in body and "file-" not in body


def test_the_endpoints_are_the_two_documented_ones() -> None:
    assert OpenAIProvider._path == "/responses"
    assert OpenAIChatProvider._path == "/chat/completions"
