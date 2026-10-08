"""OpenRouter adapter (OpenAI-compatible chat completions over plain HTTPS), for SANDBOX VALIDATION ONLY.

It exists so the existing orchestration can be exercised against an open-weights model (for example
`nvidia/nemotron-3-ultra-550b-a55b:free`) to tell whether a failure belongs to one model or to our own
orchestration and validators. It is NOT registered in `registry/models.yaml`, NOT selectable from `Settings`
and NOT built by `build_provider`: a sandbox script constructs it explicitly and gives the gateway an
in-memory registry that records it as `synthetic_test_only`. The privacy gate, the schema validation, the
correction loop, the unsafe-output lint and the quality gates are all unchanged and still judge everything
it returns.

What this adapter does and does not do:

* The free endpoint has no API-level structured output, so the response schema is spelled out in the
  system message (the one thing the adapter adds to a prompt) and the answer is parsed by the gateway's own
  strict `json.loads` + schema validation. The only text cleanup is removing a single surrounding ```json
  fence and a leading `<think>...</think>` block (formatting a reasoning model wraps around an answer);
  nothing inside the JSON is changed, repaired or completed.
* It never accepts images (`supports_images = False`), so the gateway can never route pixels to it.
* The key is a SecretStr sent only in the `Authorization` header, over HTTPS (plain HTTP for loopback
  only). It is never in a URL, repr, exception or log. Errors are fixed codes; no response body or
  exception text leaves here.
* Failures are classified as for the other adapters: retryable (429, 503, never sent), ambiguous
  (timeouts, other 5xx, a body or usage that cannot be trusted), rejected (401/402/403, other 4xx,
  redirects).
"""

import json
import re
from typing import Any
from urllib.parse import urlsplit

import httpx
from pydantic import SecretStr

from app.ai.types import (
    ModelRequest,
    ModelResponse,
    ProviderAmbiguousError,
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    Usage,
)

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
_MODEL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}$")
_SAFE_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_FENCE = re.compile(r"\A\s*```(?:json|JSON)?\s*\n(?P<body>.*?)\n?```\s*\Z", re.S)
_THINK = re.compile(r"\A\s*<think>.*?</think>\s*", re.S)

SCHEMA_INSTRUCTION = (
    "OUTPUT FORMAT: reply with ONE JSON object and nothing else (no markdown, no code fence, no "
    "commentary). It must validate against this JSON Schema exactly; use only the listed keys, omit an "
    "optional key instead of writing null, and follow every enum:\n"
)


def valid_model_id(model: str) -> bool:
    return bool(_MODEL_ID.match(model))


def clean_answer(text: str) -> str:
    """The answer with a leading <think> block and one surrounding code fence removed. Nothing else."""
    text = _THINK.sub("", text, count=1)
    match = _FENCE.match(text)
    return match.group("body") if match else text


class OpenRouterProvider:
    name = "openrouter"
    supports_images = False  # pixels are never sent here: image reading stays on the image-capable provider

    def __init__(
        self,
        api_key: SecretStr,
        *,
        base_url: str = DEFAULT_BASE_URL,
        client: httpx.AsyncClient | None = None,
        expected_model: str | None = None,
    ) -> None:
        if not api_key.get_secret_value():
            raise ValueError("an API key is required to build the OpenRouter adapter")
        parts = urlsplit(base_url)
        if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in _LOOPBACK):
            raise ValueError("the provider base URL must be https")
        if expected_model is not None and not valid_model_id(expected_model):
            raise ValueError("the configured model id is not a plain identifier")
        self._key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(follow_redirects=False)
        self._expected_model = expected_model

    def __repr__(self) -> str:  # never show the key, even by accident
        return f"OpenRouterProvider(base_url={self._base_url!r}, key=[redacted])"

    def build_payload(self, request: ModelRequest) -> dict[str, Any]:
        system = "\n\n".join(m.content for m in request.messages if m.role == "system")
        if request.response_schema is not None:
            schema = json.dumps(request.response_schema, separators=(",", ":"), ensure_ascii=False)
            system = f"{system}\n\n{SCHEMA_INSTRUCTION}{schema}".strip()
        messages: list[dict[str, str]] = [{"role": "system", "content": system}] if system else []
        messages += [{"role": "user", "content": m.content} for m in request.messages if m.role == "user"]
        return {"model": request.model, "messages": messages, "max_tokens": request.max_output_tokens}

    async def complete(self, request: ModelRequest) -> ModelResponse:
        if (
            request.images
            or not valid_model_id(request.model)
            or (self._expected_model is not None and request.model != self._expected_model)
        ):
            raise ProviderRejectedError("provider_model_mismatch")  # nothing was sent
        try:
            response = await self._client.post(
                f"{self._base_url}/chat/completions",
                json=self.build_payload(request),
                headers={"Authorization": f"Bearer {self._key.get_secret_value()}"},
                timeout=request.timeout_s,
            )
        except (httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ConnectError):
            raise ProviderUnavailableError from None
        except httpx.TimeoutException:
            raise ProviderTimeoutError from None
        except httpx.TransportError:
            raise ProviderAmbiguousError("provider_connection_lost") from None
        except httpx.HTTPError:
            raise ProviderAmbiguousError("provider_transport_error") from None
        return self._parse(response, request)

    def _parse(self, response: httpx.Response, request: ModelRequest) -> ModelResponse:
        status = response.status_code
        if status == 429:
            retry_after = response.headers.get("retry-after", "")
            try:
                wait = float(retry_after) if retry_after else None
            except ValueError:
                wait = None
            raise ProviderRateLimitedError(wait if wait is not None and wait >= 0 else None)
        if status == 503:
            raise ProviderUnavailableError
        if status == 408 or status >= 500:
            raise ProviderAmbiguousError("provider_server_error")
        if status in (401, 403):
            raise ProviderRejectedError("provider_auth_failed")
        if status == 402:
            raise ProviderRejectedError("provider_payment_required")
        if 300 <= status < 400:
            raise ProviderRejectedError("provider_unexpected_redirect")
        if status >= 400:
            raise ProviderRejectedError("provider_bad_request")
        if status != 200:
            raise ProviderAmbiguousError("provider_unexpected_status")
        try:
            body = response.json()
        except ValueError:
            raise ProviderAmbiguousError("provider_bad_response") from None
        if not isinstance(body, dict):
            raise ProviderAmbiguousError("provider_bad_response")
        if "error" in body:
            # OpenRouter can answer 200 with an error object (an upstream failure): classified by code only.
            error = body["error"]
            code = error.get("code") if isinstance(error, dict) else None
            if code == 429:
                raise ProviderRateLimitedError(None)
            if code in (401, 403):
                raise ProviderRejectedError("provider_auth_failed")
            raise ProviderAmbiguousError("provider_error_payload")

        usage_raw = body.get("usage")
        tokens_in = _non_negative_int(usage_raw.get("prompt_tokens")) if isinstance(usage_raw, dict) else None
        tokens_out = (
            _non_negative_int(usage_raw.get("completion_tokens")) if isinstance(usage_raw, dict) else None
        )
        if tokens_in is None or tokens_out is None:
            raise ProviderAmbiguousError("provider_usage_missing")  # usage is never fabricated
        served = body.get("model")
        served_model = served if isinstance(served, str) and valid_model_id(served) else request.model
        request_id = (
            body.get("id") if isinstance(body.get("id"), str) and _SAFE_ID.match(body["id"]) else None
        )

        def answer(text: str, finish: str) -> ModelResponse:
            return ModelResponse(
                text=text,
                usage=Usage(tokens_in, tokens_out),
                model=served_model,
                provider=self.name,
                finish_reason=finish,
                provider_request_id=request_id,
            )

        choices = body.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ProviderAmbiguousError("provider_bad_response")
        choice = choices[0]
        message = choice.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if content is not None and not isinstance(content, str):
            raise ProviderAmbiguousError("provider_bad_response")
        finish = choice.get("finish_reason")
        if finish == "content_filter":
            return answer("", "refusal")
        if finish == "length":
            return answer(clean_answer(content or ""), "length")  # truncated: never trusted
        if finish in (None, "stop"):
            return answer(clean_answer(content or ""), "stop")
        raise ProviderAmbiguousError("provider_generation_failed")


def _non_negative_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
