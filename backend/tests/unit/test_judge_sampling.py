"""Temperature and seed reach the provider only where the provider and model accept them (the bench judge)."""

from typing import Any

from pydantic import SecretStr

from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.openai import OpenAIChatProvider, OpenAIProvider
from app.ai.types import ChatMessage, ModelRequest

KEY = SecretStr("sk-test-" + "x" * 32)


def _req(**kw: Any) -> ModelRequest:
    return ModelRequest(model="m", messages=(ChatMessage("user", "Hi"),), **kw)


def test_default_requests_send_no_sampling_controls() -> None:
    for p in (OpenAIProvider(KEY), OpenAIChatProvider(KEY)):
        body = p.build_payload(_req())
        assert "temperature" not in body and "seed" not in body
    assert "temperature" not in GeminiProvider(SecretStr("k")).build_payload(_req())["generationConfig"]


def test_chat_sends_temperature_and_seed_without_reasoning() -> None:
    body = OpenAIChatProvider(KEY).build_payload(_req(temperature=0.0, seed=7))
    assert body["temperature"] == 0.0 and body["seed"] == 7


def test_reasoning_models_never_get_sampling_controls() -> None:
    body = OpenAIChatProvider(KEY).build_payload(_req(temperature=0.0, seed=7, reasoning_effort="low"))
    assert "temperature" not in body and "seed" not in body
    body = OpenAIProvider(KEY).build_payload(_req(temperature=0.0, seed=7, reasoning_effort="low"))
    assert "temperature" not in body and "seed" not in body


def test_responses_api_sends_temperature_but_has_no_seed() -> None:
    body = OpenAIProvider(KEY).build_payload(_req(temperature=0.0, seed=7))
    assert body["temperature"] == 0.0 and "seed" not in body


def test_gemini_sends_both() -> None:
    gen = GeminiProvider(SecretStr("k")).build_payload(_req(temperature=0.0, seed=7))["generationConfig"]
    assert gen["temperature"] == 0.0 and gen["seed"] == 7
