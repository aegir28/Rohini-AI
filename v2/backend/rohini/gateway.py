"""Model gateway. One protocol, two implementations.

MockGateway   : deterministic, rule-based stub. Proves plumbing only, never quality. Free.
OpenAIGateway : Responses API over httpx. Paid. Needs env ROHINI_ALLOW_PAID=1, goes through the budget guard.
Never makes a network call unless an OpenAIGateway is explicitly built and paid calls are allowed.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Protocol

import httpx

from .budget import (BudgetExhausted, BudgetGuard, PaidCallsNotAllowed, actual_nano, estimate_input_tokens,
                     nano_to_usd, paid_allowed, worst_case_nano)


class GatewayError(Exception):
    code = "gateway_error"


@dataclass
class GatewayRequest:
    task: str                      # e.g. "read_page", "interim_doctor"
    step: str                      # controller step name (for traces)
    system: str
    payload: dict[str, Any]        # structured input; document text inside it is already delimited as data
    prompt_version: str = "v0"
    images: list[bytes] = field(default_factory=list)   # PNG bytes
    schema: dict[str, Any] | None = None
    schema_name: str = "out"
    effort: str = "medium"
    max_output_tokens: int = 2000


@dataclass
class GatewayResponse:
    data: dict[str, Any] | None
    text: str = ""
    model: str = ""
    effort: str = ""
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    mock: bool = False


class ModelGateway(Protocol):
    name: str
    is_mock: bool

    async def call(self, req: GatewayRequest) -> GatewayResponse: ...


# ------------------------------------------------------------------ mock
class MockGateway:
    """Rule-based stub. Honest: results carry mock=True and the logic in mockmodel.py is trivial on purpose."""
    name = "mock"
    is_mock = True

    def __init__(self) -> None:
        self.calls: list[str] = []

    async def call(self, req: GatewayRequest) -> GatewayResponse:
        from . import mockmodel
        self.calls.append(req.task)
        data = mockmodel.respond(req)
        n_in = len(json.dumps(req.payload, default=str)) // 4
        n_out = len(json.dumps(data, default=str)) // 4
        return GatewayResponse(data=data, text="", model="mock", effort=req.effort, input_tokens=n_in,
                               output_tokens=n_out, cost_usd=0.0, mock=True)


# ------------------------------------------------------------------ OpenAI Responses API
def strictify(schema: Any) -> Any:
    """Make a pydantic JSON schema acceptable for strict structured outputs: all props required, no extras."""
    if isinstance(schema, dict):
        out = {k: strictify(v) for k, v in schema.items() if k not in ("default", "title")}
        if out.get("type") == "object" or "properties" in out:
            props = out.get("properties", {})
            out["properties"] = props
            out["required"] = list(props.keys())
            out["additionalProperties"] = False
        return out
    if isinstance(schema, list):
        return [strictify(v) for v in schema]
    return schema


class OpenAIGateway:
    name = "openai"
    is_mock = False

    def __init__(self, budget: BudgetGuard, *, model: str | None = None, base_url: str | None = None,
                 api_key: str | None = None, transport: httpx.AsyncBaseTransport | None = None,
                 timeout_s: float = 90.0, max_retries: int = 2,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                 env: dict[str, str] | None = None) -> None:
        self.env = env if env is not None else dict(os.environ)
        self.budget = budget
        self.model = model or self.env.get("ROHINI_MODEL", "gpt-6-luna")  # model id per OpenAI model page (read 2026-11-29)
        self.base_url = (base_url or self.env.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        # Key only from env or injected by the proxy (then no header is sent). Never stored, never logged.
        self._api_key = api_key if api_key is not None else self.env.get("OPENAI_API_KEY")
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self._sleep = sleep
        self._transport = transport

    # -- request building
    def build_body(self, req: GatewayRequest) -> dict[str, Any]:
        user_content: list[dict[str, Any]] = [
            {"type": "input_text", "text": json.dumps(req.payload, ensure_ascii=False, default=str)}]
        for img in req.images:
            b64 = base64.b64encode(img).decode("ascii")
            user_content.append({"type": "input_image", "image_url": f"data:image/png;base64,{b64}"})
        body: dict[str, Any] = {
            "model": self.model,
            "input": [{"role": "system", "content": req.system}, {"role": "user", "content": user_content}],
            "reasoning": {"effort": req.effort},
            "max_output_tokens": req.max_output_tokens,
            "store": False,
        }
        if req.schema is not None:
            body["text"] = {"format": {"type": "json_schema", "name": req.schema_name, "schema": req.schema,
                                       "strict": True}}
        return body

    def estimate_worst_case(self, req: GatewayRequest) -> int:
        n_bytes = len(req.system.encode("utf-8")) + len(json.dumps(req.payload, ensure_ascii=False,
                                                                    default=str).encode("utf-8"))
        return worst_case_nano(estimate_input_tokens(n_bytes, len(req.images)), req.max_output_tokens)

    async def call(self, req: GatewayRequest) -> GatewayResponse:
        if not paid_allowed(self.env):
            raise PaidCallsNotAllowed("ROHINI_ALLOW_PAID=1 is required for paid calls")
        body = self.build_body(req)
        worst = self.estimate_worst_case(req)
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        last_err: Exception | None = None
        async with httpx.AsyncClient(transport=self._transport, timeout=self.timeout_s) as client:
            for attempt in range(self.max_retries + 1):
                rid = self.budget.reserve(worst)  # BEFORE the call; raises BudgetExhausted
                try:
                    resp = await client.post(f"{self.base_url}/responses", json=body, headers=headers)
                except asyncio.CancelledError:
                    self.budget.commit_worst_case(rid)      # may have been billed: never leak the reservation
                    raise
                except (httpx.TimeoutException, httpx.ReadError, httpx.RemoteProtocolError) as e:
                    self.budget.commit_worst_case(rid)  # may have been billed: assume the worst
                    last_err = e
                except httpx.ConnectError as e:
                    self.budget.release(rid)  # never reached the server
                    last_err = e
                else:
                    if resp.status_code in (429, 500, 502, 503, 504):
                        self.budget.release(rid)
                        last_err = GatewayError(f"http {resp.status_code}")
                    elif resp.status_code != 200:
                        self.budget.release(rid)
                        raise GatewayError(f"http {resp.status_code}")
                    else:
                        return self._finish(rid, resp, req)
                if attempt < self.max_retries:
                    await self._sleep(min(8.0, 0.5 * 2 ** attempt))
        raise GatewayError(f"gave up after retries: {type(last_err).__name__}")

    def _finish(self, rid: str, resp: httpx.Response, req: GatewayRequest) -> GatewayResponse:
        try:
            j = resp.json()
            usage = j["usage"]
            n_in = int(usage["input_tokens"])
            n_out = int(usage["output_tokens"])
            cached = int((usage.get("input_tokens_details") or {}).get("cached_tokens", 0))
        except Exception:
            self.budget.commit_worst_case(rid)
            raise GatewayError("unreadable response")
        cost = actual_nano(n_in, cached, n_out)
        self.budget.commit(rid, cost)
        text = ""
        for item in j.get("output", []):
            if item.get("type") == "message":
                for c in item.get("content", []):
                    if c.get("type") == "output_text":
                        text += c.get("text", "")
        data = None
        if req.schema is not None:
            try:
                data = json.loads(text)
            except Exception:
                raise GatewayError("model output was not valid JSON")
        return GatewayResponse(data=data, text=text, model=j.get("model", self.model), effort=req.effort,
                               input_tokens=n_in, cached_tokens=cached, output_tokens=n_out,
                               cost_usd=nano_to_usd(cost), mock=False)


def make_gateway(kind: str, budget: BudgetGuard | None = None) -> ModelGateway:
    if kind == "mock":
        return MockGateway()
    if kind == "openai":
        if not paid_allowed():
            raise PaidCallsNotAllowed("ROHINI_ALLOW_PAID=1 is required with --gateway openai")
        return OpenAIGateway(budget or BudgetGuard())
    raise ValueError(f"unknown gateway: {kind}")


__all__ = ["GatewayRequest", "GatewayResponse", "ModelGateway", "MockGateway", "OpenAIGateway", "GatewayError",
           "BudgetExhausted", "PaidCallsNotAllowed", "make_gateway", "strictify"]
