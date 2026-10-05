"""Runs the REAL backend (uvicorn + app.main) for the live n8n smoke test, with exactly two test-only additions:

1. The AI provider is the offline `FakeProvider` with a scripted responder (the same one the unit tests use), so
   the whole run goes through the real AI Gateway, ledger and budget guard but no model is ever called. In
   `SMOKE_PROVIDER=wire` mode the REAL OpenAI adapter talks HTTP to a local wire-compatible server instead
   (still NOT a real provider: it is scripted, local, and holds only a canary key).
2. A fault-injection / request-log ASGI wrapper. It is controlled by a JSON file the test edits while the server
   runs: `{"faults": [{"match": "<regex on path>", "status": 503, "times": 1, "delay_s": 0}],
   "fail_medication": false}`. Every request is appended to a JSONL log (method, path, status, count).

Nothing here weakens the backend: authentication, the HMAC check, RLS and the budget guard are the production code.
Start with `python -m tests.smoke.backend_launcher` and ADVISORAI_* settings in the environment.
"""

import asyncio
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

import uvicorn

import app.ai.factory as factory
from app.agents.registry import SpecialtyRegistry
from app.ai.providers.fake import FakeProvider
from app.ai.types import ModelRequest, ProviderUnavailableError
from app.orchestration.workflows import WorkflowRegistry
from tests.orch_support import default_responder

CONTROL = Path(os.environ["SMOKE_CONTROL_FILE"])
REQUEST_LOG = Path(os.environ["SMOKE_REQUEST_LOG"])


def control() -> dict[str, Any]:
    try:
        data: dict[str, Any] = json.loads(CONTROL.read_text())
        return data
    except (OSError, ValueError):
        return {}


def responder(request: ModelRequest) -> str:
    if control().get("fail_medication") and "medicine perspective" in request.messages[0].content:
        raise ProviderUnavailableError
    text = default_responder()(request)
    # The scripted answers cite the unit-test document's fact ids (f_33333333_n). A live run has its own random
    # document id: read it from the evidence the prompt carries and cite THAT, so the answers are valid for it.
    found = re.search(r"f_([0-9a-f]{8})_\d+", "".join(m.content for m in request.messages))
    return text.replace("f_33333333_", f"f_{found.group(1)}_") if found else text


class SmokeProvider(FakeProvider):
    """FakeProvider that can be told to fail the medication specialist, to prove partial failure."""

    def __init__(self) -> None:
        super().__init__(responder=responder)


if os.environ.get("SMOKE_PROVIDER", "fake") == "wire":
    # `wire` mode: the REAL OpenAI adapter talks HTTP to a LOCAL wire-compatible server (NOT a real provider).
    # Nothing is patched in the provider path; only the registry that "verifies" the provider is the test's own
    # throw-away file, declared to be the repository registry for this process (see tests/smoke/conftest.py).
    import app.core.config as config_module

    config_module.REPOSITORY_REGISTRY = Path(os.environ["SMOKE_WIRE_REGISTRY"])
else:
    factory.build_provider = lambda settings: SmokeProvider()

# registry/agents.yaml enables all 51 specialists. The smoke test narrows that to two (SMOKE_ENABLED_AGENTS), in this
# process only, exactly as the unit-test rig does, so its fixed expectations about one case stay small.
_ENABLED = tuple(os.environ.get("SMOKE_ENABLED_AGENTS", "general_medicine,medication_safety").split(","))
_from_file = SpecialtyRegistry.from_file.__func__  # type: ignore[attr-defined]


def _enabled_registry(cls: type[SpecialtyRegistry], *args: Any, **kwargs: Any) -> SpecialtyRegistry:
    base: SpecialtyRegistry = _from_file(cls, *args, **kwargs)
    return base.with_enabled(set(_ENABLED))


SpecialtyRegistry.from_file = classmethod(_enabled_registry)  # type: ignore[method-assign,assignment]

# A per-stage override copy of registry/workflows.yaml (the timeout test needs a short stage timeout).
_workflows_file = os.environ.get("SMOKE_WORKFLOWS_FILE")
if _workflows_file:
    _wf_from_file = WorkflowRegistry.from_file.__func__  # type: ignore[attr-defined]
    _wf_path = Path(_workflows_file)

    def _wf_override(cls: type[WorkflowRegistry], *args: Any, **kwargs: Any) -> WorkflowRegistry:
        registry: WorkflowRegistry = _wf_from_file(cls, _wf_path)
        return registry

    WorkflowRegistry.from_file = classmethod(_wf_override)  # type: ignore[method-assign,assignment]

# `fail_ledger` in the control file makes the REAL usage sink fail its write, to prove the call fails closed.
from app.ai.usage import LedgerWriteError, PostgresUsageSink  # noqa: E402

_real_record = PostgresUsageSink.record


async def _record(self: PostgresUsageSink, record: Any) -> None:
    if control().get("fail_ledger"):
        raise LedgerWriteError("write_failed")
    await _real_record(self, record)


PostgresUsageSink.record = _record  # type: ignore[method-assign]

from app.main import app as fastapi_app  # noqa: E402  (import AFTER the provider is patched)

_hits: dict[str, int] = {}
_last_control = ""


def _fresh_hits() -> None:
    """Fault counters belong to ONE control file: a test that writes a new one starts from zero."""
    global _last_control
    try:
        current = CONTROL.read_text()
    except OSError:
        current = ""
    if current != _last_control:
        _last_control = current
        _hits.clear()


class FaultAndLog:
    def __init__(self, inner: Any) -> None:
        self.inner = inner

    async def _start_other_workflow(self, scope: dict[str, Any], send: Any) -> None:
        """Smoke-only door: start a run of ANOTHER workflow definition (for example `second_opinion`) through the
        production AnalysisStarter. The public API deliberately offers no such choice."""
        from urllib.parse import parse_qs

        from app.auth.dependencies import CurrentUser

        q = {k: v[0] for k, v in parse_qs(scope["query_string"].decode()).items()}
        starter = fastapi_app.state.analysis_starter
        run_id, created = await starter.start(
            CurrentUser(uuid.UUID(q["user"])),
            uuid.UUID(q["case"]),
            q["key"],
            workflow=q["workflow"],
            baseline_run_id=uuid.UUID(q["baseline"]) if "baseline" in q else None,
        )
        body = json.dumps({"run_id": str(run_id), "created": created}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.inner(scope, receive, send)
            return
        path, method = scope["path"], scope["method"]
        if path == "/__smoke__/start" and method == "POST":
            await self._start_other_workflow(scope, send)
            return
        status_box: list[int] = []

        async def capture(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                status_box.append(message["status"])
            await send(message)

        injected = None
        _fresh_hits()
        for fault in control().get("faults", []):
            key = f"{fault['match']}|{fault.get('id', '')}"
            if re.search(fault["match"], path) and _hits.get(key, 0) < int(fault.get("times", 1)):
                _hits[key] = _hits.get(key, 0) + 1
                injected = fault
                break
        started = time.time()
        if injected is not None and not injected.get("delay_after"):
            if injected.get("delay_s"):
                await asyncio.sleep(float(injected["delay_s"]))
            if injected.get("status"):
                await send({"type": "http.response.start", "status": int(injected["status"]), "headers": []})
                await send({"type": "http.response.body", "body": str(injected.get("body", "{}")).encode()})
                status_box.append(int(injected["status"]))
        if not status_box and injected is not None and injected.get("replace_body") is not None:
            # The backend does the work (so it knows n8n's execution id) but the reply is corrupted on the way
            # back: the n8n master receives something it cannot use and crashes.
            seen: list[dict[str, Any]] = []

            async def corrupt(message: dict[str, Any]) -> None:
                if message["type"] == "http.response.start":
                    status_box.append(message["status"])
                    headers = [(k, v) for k, v in message["headers"] if k != b"content-length"]
                    message = {**message, "headers": headers}
                elif message["type"] == "http.response.body":
                    message = {**message, "body": str(injected["replace_body"]).encode()}
                seen.append(message)

            await self.inner(scope, receive, corrupt)
            for message in seen:
                await send(message)
        elif not status_box and injected is not None and injected.get("delay_after"):
            # The backend DOES the work, then answers late: the caller times out although the work is done.
            held: list[dict[str, Any]] = []

            async def hold(message: dict[str, Any]) -> None:
                held.append(message)
                if message["type"] == "http.response.start":
                    status_box.append(message["status"])

            await self.inner(scope, receive, hold)
            await asyncio.sleep(float(injected["delay_after"]))
            for message in held:
                await send(message)
        elif not status_box:
            await self.inner(scope, receive, capture)
        with REQUEST_LOG.open("a") as log:
            log.write(
                json.dumps(
                    {
                        "t": round(started, 3),
                        "seconds": round(time.time() - started, 2),
                        "method": method,
                        "path": path,
                        "status": status_box[0] if status_box else None,
                        "injected": bool(injected),
                        "signed": any(k == b"x-advisorai-signature" for k, _ in scope["headers"]),
                    }
                )
                + "\n"
            )


if __name__ == "__main__":
    uvicorn.run(
        FaultAndLog(fastapi_app),
        host="127.0.0.1",
        port=int(os.environ["SMOKE_BACKEND_PORT"]),
        log_level="info",
    )
