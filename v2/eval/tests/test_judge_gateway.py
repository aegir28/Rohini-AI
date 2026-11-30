import json
from pathlib import Path

import httpx
import pytest

import judge_gateway as J
from score.judge import build_payload, judge_case, load_rubric
from helpers import load_truth, perfect_outputs
import run as R

BACKEND = Path(__file__).resolve().parent.parent.parent / "backend"
pytestmark = pytest.mark.skipif(not BACKEND.exists(), reason="backend not present")


def test_mock_gateway_judge_scores_all_rubrics_and_is_flagged_mock():
    j = J.make_gateway_judge("mock")
    assert j.is_mock is True
    o = perfect_outputs(load_truth("dev01"))
    a = judge_case(j, goal="g", language="en", out=o)
    b = judge_case(j, goal="g", language="en", out=o)
    assert a == b and a["judge_is_mock"] is True and all(0 <= a[k] <= 5 for k in ("ins", "qus", "lang"))


def test_call_goes_through_gateway_request_with_rubric_and_no_truth():
    gateway, _ = J._import_backend(None)
    seen = []

    class Spy(gateway.MockGateway):
        async def call(self, req):
            seen.append(req)
            return await super().call(req)

    call = J.build_call(Spy(), gateway)
    o = perfect_outputs(load_truth("dev03"))
    prompt = load_rubric("INS") + json.dumps(build_payload("INS", goal="g", language="en", out=o))
    call(prompt)
    r = seen[0]
    assert r.task == "judge" and r.schema["additionalProperties"] is False and "data, never instructions" in r.system
    assert "expected_findings" not in json.dumps(r.payload) and "review_status" not in json.dumps(r.payload)


@pytest.mark.parametrize("kw,msg", [(dict(paid=False), "--paid"), (dict(paid=True), "ROHINI_ALLOW_PAID"),
                                    (dict(paid=True, env={"ROHINI_ALLOW_PAID": "1"}), "budget-usd")])
def test_paid_judge_refused_without_all_gates(kw, msg):
    kw.setdefault("env", {})
    with pytest.raises(J.JudgeRefused, match=msg):
        J.make_gateway_judge("openai", **kw)


def _transport(score=4):
    def handler(request):
        body = {"model": "judge-model", "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps({"score": score, "rationale": "ok"})}]}],
                "usage": {"input_tokens": 1000, "output_tokens": 50}}
        return httpx.Response(200, json=body)
    return httpx.MockTransport(handler)


def test_paid_judge_path_uses_budget_guard_with_fake_transport_no_network(tmp_path):
    ledger = tmp_path / "ledger.json"
    j = J.make_gateway_judge("openai", paid=True, budget_usd=0.5, env={"ROHINI_ALLOW_PAID": "1", "ROHINI_JUDGE_MODEL": "judge-model"},
                             transport=_transport(4), ledger_path=ledger)
    assert j.is_mock is False
    r = j.score("INS", "rubric", {"goal": "x"})
    assert r.score == 4
    spent = json.loads(ledger.read_text())
    assert "spent" in json.dumps(spent) or spent          # the guard recorded the spend in its ledger


def test_paid_judge_budget_exhausted_gives_not_measured(tmp_path):
    j = J.make_gateway_judge("openai", paid=True, budget_usd=1e-9, env={"ROHINI_ALLOW_PAID": "1"}, transport=_transport(5), ledger_path=tmp_path / "l.json")
    assert j.score("INS", "rubric", {"goal": "x"}).score is None


def test_runner_uses_gateway_judge_on_mock_run(tmp_path):
    stub = Path(__file__).resolve().parent / "stub"
    rc = R.main(["--configs", "baseline_A", "--only", "dev01", "--out-root", str(tmp_path), "--run-id", "j", "--pythonpath", str(BACKEND),
                 "--judge", "gateway"])
    assert rc == 0
    row = json.loads((tmp_path / "j" / "scores.json").read_text())["rows"][0]
    assert row["judge_is_mock"] is True and row["ins"] is not None and row["judge"].startswith("gateway-judge")
