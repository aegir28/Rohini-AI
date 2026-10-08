"""Master -> Run stage -> Signed call -> backend, end to end and deterministic.

`tests/n8n_harness/chain.js` runs the COMMITTED workflow JSON (the real Code nodes of 00, 10 and 05, wired through
their Execute Workflow nodes) with a recording stand-in for n8n's HTTP helper. Every request it captures is then
replayed, byte for byte, against the real backend signature check. This is the path that fails in production
(401 `Invalid signature`), so each way that path can break is pinned here: the empty-body stage call, begin, skip,
finish, a retry, a direct invocation of 05, and a body or path or secret that changes between signing and sending."""

import json
import logging
import os
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.orchestration.signing import key_id
from tests.orch_support import make_rig
from tests.unit.test_orchestration_api import PREFIX, SECRET, settings

pytestmark = pytest.mark.anyio

NODE = shutil.which("node") or "node"
HARNESS = Path(__file__).resolve().parents[1] / "n8n_harness" / "chain.js"
WORKFLOWS = Path(__file__).resolve().parents[3] / "n8n" / "workflows"
BASE = "https://advisorai.example.invalid"
Captured = dict[str, Any]


def run_chain(start: str, run_id: str, **extra: Any) -> dict[str, Any]:
    scenario = {
        "start": start,
        "workflows": str(WORKFLOWS),
        "secret": SECRET,
        "base": BASE + "/",
        "run_id": run_id,
        "stage_id": "intake_safety",
        **extra,
    }
    done = subprocess.run(
        [NODE, str(HARNESS), json.dumps(scenario)],
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": os.environ["PATH"]},
    )
    out: dict[str, Any] = json.loads(done.stdout)
    assert "error" not in out, out.get("error")
    return out


class Lines(logging.Handler):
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


def replay(client: TestClient, req: Captured, **override: Any):  # type: ignore[no-untyped-def]
    """Send a captured request exactly as n8n would put it on the wire."""
    assert req["method"] == "POST" and req["url"].startswith(BASE)
    body = override.get("body", req["body"])
    path = override.get("path", req["url"][len(BASE) :])
    kwargs: dict[str, Any] = {"headers": req["headers"]}
    if body is not None:
        kwargs["content"] = body.encode() if isinstance(body, str) else body
    return client.post(path, **kwargs)


# ── the production path ──────────────────────────────────────────────────────────────────────────────
async def test_master_run_stage_signed_call_produces_a_request_the_backend_accepts() -> None:
    client, run_id = await client_and_run()
    out = run_chain("stage", run_id)
    assert out["executed"] == ["advisorai-master", "advisorai-run-stage", "advisorai-signed-call"]
    (req,) = out["captured"]
    assert req["url"] == f"{BASE}{PREFIX}/runs/{run_id}/stages/intake_safety"
    assert req["body_type"] == "none", "an empty body is sent as no body at all, never as '' or {}"
    assert req["headers"]["Content-Type"] == "application/json"
    resp = replay(client, req)
    assert resp.status_code == 200, resp.text


async def test_begin_is_accepted_with_its_json_body_byte_for_byte() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("begin", run_id)["captured"]
    assert req["url"].endswith(f"/runs/{run_id}/begin") and req["body_type"] == "string"
    assert json.loads(req["body"])["schema_version"] == "begin_request.v1"
    assert replay(client, req).status_code == 200


async def test_skip_and_finish_calls_pass_the_signature_check() -> None:
    client, run_id = await client_and_run()
    for start, tail in (("skip", "/stages/intake_safety/skip"), ("finish", "/finish")):
        extra = {"descriptor": {"when": "needs_x", "flags": {}}} if start == "skip" else {}
        out = run_chain(start, run_id, **extra)
        (req,) = out["captured"]
        assert req["url"].endswith(tail)
        assert replay(client, req).status_code != 401, start


async def test_a_direct_invocation_of_05_is_signed_the_same_way_as_through_the_master() -> None:
    client, run_id = await client_and_run()
    path = f"{PREFIX}/runs/{run_id}/stages/intake_safety"
    direct = run_chain("direct05", run_id, input={"path": path, "body": "", "max_tries": 1})
    via_master = run_chain("stage", run_id)
    assert direct["executed"] == ["advisorai-signed-call"]
    (a,), (b,) = direct["captured"], via_master["captured"]
    assert {k: a[k] for k in ("method", "url", "body", "body_type")} == {
        k: b[k] for k in ("method", "url", "body", "body_type")
    }
    assert set(a["headers"]) == set(b["headers"])
    assert replay(client, a).status_code == 200


async def test_every_retry_attempt_is_a_fresh_valid_signature() -> None:
    client, run_id = await client_and_run()
    out = run_chain("stage", run_id, http_status=503, descriptor={"retries": 2, "backoff_seconds": 0})
    assert len(out["captured"]) == 3, "max_tries = retries + 1"
    assert all(replay(client, r).status_code == 200 for r in out["captured"])


async def test_a_4xx_from_the_backend_is_final_and_never_retried() -> None:
    _, run_id = await client_and_run()
    out = run_chain("stage", run_id, http_status=401, descriptor={"retries": 2, "backoff_seconds": 0})
    assert len(out["captured"]) == 1
    assert out["output"][0]["json"]["code"] == "orchestrator_http_401"
    assert out["output"][0]["json"]["retryable"] is False


async def test_a_5xx_is_retried_up_to_max_tries_then_reported_retryable() -> None:
    _, run_id = await client_and_run()
    out = run_chain("stage", run_id, http_status=503, descriptor={"retries": 2, "backoff_seconds": 0})
    assert len(out["captured"]) == 3, "max_tries = retries + 1"
    assert out["output"][0]["json"]["code"] == "orchestrator_http_error"
    assert out["output"][0]["json"]["retryable"] is True


async def test_a_network_failure_is_retried_and_a_later_success_is_returned() -> None:
    client, run_id = await client_and_run()
    out = run_chain(
        "stage", run_id, http_status_seq=[0, 503, 200], descriptor={"retries": 2, "backoff_seconds": 0}
    )
    assert len(out["captured"]) == 3
    assert out["output"][0]["json"]["status"] == "ok"
    assert all(replay(client, r).status_code == 200 for r in out["captured"]), "each attempt is signed afresh"


# ── what breaks it, and what the server log then says ───────────────────────────────────────────────
async def test_a_body_replaced_between_signing_and_sending_is_rejected_and_named() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("stage", run_id)["captured"]
    for replaced in ("{}", '""', "null", " "):
        with auth_log() as log:
            assert replay(client, req, body=replaced).status_code == 401
        line = log.messages[-1]
        assert "reason=signature_mismatch" in line and "cause=body_changed" in line, line
        assert f"body_bytes={len(replaced)}" in line


async def test_a_json_body_re_serialised_by_the_http_node_is_rejected_and_named() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("begin", run_id)["captured"]
    pretty = json.dumps(json.loads(req["body"]), indent=2)
    with auth_log() as log:
        assert replay(client, req, body=pretty).status_code == 401
    assert "cause=body_changed" in log.messages[-1]


async def test_a_path_changed_after_signing_is_rejected_and_named() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("stage", run_id)["captured"]
    with auth_log() as log:
        assert (
            replay(
                client, req, path=req["url"][len(BASE) :].replace("intake_safety", "other_stage")
            ).status_code
            == 401
        )
    assert "cause=path_changed" in log.messages[-1]


async def test_a_workflow_holding_another_secret_is_rejected_and_named_without_revealing_either() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("stage", run_id, secret="x" * 40)["captured"]
    with auth_log() as log:
        assert replay(client, req).status_code == 401
    line = log.messages[-1]
    assert "cause=secret_differs" in line
    assert f"expected_key_id={key_id(SECRET.encode())}" in line
    assert key_id(("x" * 40).encode()) in line and key_id(("x" * 40).encode()) != key_id(SECRET.encode())
    assert SECRET not in line and req["headers"]["X-Advisorai-Signature"] not in line


async def test_a_workflow_without_claims_is_rejected_as_no_signer_claims() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("stage", run_id)["captured"]
    req["headers"] = {
        k: v
        for k, v in req["headers"].items()
        if not k.startswith("X-Advisorai-S") and k != "X-Advisorai-Key-Id"
    } | {"X-Advisorai-Signature": "0" * 64}
    with auth_log() as log:
        assert replay(client, req).status_code == 401
    assert "cause=no_signer_claims" in log.messages[-1]


async def test_a_stale_timestamp_is_reported_as_the_window_not_as_a_mismatch() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("stage", run_id)["captured"]
    req["headers"]["X-Advisorai-Timestamp"] = str(int(req["headers"]["X-Advisorai-Timestamp"]) - 4000)
    with auth_log() as log:
        assert replay(client, req).status_code == 401
    assert "reason=timestamp_outside_window" in log.messages[-1]


async def test_the_log_names_the_signer_version_and_never_the_signature() -> None:
    client, run_id = await client_and_run()
    (req,) = run_chain("stage", run_id)["captured"]
    with auth_log() as log:
        replay(client, req, body="{}")
    line = log.messages[-1]
    assert f"signer={req['headers']['X-Advisorai-Signer']}" in line and line.count("signer=signed-call/") == 1
    assert req["headers"]["X-Advisorai-Signature"] not in line


def test_05_never_waits_on_the_network_inside_a_code_node() -> None:
    """n8n Cloud aborts a Code node after 60 s ("Task execution timed out after 60 seconds"); a stage call can take
    minutes. So no Code node may call the network or sleep; HTTP Request nodes send, a Wait node backs off."""
    wf = json.loads((WORKFLOWS / "advisorai-05-signed-call.json").read_text())
    by_name = {n["name"]: n for n in wf["nodes"]}
    for n in wf["nodes"]:
        if n["type"].endswith(".code"):
            js = n["parameters"]["jsCode"]
            for forbidden in ("httpRequest", "fetch(", "setTimeout", "await "):
                assert forbidden not in js, f"{n['name']} must not use {forbidden}"
    with_body, without = by_name["Send with body"], by_name["Send without body"]
    assert with_body["parameters"]["sendBody"] is True and with_body["parameters"]["contentType"] == "raw"
    assert with_body["parameters"]["body"] == "={{ $json.request_body }}"
    assert without["parameters"]["sendBody"] is False, "an empty body is sent as NO body"
    for n in (with_body, without):
        assert n.get("onError") == "continueRegularOutput", "a network failure must reach Classify"
        assert n["parameters"]["options"]["response"]["response"] == {
            "fullResponse": True,
            "neverError": True,
        }
    assert by_name["Backoff"]["type"].endswith(".wait")
    sign = by_name["Sign"]["parameters"]["jsCode"]
    assert "update(body)" in sign and "request_body: body" in sign and "has_body: body !== ''" in sign
