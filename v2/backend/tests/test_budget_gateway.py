import asyncio
import json

import httpx
import pytest

from rohini.budget import (BudgetExhausted, BudgetGuard, HARD_CAP_USD, PaidCallsNotAllowed, actual_nano,
                           nano_to_usd, worst_case_nano)
from rohini.gateway import GatewayError, GatewayRequest, MockGateway, OpenAIGateway, make_gateway, strictify


def _req(max_out=1000, text="hello"):
    return GatewayRequest(task="t", step="s", system="sys", payload={"x": text}, max_output_tokens=max_out,
                          schema={"type": "object", "properties": {"a": {"type": "string"}}})


def _ok_transport(n_in=100, n_out=50, cached=0, calls=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        body = {"model": "luna", "usage": {"input_tokens": n_in, "output_tokens": n_out,
                                           "input_tokens_details": {"cached_tokens": cached}},
                "output": [{"type": "message", "content": [{"type": "output_text", "text": '{"a":"b"}'}]}]}
        return httpx.Response(200, json=body)
    return httpx.MockTransport(handler)


def _gw(tmp_path, transport, cap=15.0, run=None, env=None, **kw):
    g = BudgetGuard(tmp_path / "l.json", cap_usd=cap, run_budget_usd=run)
    env = {"ROHINI_ALLOW_PAID": "1"} if env is None else env
    return OpenAIGateway(g, transport=transport, env=env, sleep=lambda s: asyncio.sleep(0), **kw), g


def test_prices_exact():
    # 1M in = $0.10, 1M cached = $0.01, 1M out = $0.50
    assert nano_to_usd(actual_nano(1_000_000, 0, 0)) == pytest.approx(0.10)
    assert nano_to_usd(actual_nano(1_000_000, 1_000_000, 0)) == pytest.approx(0.01)
    assert nano_to_usd(actual_nano(0, 0, 1_000_000)) == pytest.approx(0.50)
    assert HARD_CAP_USD == 15.0


def test_mock_is_free_and_labelled():
    r = asyncio.run(MockGateway().call(_req()))
    assert r.mock and r.cost_usd == 0.0


def test_paid_requires_env(tmp_path):
    gw, g = _gw(tmp_path, _ok_transport(), env={})
    with pytest.raises(PaidCallsNotAllowed):
        asyncio.run(gw.call(_req()))
    assert g.status()["calls"] == 0
    with pytest.raises(PaidCallsNotAllowed):
        make_gateway("openai")


def test_successful_call_records_actual_cost(tmp_path):
    gw, g = _gw(tmp_path, _ok_transport(n_in=2000, n_out=500, cached=1000))
    r = asyncio.run(gw.call(_req()))
    assert r.data == {"a": "b"}
    expected = nano_to_usd(actual_nano(2000, 1000, 500))
    assert r.cost_usd == pytest.approx(expected)
    st = g.status()
    assert st["spent_usd"] == pytest.approx(expected) and st["reserved_usd"] == 0 and st["calls"] == 1


def test_cap_cannot_be_exceeded_and_no_request_sent(tmp_path):
    calls = []
    # one call reserves ~ (200+..)*100 + 1000*500 nano = ~$0.0005; cap $0.001 allows exactly one reservation round
    gw, g = _gw(tmp_path, _ok_transport(n_in=100, n_out=1000, calls=calls), cap=0.001)
    # Max-out 1000 tokens => worst case about 0.00052; actual 0.00051 -> second call must be refused
    asyncio.run(gw.call(_req(max_out=1000)))
    with pytest.raises(BudgetExhausted):
        asyncio.run(gw.call(_req(max_out=1000)))
    assert len(calls) == 1  # refused BEFORE sending
    assert g.status()["spent_usd"] <= 0.001


def test_many_simulated_calls_never_exceed_cap(tmp_path):
    cap = 0.01
    gw, g = _gw(tmp_path, _ok_transport(n_in=300, n_out=400), cap=cap)
    done = refused = 0
    for _ in range(200):
        try:
            asyncio.run(gw.call(_req(max_out=500)))
            done += 1
        except BudgetExhausted:
            refused += 1
    assert done > 0 and refused > 0
    assert g.status()["spent_usd"] <= cap + 1e-12


def test_concurrent_reservations_are_counted(tmp_path):
    # worst case of one call ~ $0.00055; cap allows exactly one concurrently in flight
    started = []

    async def run():
        async def handler_slow(request):
            started.append(1)
            await asyncio.sleep(0.05)
            return httpx.Response(200, json={"usage": {"input_tokens": 10, "output_tokens": 10},
                                             "output": [{"type": "message", "content": [
                                                 {"type": "output_text", "text": "{}"}]}]})
        gw, g = _gw(tmp_path, httpx.MockTransport(handler_slow), cap=0.0008)
        res = await asyncio.gather(*[gw.call(_req(max_out=1000)) for _ in range(5)], return_exceptions=True)
        return res, g
    res, g = asyncio.run(run())
    ok = [r for r in res if not isinstance(r, Exception)]
    bad = [r for r in res if isinstance(r, BudgetExhausted)]
    assert len(ok) == 1 and len(bad) == 4
    assert len(started) == 1


def test_cap_cannot_be_raised_above_hard_cap(tmp_path):
    g = BudgetGuard(tmp_path / "l.json", cap_usd=999)
    assert g.cap_nano == int(15 * 1e9)


def test_per_run_budget(tmp_path):
    gw, g = _gw(tmp_path, _ok_transport(n_in=100, n_out=1000), run=0.0006)
    asyncio.run(gw.call(_req(max_out=1000)))
    with pytest.raises(BudgetExhausted):
        asyncio.run(gw.call(_req(max_out=1000)))


def test_ledger_persists_across_guards(tmp_path):
    gw, g = _gw(tmp_path, _ok_transport(n_in=100, n_out=1000), cap=0.001)
    asyncio.run(gw.call(_req(max_out=1000)))
    g2 = BudgetGuard(tmp_path / "l.json", cap_usd=0.001)
    assert g2.status()["spent_usd"] > 0.0004
    with pytest.raises(BudgetExhausted):
        g2.reserve(worst_case_nano(100, 1000))


def test_retry_on_503_then_ok_and_no_double_charge(tmp_path):
    n = {"i": 0}

    def handler(request):
        n["i"] += 1
        if n["i"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"usage": {"input_tokens": 10, "output_tokens": 10},
                                         "output": [{"type": "message", "content": [
                                             {"type": "output_text", "text": "{}"}]}]})
    gw, g = _gw(tmp_path, httpx.MockTransport(handler))
    r = asyncio.run(gw.call(_req()))
    assert r.data == {} and n["i"] == 2
    assert g.status()["calls"] == 1 and g.status()["reserved_usd"] == 0


def test_timeout_charges_worst_case(tmp_path):
    def handler(request):
        raise httpx.ReadTimeout("slow")
    gw, g = _gw(tmp_path, httpx.MockTransport(handler), max_retries=0)
    with pytest.raises(GatewayError):
        asyncio.run(gw.call(_req(max_out=100)))
    assert g.status()["spent_usd"] > 0  # ambiguous outcome assumed billed
    assert g.status()["reserved_usd"] == 0


def test_4xx_is_not_retried_and_not_charged(tmp_path):
    n = {"i": 0}

    def handler(request):
        n["i"] += 1
        return httpx.Response(400, json={"error": "bad"})
    gw, g = _gw(tmp_path, httpx.MockTransport(handler))
    with pytest.raises(GatewayError):
        asyncio.run(gw.call(_req()))
    assert n["i"] == 1 and g.status()["spent_usd"] == 0


def test_request_shape_and_key_handling(tmp_path):
    seen = []
    gw, g = _gw(tmp_path, _ok_transport(calls=seen), env={"ROHINI_ALLOW_PAID": "1", "OPENAI_API_KEY": "k-test",
                                                           "OPENAI_BASE_URL": "https://example.invalid/v1"})
    req = _req()
    req.images = [b"\x89PNGfake"]
    req.effort = "high"
    asyncio.run(gw.call(req))
    r = seen[0]
    assert str(r.url) == "https://example.invalid/v1/responses"
    assert r.headers["authorization"] == "Bearer k-test"
    body = json.loads(r.content)
    assert body["reasoning"] == {"effort": "high"} and body["max_output_tokens"] == 1000
    assert body["text"]["format"]["type"] == "json_schema" and body["store"] is False
    parts = body["input"][1]["content"]
    assert parts[1]["type"] == "input_image" and parts[1]["image_url"].startswith("data:image/png;base64,")


def test_no_key_means_no_auth_header(tmp_path):
    seen = []
    gw, g = _gw(tmp_path, _ok_transport(calls=seen))
    asyncio.run(gw.call(_req()))
    assert "authorization" not in seen[0].headers


def test_strictify_makes_all_required():
    s = strictify({"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": "integer"}}})
    assert s["required"] == ["a", "b"] and s["additionalProperties"] is False
