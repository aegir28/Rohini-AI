"""When retries run out, the final retryable provider error is kept as a safe fixed code, so a production log can
tell a 429 from a 503. `code` (and so the ledger outcome and every fallback or note lookup) is unchanged."""

import logging

import httpx
import pytest

from app.ai.gateway import GatewayConfig
from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.types import (
    GatewayError,
    ProviderRateLimitedError,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from tests.ai_support import make_gateway, request
from tests.gemini_support import FakeGeminiTransport, gemini_gateway

pytestmark = pytest.mark.anyio

# Text a provider might put in an error body: none of it may reach an error message or a log line.
LEAK = "SECRET-BODY-TEXT https://generativelanguage.googleapis.com/v1beta/models/x?key=AIzaFAKEKEY quota for project 12345"
LEAKS = ("SECRET-BODY-TEXT", "googleapis", "AIzaFAKEKEY", "12345", "quota")


def _no_leak(text: str) -> None:
    assert not [leak for leak in LEAKS if leak in text], text


@pytest.mark.parametrize(("status", "cause"), [(429, "provider_rate_limited"), (503, "provider_unavailable")])
async def test_repeated_gemini_errors_keep_the_final_provider_code(
    status: int, cause: str, caplog: pytest.LogCaptureFixture
) -> None:
    transport = FakeGeminiTransport(httpx.Response(status, text=LEAK, headers={"retry-after": "0"}))
    gateway, sink, _ = gemini_gateway(transport, config=GatewayConfig(max_attempts=3, backoff_base_s=0.0))
    with caplog.at_level(logging.INFO), pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    error = caught.value
    assert len(transport.requests) == 3, "retry counts are unchanged"
    assert error.code == "retries_exhausted" and error.retryable
    assert error.cause == cause and error.detail == f"retries_exhausted:{cause}"
    assert [r.outcome for r in sink.records] == ["retries_exhausted"], (
        "the ledger outcome keeps its column format"
    )
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("ai call ")]
    assert len(lines) == 1 and lines[0].startswith(f"ai call retries_exhausted:{cause} model=")
    _no_leak(str(error) + repr(error) + error.detail + "\n".join(r.getMessage() for r in caplog.records))


@pytest.mark.parametrize(
    ("error", "cause"),
    [
        (ProviderRateLimitedError(retry_after_s=None), "provider_rate_limited"),
        (ProviderUnavailableError(), "provider_unavailable"),
    ],
)
async def test_the_fake_provider_path_keeps_the_final_code_too(error: Exception, cause: str) -> None:
    gateway, provider, sink, _ = make_gateway(FakeProvider([FakeStep(error=error) for _ in range(3)]))  # type: ignore[arg-type]
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert len(provider.requests) == 3
    assert (caught.value.code, caught.value.cause) == ("retries_exhausted", cause)
    assert sink.records[0].outcome == "retries_exhausted"


async def test_the_cause_is_the_last_error_when_the_kinds_differ() -> None:
    script = [
        FakeStep(error=ProviderRateLimitedError(retry_after_s=None)),
        FakeStep(error=ProviderUnavailableError()),
        FakeStep(error=ProviderRateLimitedError(retry_after_s=None)),
    ]
    gateway, _, _, _ = make_gateway(FakeProvider(script))
    with pytest.raises(GatewayError) as caught:
        await gateway.invoke(request())
    assert caught.value.cause == "provider_rate_limited"


async def test_a_timeout_is_ambiguous_and_a_rejection_is_not_retried_so_neither_gets_a_retries_cause() -> (
    None
):
    gateway, provider, _, _ = make_gateway(
        FakeProvider([FakeStep(error=ProviderRejectedError("provider_auth_failed"))])
    )
    with pytest.raises(GatewayError) as rejected:
        await gateway.invoke(request())
    assert (rejected.value.code, rejected.value.cause, rejected.value.detail) == (
        "provider_auth_failed",
        None,
        "provider_auth_failed",
    )
    assert len(provider.requests) == 1
    gateway, _, _, _ = make_gateway(
        FakeProvider([FakeStep(error=ProviderTimeoutError())]), config=GatewayConfig(request_timeout_s=1.0)
    )
    with pytest.raises(GatewayError) as timed_out:
        await gateway.invoke(request())
    assert timed_out.value.cause is None and timed_out.value.ambiguous


@pytest.mark.parametrize(
    "unsafe", ["Quota exceeded for project 12345", "https://x.example/?key=abc", "a b", "", "A" * 70]
)
def test_only_a_code_shaped_cause_is_kept(unsafe: str) -> None:
    error = GatewayError("retries_exhausted", retryable=True, cause=unsafe)
    assert error.cause is None and error.detail == "retries_exhausted"
