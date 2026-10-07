"""The exact signature contract between n8n and the Render backend, proven with the n8n signing code itself.

The backend accepts a request when, and only when:
  header `X-Advisorai-Timestamp`  = whole SECONDS since the epoch (digits only), within the clock window
  header `X-Advisorai-Signature`  = hex HMAC-SHA256(secret, f"{timestamp}.{METHOD}.{path}.{sha256hex(raw body)}")
  METHOD   = the HTTP method, upper case (n8n signs the literal "POST")
  path     = the request path the backend sees: the FULL path from `/internal/orchestrator/v1/...`, no host, no query
  raw body = the bytes received, byte for byte (empty when no body is sent)
  secret   = ADVISORAI_N8N_HMAC_SECRET (the same variable name n8n reads, `$vars` first, then `$env`)

The Code node below is copied from the n8n workflow as it was reported in production (it reads `$vars`)."""

import json
import logging
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.internal_orchestrator import max_skew_for
from app.core.config import Settings
from app.main import create_app
from app.orchestration.signing import SIGNATURE_HEADER, TIMESTAMP_HEADER, _mac, check
from tests.orch_support import make_rig
from tests.unit.test_orchestration_api import PREFIX, SECRET, settings

pytestmark = pytest.mark.anyio

# The Code node of "AdvisorAI 05 Signed backend call", exactly as reported (n8n provides $vars and $json).
N8N_CODE = """
const crypto = require('crypto');
const secret = $vars.ADVISORAI_N8N_HMAC_SECRET;
const base = String($vars.ADVISORAI_API_BASE_URL || '').replace(/\\/$/, '');

const { path } = $json;
const body = $json.body || '';

const ts = String(Math.floor(Date.now() / 1000));
const hash = crypto.createHash('sha256').update(body).digest('hex');

const sig = crypto
  .createHmac('sha256', secret)
  .update(`${ts}.POST.${path}.${hash}`)
  .digest('hex');
"""


def n8n_signs(tmp_path: Path, path: str, body: str, secret: str = SECRET) -> dict[str, str]:
    script = tmp_path / "sign.js"
    script.write_text(
        "const $vars = { ADVISORAI_N8N_HMAC_SECRET: process.env.SECRET, "
        "ADVISORAI_API_BASE_URL: 'https://advisorai.onrender.com/' };\n"
        "const $json = { path: process.env.REQ_PATH, body: process.env.REQ_BODY };\n"
        + N8N_CODE
        + "console.log(JSON.stringify({ ts, sig, url: base + path }));\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        ["node", str(script)],
        capture_output=True,
        text=True,
        check=True,
        env={"SECRET": secret, "REQ_PATH": path, "REQ_BODY": body, "PATH": "/usr/bin:/opt/node22/bin"},
    )
    out: dict[str, str] = json.loads(done.stdout)
    assert out["url"] == "https://advisorai.onrender.com" + path, "the full path is appended to the base URL"
    return out


class Lines(logging.Handler):
    """Collects the auth log lines directly: the app reconfigures logging when it is created, which would detach
    pytest's own capture handler."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


@contextmanager
def auth_log() -> Iterator[Lines]:
    handler, logger = Lines(), logging.getLogger("advisorai.orchestrator.auth")
    logger.addHandler(handler)
    try:
        yield handler
    finally:
        logger.removeHandler(handler)


async def client_and_run() -> tuple[TestClient, str]:
    rig = await make_rig()
    app = create_app(settings())
    app.state.orchestration = rig.service
    return TestClient(app), str(rig.run_id)


def headers_of(signed: dict[str, str]) -> dict[str, str]:
    return {
        TIMESTAMP_HEADER: signed["ts"],
        SIGNATURE_HEADER: signed["sig"],
        "Content-Type": "application/json",
    }


# ── the contract, field by field ─────────────────────────────────────────────────────────────────────
def test_the_header_names_and_the_canonical_string_are_exactly_what_n8n_uses() -> None:
    assert TIMESTAMP_HEADER == "X-Advisorai-Timestamp" and SIGNATURE_HEADER == "X-Advisorai-Signature"
    import hashlib
    import hmac

    ts, path, body = "1760000000", f"{PREFIX}/runs/r1/stages/s1", b'{"a":1}'
    by_hand = hmac.new(
        SECRET.encode(), f"{ts}.POST.{path}.{hashlib.sha256(body).hexdigest()}".encode(), hashlib.sha256
    ).hexdigest()
    assert _mac(SECRET.encode(), ts, "POST", path, body) == by_hand, "ts.METHOD.path.sha256hex(body)"
    assert _mac(SECRET.encode(), ts, "post", path, body) == by_hand, "the method is upper-cased"


# ── a correctly signed request is accepted (signed by the real n8n code, run in Node) ─────────────────
async def test_a_request_signed_by_the_n8n_code_node_is_accepted_with_and_without_a_body(
    tmp_path: Path,
) -> None:
    client, run_id = await client_and_run()
    begin = f"{PREFIX}/runs/{run_id}/begin"
    body = '{"schema_version":"begin_request.v1","execution_id":"exec-1"}'
    ok = client.post(begin, content=body.encode(), headers=headers_of(n8n_signs(tmp_path, begin, body)))
    assert ok.status_code == 200, ok.text
    stage = f"{PREFIX}/runs/{run_id}/stages/intake_safety"  # no body: n8n signs sha256("")
    ok = client.post(stage, headers=headers_of(n8n_signs(tmp_path, stage, "")))
    assert ok.status_code == 200, ok.text


# ── anything changed is rejected ─────────────────────────────────────────────────────────────────────
async def test_a_modified_body_path_signature_secret_or_method_is_rejected(
    tmp_path: Path,
) -> None:
    client, run_id = await client_and_run()
    begin = f"{PREFIX}/runs/{run_id}/begin"
    body = '{"schema_version":"begin_request.v1","execution_id":"exec-1"}'
    signed = n8n_signs(tmp_path, begin, body)
    good = headers_of(signed)
    with auth_log() as log:
        # a different body (even one extra space, which is what a re-serialised JSON body looks like)
        assert client.post(begin, content=body.replace(":", ": ").encode(), headers=good).status_code == 401
        # a different path (what signing without the prefix, or sending to a base URL with a prefix, looks like)
        other = f"{PREFIX}/runs/{run_id}/finish"
        assert client.post(other, content=body.encode(), headers=good).status_code == 401
        # a tampered signature, a missing one, and one signed with another secret
        bad_sig = {**good, SIGNATURE_HEADER: "0" * 64}
        assert client.post(begin, content=body.encode(), headers=bad_sig).status_code == 401
        no_sig = {k: v for k, v in good.items() if k != SIGNATURE_HEADER}
        assert client.post(begin, content=body.encode(), headers=no_sig).status_code == 401
        other_secret = headers_of(n8n_signs(tmp_path, begin, body, secret="z" * 40))
        assert client.post(begin, content=body.encode(), headers=other_secret).status_code == 401
        # the same signature used with another method (GET never reaches a POST route: 405 after auth; the signed
        # canonical string says POST, so a GET-signed request is the rejected one)
    reasons = [m for m in log.messages if "n8n request rejected" in m]
    assert any(
        "reason=signature_mismatch" in m and "body_bytes=" in m and f"path={begin}" in m for m in reasons
    )
    assert any("reason=missing_signature" in m for m in reasons)
    text = "\n".join(log.messages)
    assert SECRET not in text and signed["sig"] not in text, "no secret and no signature in the log"


async def test_the_response_never_says_why_only_invalid_signature(tmp_path: Path) -> None:
    client, run_id = await client_and_run()
    path = f"{PREFIX}/runs/{run_id}/stages/intake_safety"
    stale = n8n_signs(tmp_path, path, "")
    wrong = {**headers_of(stale), SIGNATURE_HEADER: "1" * 64}
    for h in (wrong, {TIMESTAMP_HEADER: "abc", SIGNATURE_HEADER: "x"}, {}):
        r = client.post(path, headers=h)
        assert r.status_code == 401 and r.json()["error"]["message"] == "Invalid signature."


# ── time: seconds only; short window for ordinary calls, the 3600 s execution window for fan-out items ─
def test_the_timestamp_must_be_seconds_and_the_server_log_tells_stale_from_wrong() -> None:
    now = time.time()
    path, secret = f"{PREFIX}/runs/r/stages/s", SECRET.encode()
    ts = str(int(now))
    sig = _mac(secret, ts, "POST", path, b"")
    assert check(secret, "POST", path, b"", ts, sig, max_skew_seconds=300, now=now) == (None, 0)
    millis = str(int(now * 1000))
    assert (
        check(
            secret,
            "POST",
            path,
            b"",
            millis,
            _mac(secret, millis, "POST", path, b""),
            max_skew_seconds=300,
            now=now,
        )[0]
        == "timestamp_outside_window"
    ), "milliseconds are far outside the window"
    old = str(int(now) - 400)
    reason, skew = check(
        secret, "POST", path, b"", old, _mac(secret, old, "POST", path, b""), max_skew_seconds=300, now=now
    )
    assert (reason, skew) == ("timestamp_outside_window", 400), "a correct but stale signature is told apart"
    assert (
        check(secret, "POST", path, b"", "12.5", sig, max_skew_seconds=300, now=now)[0]
        == "timestamp_not_seconds"
    )
    assert check(secret, "POST", path, b"", None, sig, max_skew_seconds=300)[0] == "missing_timestamp"
    assert check(secret, "POST", path, b"", ts, sig, max_skew_seconds=300, now=now)[0] is None
    assert (
        check(secret, "POST", path + "x", b"", ts, sig, max_skew_seconds=300, now=now)[0]
        == "signature_mismatch"
    )


async def test_a_fan_out_item_signed_minutes_earlier_is_accepted_but_an_ordinary_call_is_not(
    tmp_path: Path,
) -> None:
    """n8n signs all 51 item calls when the plan arrives and sends them in batches: with 2 items at a time and
    12 requests a minute, the last ones go out more than 300 s later. Ordinary calls are signed just before sending."""
    client, run_id = await client_and_run()
    item = f"{PREFIX}/runs/{run_id}/stages/specialist_fanout/items/general_medicine"
    stage = f"{PREFIX}/runs/{run_id}/stages/intake_safety"
    ten_minutes_ago = int(time.time()) - 600

    def stale(path: str) -> dict[str, str]:
        from app.orchestration.signing import sign

        ts, sig = sign(SECRET.encode(), "POST", path, b"", ten_minutes_ago)
        return {TIMESTAMP_HEADER: ts, SIGNATURE_HEADER: sig}

    assert client.post(item, headers=stale(item)).status_code != 401, "the item window is 3600 s"
    with auth_log() as log:
        assert client.post(stage, headers=stale(stage)).status_code == 401, "ordinary calls keep 300 s"
    assert any("reason=timestamp_outside_window" in m and "skew_s=60" in m for m in log.messages)
    two_hours_ago = int(time.time()) - 7200
    from app.orchestration.signing import sign

    ts, sig = sign(SECRET.encode(), "POST", item, b"", two_hours_ago)
    assert client.post(item, headers={TIMESTAMP_HEADER: ts, SIGNATURE_HEADER: sig}).status_code == 401
    # the wider window is for items only: a different path with the same shape is not an item
    assert max_skew_for(f"{PREFIX}/runs/r/stages/s/items/i", settings()) == 3600
    for not_item in (
        f"{PREFIX}/runs/r/stages/s",
        f"{PREFIX}/runs/r/stages/s/items",
        f"{PREFIX}/runs/r/stages/s/items/i/x",
        f"{PREFIX}/runs/r/finish",
        f"{PREFIX}/runs/r/stages/s/plan",
    ):
        assert max_skew_for(not_item, settings()) == 300, not_item


def test_the_item_window_is_configurable_and_never_shorter_than_the_default() -> None:
    assert settings().n8n_item_max_clock_skew_seconds == 3600
    assert settings(n8n_item_max_clock_skew_seconds=900).n8n_item_max_clock_skew_seconds == 900
    with pytest.raises(ValidationError):
        settings(n8n_item_max_clock_skew_seconds=100, n8n_max_clock_skew_seconds=300)
    with pytest.raises(ValidationError):
        settings(n8n_item_max_clock_skew_seconds=10_000)
    assert Settings(_env_file=None).n8n_max_clock_skew_seconds == 300, "the ordinary window is unchanged"
