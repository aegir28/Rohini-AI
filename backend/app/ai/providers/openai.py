"""OpenAI adapter over plain HTTPS (httpx): no vendor SDK, so no new dependency. It speaks the Responses API
wire format (`POST /responses`, JSON-Schema structured output).

STATUS: DISABLED / UNVERIFIED. Nothing in this repository enables this adapter: the registry marks the
provider `unverified` and the gateway refuses a provider that is not verified. It has only ever been exercised
against a local wire-compatible test server (backend/tests/wire_provider.py), never against the live API.
`store: false` is sent, but that is a request parameter, NOT proof of zero retention (the provider's own abuse
monitoring may still keep data unless a zero-retention arrangement is in place, which this project does not
hold).

What this module guarantees, whatever the provider (or the network) does:

* The key is a SecretStr from the BACKEND environment, put in the Authorization header at call time. It is
  never logged, never in a repr, never in an exception, never in an error code. Errors are fixed codes: no
  response body (it can echo the prompt) and no exception text (it can carry a URL) ever leaves this module.
* The key is only ever sent over HTTPS (plain HTTP is accepted for a loopback host only: the local test
  server).
* Every failure is classified, deterministically, into exactly one of:
    - RETRYABLE, certainly not processed: connect failure, 429, 503. A retry cannot be billed twice.
    - AMBIGUOUS, may have been processed and billed: read/write timeout, connection lost after sending, 408,
      any other 5xx, an unexpected 2xx, a 2xx whose body cannot be parsed, a failed/unknown generation
      status, or a 2xx without authoritative usage. NEVER retried; the gateway records its worst-case cost.
    - REJECTED, definitely not billed: 401/403, other 4xx, a redirect. Retrying cannot help.
  (The split of 5xx codes is an ASSUMPTION made conservatively: the provider's own error documentation could
  not be read from this environment.)
* Usage is taken from the provider's own `usage` object. If it is absent or malformed the call is AMBIGUOUS
  (`provider_usage_missing`): usage is never fabricated.
"""

import base64
from typing import Any
from urllib.parse import urlsplit

import httpx
from pydantic import SecretStr

from app.ai.image_convert import for_vision_api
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

DEFAULT_BASE_URL = "https://api.openai.com/v1"
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
_SAFE_ID = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-")


def _safe_id(value: object) -> str | None:
    """A provider request id for correlation, only if it is plainly an identifier (never echoed free text)."""
    if isinstance(value, str) and 1 <= len(value) <= 128 and set(value) <= _SAFE_ID:
        return value
    return None


def _non_negative_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _data_url(mime_type: str, data: bytes) -> str:
    """The image as a base64 data URL; HEIC/HEIF is converted to JPEG first (OpenAI rejects them)."""
    mime_type, data = for_vision_api(mime_type, data)
    return f"data:{mime_type};base64,{base64.b64encode(data).decode('ascii')}"


def _usage(tokens_in: int, tokens_out: int, details: object) -> Usage:
    """The call's `Usage`, with the prompt-cache breakdown when the provider reports one.

    `details` is the provider's own `input_tokens_details` / `prompt_tokens_details`. An absent breakdown (or
    an absent / null field in it) means 0: those tokens are plain input. A breakdown that is present but
    cannot be trusted (a negative or non-integer count, or cached + cache-write tokens exceeding the input
    tokens) makes the call AMBIGUOUS, like missing usage: it was paid, but not by an amount we can trust, so
    it is never guessed."""
    cached = write = 0
    if isinstance(details, dict):
        for key in ("cached_tokens", "cache_write_tokens"):
            raw = details.get(key)
            if raw is None:
                continue
            count = _non_negative_int(raw)
            if count is None:
                raise ProviderAmbiguousError("provider_usage_inconsistent")
            if key == "cached_tokens":
                cached = count
            else:
                write = count
    elif details is not None:
        raise ProviderAmbiguousError("provider_usage_inconsistent")
    if cached + write > tokens_in:
        raise ProviderAmbiguousError("provider_usage_inconsistent")
    return Usage(tokens_in, tokens_out, cached, write)


class OpenAIProvider:
    name = "openai"
    _path = "/responses"
    # The Responses API takes `input_image` parts (base64 data URLs) on a user turn. UNVERIFIED against the
    # live model: whether the chosen model accepts images is a registry/verification question, not assumed.
    supports_images = True

    def __init__(
        self,
        api_key: SecretStr,
        *,
        base_url: str = DEFAULT_BASE_URL,
        client: httpx.AsyncClient | None = None,
        strict_schema: bool = False,
        reasoning_effort: str | None = None,
    ) -> None:
        if not api_key.get_secret_value():
            raise ValueError("an API key is required to build the OpenAI adapter")
        parts = urlsplit(base_url)
        if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in _LOOPBACK):
            # The Authorization header never travels in clear text (loopback: the local test server only).
            raise ValueError("the provider base URL must be https")
        self._key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(follow_redirects=False)
        self._strict = strict_schema
        self._effort = None if reasoning_effort in (None, "none") else reasoning_effort

    def __repr__(self) -> str:  # never show the key, even by accident
        return f"OpenAIProvider(base_url={self._base_url!r}, key=[redacted])"

    @staticmethod
    def _input(request: ModelRequest) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = [{"role": m.role, "content": m.content} for m in request.messages]
        if not request.images:
            return items
        # Images ride on the last user turn as base64 data URLs; the bytes exist only inside this payload.
        parts: list[dict[str, Any]] = [
            {"type": "input_image", "image_url": _data_url(img.mime_type, img.data)} for img in request.images
        ]
        for item in reversed(items):
            if item["role"] == "user":
                item["content"] = [{"type": "input_text", "text": item["content"]}, *parts]
                return items
        return [*items, {"role": "user", "content": parts}]

    def build_payload(self, request: ModelRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": request.model,
            "input": self._input(request),
            "max_output_tokens": request.max_output_tokens,
            "store": False,
        }
        if request.cache_key:
            payload["prompt_cache_key"] = request.cache_key
        effort = request.reasoning_effort or self._effort
        if effort and effort != "none":
            payload["reasoning"] = {"effort": effort}
        elif (
            request.temperature is not None
        ):  # the Responses API has no seed; reasoning models reject temperature
            payload["temperature"] = request.temperature
        if request.response_schema is not None:
            payload["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": request.schema_name,
                    "schema": dict(request.response_schema),
                    "strict": self._strict,
                }
            }
        return payload

    async def complete(self, request: ModelRequest) -> ModelResponse:
        try:
            response = await self._client.post(
                f"{self._base_url}{self._path}",
                json=self.build_payload(request),
                headers={"Authorization": f"Bearer {self._key.get_secret_value()}"},
                timeout=request.timeout_s,
            )
        except (httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ConnectError):
            raise ProviderUnavailableError from None  # never sent: safe to retry
        except httpx.TimeoutException:
            raise ProviderTimeoutError from None  # sent, no answer in time: may have been billed
        except httpx.TransportError:
            raise ProviderAmbiguousError("provider_connection_lost") from None
        except httpx.HTTPError:
            raise ProviderAmbiguousError("provider_transport_error") from None
        return self._parse(response, request)

    def _body(self, response: httpx.Response) -> dict[str, Any]:
        """The decoded JSON body of a 200, or a classified provider error (see the module docstring)."""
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
        return body

    def _parse(self, response: httpx.Response, request: ModelRequest) -> ModelResponse:
        body = self._body(response)
        usage = body.get("usage")
        tokens_in = _non_negative_int(usage.get("input_tokens")) if isinstance(usage, dict) else None
        tokens_out = _non_negative_int(usage.get("output_tokens")) if isinstance(usage, dict) else None
        if tokens_in is None or tokens_out is None:
            raise ProviderAmbiguousError("provider_usage_missing")  # paid, but not by an amount we can trust

        generation = body.get("status")
        if generation not in (None, "completed", "incomplete"):
            raise ProviderAmbiguousError("provider_generation_failed")
        output = body.get("output")
        if not isinstance(output, list):
            raise ProviderAmbiguousError("provider_bad_response")
        pieces: list[str] = []
        refused = False
        for item in output:
            if not isinstance(item, dict) or item.get("type") != "message":
                continue
            for part in item.get("content") or []:
                if not isinstance(part, dict):
                    raise ProviderAmbiguousError("provider_bad_response")
                if part.get("type") == "refusal":
                    refused = True
                elif part.get("type") == "output_text":
                    if not isinstance(part.get("text"), str):
                        raise ProviderAmbiguousError("provider_bad_response")
                    pieces.append(part["text"])
        reason = (body.get("incomplete_details") or {}).get("reason") if generation == "incomplete" else None
        if refused or reason == "content_filter":
            finish = "refusal"
        elif generation == "incomplete":
            finish = "length"  # truncated output is never trusted by the gateway
        else:
            finish = "stop"
        model = body.get("model")
        return ModelResponse(
            text="".join(pieces),
            usage=_usage(
                tokens_in, tokens_out, usage.get("input_tokens_details") if isinstance(usage, dict) else None
            ),
            model=model if isinstance(model, str) and model else request.model,
            provider=self.name,
            finish_reason=finish,
            provider_request_id=_safe_id(body.get("id")) or _safe_id(response.headers.get("x-request-id")),
        )


class OpenAIChatProvider(OpenAIProvider):
    """The same provider over the Chat Completions API (`POST /chat/completions`), for a key that has the
    `model.request` scope but not the Responses scope. Selected ONLY by the explicit setting
    `ADVISORAI_OPENAI_API=chat`; the default stays the Responses API and nothing switches silently.

    Same guarantees as the base class (fixed error codes, no key or body in any error, usage taken from the
    provider's own `usage`, truncated output reported as "length" and never trusted)."""

    _path = "/chat/completions"

    def __init__(self, *args: Any, reasoning_effort: str | None = None, **kwargs: Any) -> None:
        super().__init__(*args, reasoning_effort=reasoning_effort, **kwargs)
        # A reasoning model spends its output budget on hidden thinking; with too little budget it returns
        # NOTHING (finish "length", empty text). Here an explicit "none" is SENT (Responses mode omits it), so
        # thinking can be switched off for a model that supports it. Unset sends nothing: the model's default.
        self._effort = reasoning_effort

    @staticmethod
    def _messages(request: ModelRequest) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = [{"role": m.role, "content": m.content} for m in request.messages]
        if not request.images:
            return messages
        # Images ride on the last user turn as base64 data URLs; the bytes exist only inside this payload.
        parts: list[dict[str, Any]] = [
            {"type": "image_url", "image_url": {"url": _data_url(img.mime_type, img.data), "detail": "high"}}
            for img in request.images
        ]
        for message in reversed(messages):
            if message["role"] == "user":
                message["content"] = [{"type": "text", "text": message["content"]}, *parts]
                return messages
        return [*messages, {"role": "user", "content": parts}]

    def build_payload(self, request: ModelRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": self._messages(request),
            "max_completion_tokens": request.max_output_tokens,
            "store": False,
        }
        effort = request.reasoning_effort or self._effort
        if effort:
            payload["reasoning_effort"] = effort
        else:  # reasoning models reject sampling controls
            if request.temperature is not None:
                payload["temperature"] = request.temperature
            if request.seed is not None:
                payload["seed"] = request.seed
        if request.response_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name,
                    "schema": dict(request.response_schema),
                    "strict": self._strict,
                },
            }
        return payload

    def _parse(self, response: httpx.Response, request: ModelRequest) -> ModelResponse:
        body = self._body(response)
        usage = body.get("usage")
        tokens_in = _non_negative_int(usage.get("prompt_tokens")) if isinstance(usage, dict) else None
        tokens_out = _non_negative_int(usage.get("completion_tokens")) if isinstance(usage, dict) else None
        if tokens_in is None or tokens_out is None:
            raise ProviderAmbiguousError("provider_usage_missing")  # paid, but not by an amount we can trust
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ProviderAmbiguousError("provider_bad_response")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise ProviderAmbiguousError("provider_bad_response")
        content = message.get("content")
        if content is not None and not isinstance(content, str):
            raise ProviderAmbiguousError("provider_bad_response")
        reason = choices[0].get("finish_reason")
        if message.get("refusal") or reason == "content_filter":
            finish = "refusal"
        elif reason == "length":
            finish = "length"  # truncated output is never trusted by the gateway
        elif reason in (None, "stop"):
            finish = "stop"
        else:
            raise ProviderAmbiguousError("provider_generation_failed")
        model = body.get("model")
        return ModelResponse(
            text=content or "",
            usage=_usage(
                tokens_in, tokens_out, usage.get("prompt_tokens_details") if isinstance(usage, dict) else None
            ),
            model=model if isinstance(model, str) and model else request.model,
            provider=self.name,
            finish_reason=finish,
            provider_request_id=_safe_id(body.get("id")) or _safe_id(response.headers.get("x-request-id")),
        )

    def __repr__(self) -> str:
        return f"OpenAIChatProvider(base_url={self._base_url!r}, key=[redacted])"
