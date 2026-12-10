"""Provider-neutral request/response types and the error taxonomy of the AI gateway."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Literal["system", "user"]
    content: str


@dataclass(frozen=True, slots=True)
class ImagePart:
    """One image attached to the user turn. Raw bytes: never logged, never in a repr, never persisted by the
    gateway. Only an adapter that accepts images (`supports_images`) receives it."""

    mime_type: str
    data: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class ModelRequest:
    """What an adapter receives. Already de-identified and already routed to a concrete model."""

    model: str
    messages: tuple[ChatMessage, ...]
    # JSON Schema the output must follow (structured output), if any.
    response_schema: Mapping[str, Any] | None = None
    schema_name: str = "output"
    max_output_tokens: int = 1024
    timeout_s: float = 60.0
    # Provider-neutral hint ("minimal" / "low" / "medium" / "high"); None keeps the adapter default.
    reasoning_effort: str | None = None
    # Images for the user turn (a multimodal call). Empty for every text-only call.
    images: tuple[ImagePart, ...] = ()
    # Groups the calls that share a long prompt prefix (one run's specialists) so the provider can route them
    # to one prompt cache. An opaque hash, never a case or user id. None = no hint.
    cache_key: str | None = None
    # Sampling controls for calls that must repeat (the bench judge). Sent only where the provider and model
    # accept them: never alongside reasoning (OpenAI reasoning models reject `temperature`). None = default.
    temperature: float | None = None
    seed: int | None = None


@dataclass(frozen=True, slots=True)
class Usage:
    """Tokens a call used. `input_tokens` is ALL prompt tokens; `cached_input_tokens` and `cache_write_tokens`
    are the parts of it the provider reports as read from / written to its prompt cache (never added on top
    of it). A provider that reports no cache breakdown leaves both at 0, so every token is plain input."""

    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0
    cache_write_tokens: int = 0

    def __post_init__(self) -> None:
        counts = (self.input_tokens, self.output_tokens, self.cached_input_tokens, self.cache_write_tokens)
        if any(c < 0 for c in counts):
            raise ValueError("token counts cannot be negative")
        if self.cached_input_tokens + self.cache_write_tokens > self.input_tokens:
            raise ValueError("cached and cache-write tokens cannot exceed the input tokens (they overlap)")

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cached_input_tokens + other.cached_input_tokens,
            self.cache_write_tokens + other.cache_write_tokens,
        )


@dataclass(frozen=True, slots=True)
class ModelResponse:
    text: str
    usage: Usage
    model: str
    provider: str
    finish_reason: str = "stop"
    provider_request_id: str | None = None


# ── errors ─────────────────────────────────────────────────────────────────────────────────────────
_SAFE_CODE = re.compile(r"[a-z][a-z0-9_]{0,63}")


class AIError(Exception):
    """Base. `code` is a short machine code; the message never contains prompt or document content."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class ProviderError(AIError):
    """A provider call failed.

    `retryable`: the request was certainly NOT processed (never sent, rate-limited, overloaded), so sending it
    again cannot be billed twice. `ambiguous`: the request may have been processed and billed even though no
    usable answer came back (a read timeout, a 5xx after the request was sent, a malformed 2xx). An ambiguous
    failure is NEVER retried (that could pay twice) and its cost is recorded at the worst-case estimate."""

    retryable = False
    ambiguous = False


class ProviderRateLimitedError(ProviderError):
    retryable = True

    def __init__(self, retry_after_s: float | None = None):
        super().__init__("provider_rate_limited")
        self.retry_after_s = retry_after_s


class ProviderTimeoutError(ProviderError):
    """Sent, and no answer arrived in time: the provider may still have processed (and billed) it."""

    ambiguous = True

    def __init__(self) -> None:
        super().__init__("provider_timeout")


class ProviderAmbiguousError(ProviderError):
    """Sent, but the outcome is unknown or unusable: connection lost mid-request, a 5xx other than 503, a 2xx
    whose body cannot be parsed or has no usage. Never retried; cost recorded at the worst-case estimate."""

    ambiguous = True


class ProviderUnavailableError(ProviderError):
    retryable = True

    def __init__(self) -> None:
        super().__init__("provider_unavailable")


class ProviderRejectedError(ProviderError):
    """Bad request, auth failure, content refusal: trying again will not help."""

    retryable = False


class AIConfigError(AIError):
    """The gateway is not configured to make this call (missing key, model not set)."""


class GatewayError(AIError):
    """The gateway refused or could not complete a call. Codes: pii_blocked, budget_exceeded,
    model_not_configured, provider_failed, schema_validation_failed, retries_exhausted."""

    def __init__(
        self, code: str, *, retryable: bool = False, ambiguous: bool = False, cause: str | None = None
    ):
        super().__init__(code)
        self.retryable = retryable
        self.ambiguous = ambiguous
        # The fixed provider error code that ended a retry loop (e.g. provider_rate_limited). Only a code from
        # the provider taxonomy, never a response body, URL, key, prompt or document text.
        self.cause = cause if cause is not None and _SAFE_CODE.fullmatch(cause) else None

    @property
    def detail(self) -> str:
        """`code`, or `code:cause` when the final provider error is known. For logs only: the ledger outcome
        and every equality check on `code` stay as they are (the ledger column only allows [a-z0-9_])."""
        return f"{self.code}:{self.cause}" if self.cause else self.code


@dataclass(slots=True)
class CallContext:
    """Correlation for one call: who/what/where, never what was said."""

    request_id: str | None = None
    run_id: str | None = None
    case_id: str | None = None
    owner_user_id: str | None = None
    node_id: str | None = None
    purpose: str = "unspecified"
    extra: dict[str, str] = field(default_factory=dict)
