"""A LOCAL, WIRE-COMPATIBLE stand-in for a model provider's Responses endpoint. IT IS NOT A REAL PROVIDER.

It exists only to exercise the REAL adapter's HTTP contract (request shape, auth header, status codes, bodies,
usage, timeouts) over a real TCP connection, with no network egress and no key. Every answer is scripted.

    server = WireServer(); server.start(); ...; server.stop()
    server.behave("ok")                      # the next call
    server.behave("rate_limit", times=2)     # the next two calls
    server.calls                             # what it received (the Authorization value is NOT stored)

The default answer to the synthetic probe is the harmless JSON from the task description. Anything else is
answered by `responder(schema_name, messages) -> text`."""

import asyncio
import json
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import uvicorn
from fastapi import FastAPI, Request, Response

from app.ai.providers.fake import tokens_of

PROBE_ANSWER = {
    "status": "ok",
    "summary": "Synthetic test response",
    "facts": [{"text": "Synthetic fact", "source": "synthetic"}],
}
Responder = Callable[[str, list[dict[str, str]]], str]


def default_responder(schema_name: str, messages: list[dict[str, str]]) -> str:
    del messages
    return json.dumps(PROBE_ANSWER if schema_name == "SyntheticProbeOutput" else {})


class WireError(Exception):
    """Raised by a responder to make the server misbehave for this call (any behaviour `behave` accepts)."""

    def __init__(self, behavior: str) -> None:
        super().__init__(behavior)
        self.behavior = behavior


@dataclass
class Call:
    path: str
    body: dict[str, Any]
    had_authorization: bool
    authorization_ok: bool
    content_type: str


@dataclass
class WireServer:
    port: int = 18200
    expected_key: str = "sk-wire-test-canary"
    responder: Responder = default_responder
    calls: list[Call] = field(default_factory=list)
    _script: deque[str] = field(default_factory=deque)
    _server: uvicorn.Server | None = None
    _thread: threading.Thread | None = None

    # ── scripting ───────────────────────────────────────────────────────────────────────────────────
    def behave(self, behavior: str, *, times: int = 1) -> None:
        for _ in range(times):
            self._script.append(behavior)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"

    # ── the app ─────────────────────────────────────────────────────────────────────────────────────
    def app(self) -> FastAPI:
        app = FastAPI()

        @app.post("/v1/responses")
        async def responses(request: Request) -> Response:
            body = await request.json()
            auth = request.headers.get("authorization", "")
            call = Call(
                "/v1/responses",
                body,
                bool(auth),
                auth == f"Bearer {self.expected_key}",
                request.headers.get("content-type", ""),
            )
            self.calls.append(call)
            behavior = self._script.popleft() if self._script else "ok"
            if not call.authorization_ok and behavior == "ok":
                behavior = "unauthorized"
            return await self._answer(behavior, body)

        return app

    async def _answer(self, behavior: str, body: dict[str, Any]) -> Response:
        def js(status: int, content: Any, headers: dict[str, str] | None = None) -> Response:
            return Response(json.dumps(content), status, headers, media_type="application/json")

        if behavior == "unauthorized":
            return js(401, {"error": {"message": "invalid api key"}})
        if behavior == "forbidden":
            return js(403, {"error": {"message": "no access"}})
        if behavior == "bad_request":
            return js(400, {"error": {"message": "bad request"}})
        if behavior == "rate_limit":
            return js(429, {"error": {"message": "slow down"}}, {"retry-after": "0"})
        if behavior == "unavailable":
            return js(503, {"error": {"message": "overloaded"}})
        if behavior == "server_error":
            return js(500, {"error": {"message": "boom"}})
        if behavior == "bad_gateway":
            return js(502, {"error": {"message": "upstream"}})
        if behavior == "redirect":
            return Response(status_code=302, headers={"location": "http://127.0.0.1:1/elsewhere"})
        if behavior == "malformed":
            return Response("<html>not json at all", 200, media_type="text/html")
        if behavior == "timeout":
            await asyncio.sleep(5)
        if behavior == "hang_then_ok":
            await asyncio.sleep(0.6)
        schema_name = body.get("text", {}).get("format", {}).get("name", "")
        messages = [{"role": m["role"], "content": m["content"]} for m in body.get("input", [])]
        try:
            text = self.responder(schema_name, messages)
        except WireError as err:
            return await self._answer(err.behavior, body)
        if behavior == "bad_schema":
            text = json.dumps({"status": "nope", "summary": 5})
        if behavior == "not_json_text":
            text = "I'm sorry, here is some prose instead of JSON."
        prompt = "".join(m["content"] for m in messages)
        usage: dict[str, Any] | None = {"input_tokens": tokens_of(prompt), "output_tokens": tokens_of(text)}
        output: list[dict[str, Any]] = [
            {"type": "message", "content": [{"type": "output_text", "text": text}]}
        ]
        status, extra = "completed", {}
        if behavior == "no_usage":
            usage = None
        if behavior == "bad_usage":
            usage = {"input_tokens": "many", "output_tokens": -3}
        if behavior == "refusal":
            output = [{"type": "message", "content": [{"type": "refusal", "refusal": "I cannot help"}]}]
        if behavior == "incomplete":
            status, extra = "incomplete", {"incomplete_details": {"reason": "max_output_tokens"}}
        if behavior == "failed":
            status = "failed"
        payload = {
            "id": "resp_wire_0001",
            "object": "response",
            "status": status,
            "model": body.get("model"),
            "output": output,
            **({"usage": usage} if usage is not None else {}),
            **extra,
        }
        return js(200, payload, {"x-request-id": "req_wire_0001"})

    # ── lifecycle ───────────────────────────────────────────────────────────────────────────────────
    def start(self) -> None:
        self._server = uvicorn.Server(
            uvicorn.Config(self.app(), host="127.0.0.1", port=self.port, log_level="warning")
        )
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        deadline = time.time() + 15
        while not self._server.started:
            if time.time() > deadline:
                raise RuntimeError("wire provider did not start")
            time.sleep(0.05)

    def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=10)
