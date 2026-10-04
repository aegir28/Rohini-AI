"""A CANARY provider key must appear nowhere it should not. The canary is a test constant (`WIRE_KEY`), not a
credential; the real key is a backend-only secret that no test, file, workflow, frontend bundle or database row may
ever contain."""

import logging
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.ai.gateway import GatewayConfig
from app.ai.probe import run_probe
from app.ai.types import GatewayError
from tests.ai_support import WIRE_KEY, wire_gateway
from tests.wire_provider import WireServer

pytestmark = pytest.mark.anyio
REPO = Path(__file__).resolve().parents[3]
KEY_SHAPES = re.compile(r"sk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{24,}")


@pytest.fixture(scope="module")
def server() -> Iterator[WireServer]:
    s = WireServer(port=18214, expected_key=WIRE_KEY)
    s.start()
    yield s
    s.stop()


BEHAVIORS = [
    "ok",
    "unauthorized",
    "forbidden",
    "rate_limit",
    "unavailable",
    "server_error",
    "malformed",
    "no_usage",
    "bad_schema",
    "refusal",
    "failed",
    "timeout",
    "redirect",
]


async def test_the_key_never_appears_in_logs_errors_records_or_metrics_on_any_path(
    server: WireServer, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)  # everything, including httpx / httpcore / asyncio
    seen: list[str] = []
    for behavior in BEHAVIORS:
        server.calls.clear()
        server._script.clear()
        server.behave(behavior, times=5)
        gateway, sink = wire_gateway(server, config=GatewayConfig(backoff_base_s=0.0, request_timeout_s=0.4))
        try:
            result = await run_probe(gateway)
            seen.append(repr(result))
        except GatewayError as exc:
            seen += [str(exc), repr(exc), exc.code, repr(exc.args)]
        seen += [repr(r) for r in sink.records] + [repr(gateway.metrics.snapshot()), repr(gateway)]
        # the server saw the key only in the Authorization header, which it records as a boolean
        assert all(c.had_authorization for c in server.calls)
    assert WIRE_KEY not in " | ".join(seen)
    assert WIRE_KEY not in caplog.text, "no log record, at any level, carries the key"
    assert "Authorization" not in caplog.text and "Bearer" not in caplog.text


async def test_a_key_echoed_by_the_provider_in_an_error_body_is_never_surfaced(server: WireServer) -> None:
    """Some providers echo the offending key in a 401 body. The adapter never reads error bodies into anything."""
    original = server._answer

    async def echo(behavior: str, body: dict[str, object]):  # type: ignore[no-untyped-def]
        from fastapi import Response

        return Response(f'{{"error": "bad key {WIRE_KEY}"}}', 401, media_type="application/json")

    server._answer = echo  # type: ignore[method-assign]
    try:
        gateway, sink = wire_gateway(server)
        with pytest.raises(GatewayError) as failed:
            await run_probe(gateway)
    finally:
        server._answer = original  # type: ignore[method-assign]
    assert failed.value.code == "provider_auth_failed"
    assert WIRE_KEY not in str(failed.value) + repr(failed.value) + repr(sink.records)


def test_the_key_is_not_in_the_adapters_repr_or_dict() -> None:
    from pydantic import SecretStr

    from app.ai.providers.openai import OpenAIProvider

    p = OpenAIProvider(SecretStr(WIRE_KEY), base_url="http://127.0.0.1:1/v1")
    assert WIRE_KEY not in repr(p) and WIRE_KEY not in str(p)
    with pytest.raises(ValueError):  # and it will not be sent in clear text to a non-loopback host
        OpenAIProvider(SecretStr(WIRE_KEY), base_url="http://api.example.test/v1")


# ── the repository ──────────────────────────────────────────────────────────────────────────────────
def tracked_files() -> list[Path]:
    import subprocess

    out = subprocess.run(
        ["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    return [REPO / p for p in out if (REPO / p).is_file()]


def test_no_tracked_file_contains_a_provider_key_shape() -> None:
    offenders = []
    for path in tracked_files():
        if path.suffix in {".png", ".jpg", ".ico", ".woff2", ".pdf", ".lock", ".svg"}:
            continue
        text = path.read_text(errors="ignore")
        for match in KEY_SHAPES.findall(text):
            if "canary" in match or "wire-test" in match or "test-" in match or "not-the-right" in match:
                continue  # test canaries (named as such) are not credentials
            offenders.append(f"{path.relative_to(REPO)}: {match[:12]}...")
    assert offenders == []


def test_the_environment_example_holds_placeholders_only() -> None:
    lines = (REPO / "backend" / ".env.example").read_text().splitlines()
    for line in lines:
        if line.startswith(
            ("ADVISORAI_OPENAI_API_KEY", "ADVISORAI_N8N_HMAC_SECRET", "ADVISORAI_SUPABASE_SERVICE_ROLE_KEY")
        ):
            assert line.split("=", 1)[1].strip() == "", line
    assert not KEY_SHAPES.search("\n".join(lines))


def test_the_n8n_exports_hold_no_key_no_provider_and_no_authorization_value() -> None:
    for path in (REPO / "n8n" / "workflows").glob("*.json"):
        text = path.read_text()
        assert not KEY_SHAPES.search(text) and WIRE_KEY not in text, path.name
        assert ("api." + "openai.com") not in text and "OPENAI" not in text.upper().replace(
            "ADVISORAI", ""
        ), path.name
        assert "Bearer" not in text, path.name


def test_the_frontend_source_and_any_built_bundle_hold_no_provider_key_or_variable() -> None:
    roots = [REPO / "frontend" / "src"]
    built = REPO / "frontend" / ".next"
    if built.exists():
        roots.append(built)
    for root in roots:
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix in {".png", ".ico", ".woff", ".woff2", ".map"}:
                continue
            text = path.read_text(errors="ignore")
            assert not KEY_SHAPES.search(text), f"{path.relative_to(REPO)} holds a key-shaped string"
            assert ("OPENAI" + "_API_KEY") not in text and "ADVISORAI_OPENAI" not in text, path.relative_to(
                REPO
            )
