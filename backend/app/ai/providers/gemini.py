"""Google Gemini adapter over plain HTTPS (httpx): no vendor SDK, so no new dependency. It speaks the
Gemini API `generateContent` wire format (JSON-schema structured output through `responseJsonSchema`).

STATUS: BLOCKED BY DEFAULT, SYNTHETIC DATA ONLY. The registry records the provider as
`synthetic_test_only` (never verified: it is not zero retention) and it runs only with
`data_mode=synthetic_only` AND the explicit opt-in `ADVISORAI_GEMINI_SYNTHETIC_ONLY=true`; every other
configuration is refused (see `privacy_gate`). It has only ever been exercised against mocked responses,
never against the live API. The request carries no `store` flag and nothing here is proof of zero
retention: Gemini's unpaid quota may be used by Google to improve its products, and its paid quota keeps
prompts for a limited time for abuse monitoring.

It follows the same contract as the OpenAI adapter, and guarantees, whatever the provider (or the network)
does:

* The key is a SecretStr from the BACKEND environment, sent only in the `x-goog-api-key` header at call
  time: never in the URL (so never in an access log), never in a repr, an exception or an error code.
  Errors are fixed codes: no response body (it can echo the prompt) and no exception text (it can carry a
  URL) ever leaves this module.
* The key is only ever sent over HTTPS (plain HTTP is accepted for a loopback host only: a local test
  server).
* Every failure is classified, deterministically, into exactly one of:
    - RETRYABLE, certainly not processed: connect failure, 429, 503. A retry cannot be billed twice.
    - AMBIGUOUS, may have been processed and billed: read/write timeout, connection lost after sending,
      408, any other 5xx, an unexpected 2xx, a 2xx whose body cannot be parsed, an unusable finish reason,
      or a 2xx without authoritative usage. NEVER retried; the gateway records its worst-case cost.
    - REJECTED, definitely not billed: 401/403, other 4xx, a redirect. Retrying cannot help.
  (The split of 5xx codes is an ASSUMPTION made conservatively, as for the other adapter.)
* Usage is taken from the provider's own `usageMetadata`. Thinking tokens are billed as output, so they
  are added to the output count. If usage is absent or malformed the call is AMBIGUOUS
  (`provider_usage_missing`): usage is never fabricated.
* The model id is checked before anything is sent (a safe identifier, and equal to `expected_model` when
  one is configured), so a mismatch between the registry and the configured model can never reach the
  network.
"""

import base64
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

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
_SAFE_ID = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-")
_MODEL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
# The model refused or filtered the content: never trusted, never returned as an answer.
_REFUSAL_FINISH = frozenset(
    {"SAFETY", "RECITATION", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "LANGUAGE"}
)


def _safe_id(value: object) -> str | None:
    """A provider request id for correlation, only if it is plainly an identifier (never echoed free text)."""
    if isinstance(value, str) and 1 <= len(value) <= 128 and set(value) <= _SAFE_ID:
        return value
    return None


def _non_negative_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _daily_quota_exhausted(response: httpx.Response) -> bool:
    """Whether a 429 says the PER-DAY quota is used up (a quota id such as `GenerateRequestsPerDay...`),
    as opposed to a per-minute limit that clears within the minute. Reads fixed fields only."""
    try:
        body = response.json()
        details = body["error"]["details"]
    except (ValueError, KeyError, TypeError):
        return False
    if not isinstance(details, list):
        return False
    for detail in details:
        violations = detail.get("violations") if isinstance(detail, dict) else None
        for violation in violations if isinstance(violations, list) else []:
            quota_id = violation.get("quotaId") if isinstance(violation, dict) else None
            if isinstance(quota_id, str) and "PerDay" in quota_id:
                return True
    return False


def valid_model_id(model: str) -> bool:
    """A Gemini model id is a plain token (for example `gemini-...`): no slash, query or other URL syntax."""
    return bool(_MODEL_ID.match(model))


class GeminiProvider:
    name = "gemini"
    supports_images = True  # the Gemini API takes inline image parts in `generateContent`

    def __init__(
        self,
        api_key: SecretStr,
        *,
        base_url: str = DEFAULT_BASE_URL,
        client: httpx.AsyncClient | None = None,
        expected_model: str | None = None,
    ) -> None:
        if not api_key.get_secret_value():
            raise ValueError("an API key is required to build the Gemini adapter")
        parts = urlsplit(base_url)
        if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in _LOOPBACK):
            # The key never travels in clear text (loopback: a local test server only).
            raise ValueError("the provider base URL must be https")
        if expected_model is not None and not valid_model_id(expected_model):
            raise ValueError("the configured Gemini model id is not a plain identifier")
        self._key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(follow_redirects=False)
        self._expected_model = expected_model

    def __repr__(self) -> str:  # never show the key, even by accident
        return f"GeminiProvider(base_url={self._base_url!r}, key=[redacted])"

    def build_payload(self, request: ModelRequest) -> dict[str, Any]:
        system = "\n\n".join(m.content for m in request.messages if m.role == "system")
        contents = [
            {"role": "user", "parts": [{"text": m.content}]} for m in request.messages if m.role == "user"
        ]
        if request.images:
            # Images ride on the last user turn as inline data (base64). The bytes exist only in this payload.
            if not contents:
                contents = [{"role": "user", "parts": []}]
            contents[-1]["parts"] = [
                *contents[-1]["parts"],
                *[
                    {
                        "inlineData": {
                            "mimeType": img.mime_type,
                            "data": base64.b64encode(img.data).decode("ascii"),
                        }
                    }
                    for img in request.images
                ],
            ]
        generation: dict[str, Any] = {"maxOutputTokens": request.max_output_tokens}
        if request.temperature is not None:
            generation["temperature"] = request.temperature
        if request.seed is not None:
            generation["seed"] = request.seed
        if request.response_schema is not None:
            generation["responseMimeType"] = "application/json"
            generation["responseJsonSchema"] = dict(request.response_schema)
        payload: dict[str, Any] = {"contents": contents, "generationConfig": generation}
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        return payload

    async def complete(self, request: ModelRequest) -> ModelResponse:
        if not valid_model_id(request.model) or (
            self._expected_model is not None and request.model != self._expected_model
        ):
            # Nothing was sent: the registry and the configured model disagree, or the id is not a token.
            raise ProviderRejectedError("provider_model_mismatch")
        try:
            response = await self._client.post(
                f"{self._base_url}/models/{request.model}:generateContent",
                json=self.build_payload(request),
                headers={"x-goog-api-key": self._key.get_secret_value()},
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

    def _parse(self, response: httpx.Response, request: ModelRequest) -> ModelResponse:
        status = response.status_code
        if status == 429 and _daily_quota_exhausted(response):
            # The day's quota is spent (it resets in hours). Retrying, or waiting between retries, cannot help
            # and would only hold every specialist for minutes: say so at once. Not billed, so a rejection.
            raise ProviderRejectedError("provider_daily_quota_exhausted")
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

        meta = body.get("usageMetadata")
        if not isinstance(meta, dict):
            raise ProviderAmbiguousError("provider_usage_missing")
        tokens_in = _non_negative_int(meta.get("promptTokenCount"))
        # A blocked prompt can come back with no candidates and no candidate count: that is zero output.
        raw_out = meta.get("candidatesTokenCount")
        tokens_out = 0 if raw_out is None else _non_negative_int(raw_out)
        raw_thoughts = meta.get("thoughtsTokenCount")
        thoughts = 0 if raw_thoughts is None else _non_negative_int(raw_thoughts)
        if tokens_in is None or tokens_out is None or thoughts is None:
            raise ProviderAmbiguousError("provider_usage_missing")  # paid, but not by an amount we can trust
        usage = Usage(tokens_in, tokens_out + thoughts)  # thinking is billed as output

        version = body.get("modelVersion")
        served = version if isinstance(version, str) and _MODEL_ID.match(version) else request.model
        request_id = _safe_id(body.get("responseId")) or _safe_id(response.headers.get("x-request-id"))

        def answer(text: str, finish: str) -> ModelResponse:
            return ModelResponse(
                text=text,
                usage=usage,
                model=served,
                provider=self.name,
                finish_reason=finish,
                provider_request_id=request_id,
            )

        candidates = body.get("candidates")
        feedback = body.get("promptFeedback")
        blocked = isinstance(feedback, dict) and bool(feedback.get("blockReason"))
        if blocked or candidates is None or (isinstance(candidates, list) and not candidates):
            # The prompt, or every answer, was filtered: a refusal, never an answer.
            return answer("", "refusal")
        if not isinstance(candidates, list) or not isinstance(candidates[0], dict):
            raise ProviderAmbiguousError("provider_bad_response")
        candidate = candidates[0]

        finish = candidate.get("finishReason")
        if finish is not None and not isinstance(finish, str):
            raise ProviderAmbiguousError("provider_bad_response")
        content = candidate.get("content")
        pieces: list[str] = []
        if isinstance(content, dict):
            parts = content.get("parts")
            if parts is not None and not isinstance(parts, list):
                raise ProviderAmbiguousError("provider_bad_response")
            for part in parts or []:
                if not isinstance(part, dict):
                    raise ProviderAmbiguousError("provider_bad_response")
                if part.get("thought") is True:
                    continue  # a thought summary is not the answer
                text = part.get("text")
                if text is None:
                    continue  # for example a function call: not part of the text answer
                if not isinstance(text, str):
                    raise ProviderAmbiguousError("provider_bad_response")
                pieces.append(text)
        elif content is not None:
            raise ProviderAmbiguousError("provider_bad_response")

        if finish in _REFUSAL_FINISH:
            return answer("", "refusal")
        if finish == "MAX_TOKENS":
            return answer("".join(pieces), "length")  # truncated: never trusted
        if finish in (None, "STOP", "FINISH_REASON_UNSPECIFIED"):
            return answer("".join(pieces), "stop")
        raise ProviderAmbiguousError("provider_generation_failed")  # OTHER, malformed call, ...: unusable
