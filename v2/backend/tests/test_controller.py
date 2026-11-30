import asyncio
import json

import pytest

from rohini.budget import BudgetExhausted
from rohini.cli import load_case_dir
from rohini.controller import Controller
from rohini.gateway import GatewayResponse, MockGateway
from rohini.schemas import CaseRecord
from rohini.settings import RunConfig, named_config
from rohini.store import SQLiteStore
from rohini.texts import fixed
from tests.helpers import FIX, PACKS_DIR, Recorder, Scripted, make_case_dir


def run(gw, cfg, store=None, case=None, **kw):
    ctl = Controller(gw, cfg, store or SQLiteStore(":memory:"), packs_dir=str(PACKS_DIR), **kw)
    out = asyncio.run(ctl.run(load_case_dir(case or FIX / "case_tiny")))
    return ctl, out


def steps(out):
    return {s["name"]: s["status"] for s in out.status["steps"]}


def test_complete_run_checkpoints_every_step():
    store = SQLiteStore(":memory:")
    ctl, out = run(MockGateway(), named_config("B_full"), store)
    assert out.state == "complete"
    n = store._db.execute("SELECT COUNT(*) FROM checkpoints").fetchone()[0]
    assert n >= 12
    assert store.get_run(ctl.run_id)["state"] == "complete"


def test_idempotent_second_run_uses_checkpoints_and_no_model_calls():
    store = SQLiteStore(":memory:")
    run(MockGateway(), named_config("B_full"), store)
    gw2 = MockGateway()
    ctl2, out2 = run(gw2, named_config("B_full"), store)
    assert gw2.calls == []                                   # same step + same input hash = stored output
    assert all(t["cached"] for t in out2.traces if t["status"] == "done")
    assert out2.state == "complete" and out2.result["completeness"] == "complete"


def test_changed_input_is_not_served_from_cache():
    store = SQLiteStore(":memory:")
    run(MockGateway(), named_config("baseline_A"), store)
    gw2 = MockGateway()
    run(gw2, named_config("B_full"), store)                  # different config => different hash
    assert gw2.calls


def test_retry_once_then_success():
    class Flaky(MockGateway):
        n = 0
        async def call(self, req):
            if req.task == "composer":
                Flaky.n += 1
                if Flaky.n == 1:
                    raise RuntimeError("transient")
            return await super().call(req)
    ctl, out = run(Flaky(), named_config("baseline_A"))
    assert out.state == "complete" and Flaky.n == 2          # exactly one retry


def test_failure_after_retry_is_incomplete_never_complete():
    gw = Scripted(composer=RuntimeError)
    ctl, out = run(gw, named_config("baseline_A"))
    assert gw.count["composer"] == 2                         # one try + max one retry
    assert out.state == "incomplete" and out.result["completeness"] == "incomplete"
    st = steps(out)
    assert st["compose"] == "failed" and st["final_checks"] == "skipped"
    assert out.status["failed_steps"] == ["compose"] and out.status["error_code"].startswith("step_error")
    reasons = {s["name"]: s.get("skipped_reason") for s in out.status["steps"]}
    assert reasons["final_checks"] == "upstream_failure"
    assert out.status["final_state"] == "incomplete"
    # the incomplete view never carries a 'complete' label and shows only code-checked material
    assert out.result["disclaimer"] == fixed("disclaimer", "en")


def test_optional_step_failure_continues_but_marks_incomplete():
    gw = Scripted(challenger=RuntimeError)
    ctl, out = run(gw, named_config("B_full"))
    assert steps(out)["challenge"] == "failed" and steps(out)["compose"] == "done"
    assert out.result["completeness"] == "incomplete" and out.state == "incomplete"
    assert out.result["sections"]                            # still useful content, honestly labelled


def test_step_deadline_timeout_gives_incomplete():
    class Slow(MockGateway):
        async def call(self, req):
            if req.task == "composer":
                await asyncio.sleep(1.0)
            return await super().call(req)
    cfg = named_config("baseline_A").model_copy(update={"step_deadline_s": 0.05})
    ctl, out = run(Slow(), cfg)
    assert out.state == "incomplete" and out.status["error_code"] == "timeout" and steps(out)["compose"] == "failed"


def test_whole_run_deadline():
    t = {"now": 0.0}

    def clock():
        t["now"] += 400.0                                    # each look at the clock burns 400 s
        return t["now"]
    cfg = named_config("baseline_A").model_copy(update={"deadline_s": 300.0})
    ctl, out = run(MockGateway(), cfg, clock=clock)
    assert out.state == "incomplete" and out.status["error_code"] == "timeout"


def test_budget_exhausted_stops_and_is_incomplete():
    class Pricey(MockGateway):
        async def call(self, req):
            r = await super().call(req)
            r.cost_usd = 0.4
            return r
    cfg = named_config("baseline_A").model_copy(update={"budget_usd": 0.5})
    ctl, out = run(Pricey(), cfg)
    assert out.state == "incomplete" and out.status["error_code"] == "budget_exhausted"


def test_budget_exception_from_gateway_is_not_retried():
    class Broke(MockGateway):
        n = 0
        async def call(self, req):
            if req.task == "composer":
                Broke.n += 1
                raise BudgetExhausted("cap")
            return await super().call(req)
    ctl, out = run(Broke(), named_config("baseline_A"))
    assert Broke.n == 1 and out.status["error_code"] == "budget_exhausted" and out.state == "incomplete"


def test_early_view_after_case_building_before_review_finishes():
    seen = []
    ctl, out = run(MockGateway(), named_config("baseline_A"), on_early=lambda e: seen.append(e))
    assert len(seen) == 1
    e = seen[0]
    assert e["label"] == fixed("review_running", "en") and e["completeness"] == "incomplete"
    assert e["facts"] and "timeline" in e and "conflicts" in e and "gaps" in e


def test_early_view_available_when_later_step_fails():
    gw = Scripted(composer=RuntimeError)
    ctl, out = run(gw, named_config("baseline_A"))
    assert out.early is not None and out.early["facts"]


def test_reading_failure_never_partial_as_complete(tmp_path):
    d = make_case_dir(tmp_path)
    class BadReader(MockGateway):
        async def call(self, req):
            if req.task == "second_read":
                raise RuntimeError("x")
            return await super().call(req)
    ctl, out = run(BadReader(), named_config("baseline_A"), case=d)
    # second reads failing leaves facts unconfirmed (None) rather than failing the page
    assert out.state in ("complete", "incomplete")
    assert all(f["second_read_agrees"] is None for f in out.facts if f["kind"] in ("lab_value", "medicine"))


def test_two_phase_run_with_resume_from_store():
    store = SQLiteStore(":memory:")
    case = load_case_dir(FIX / "case_tiny")
    case.answers = []
    ctl = Controller(MockGateway(), named_config("baseline_A"), store, packs_dir=str(PACKS_DIR), run_id="r1")
    out_a = asyncio.run(ctl.run_until_questions(case))
    assert out_a.state == "awaiting_answers" and out_a.early and steps(out_a)["compose"] == "pending"
    assert store.get_run("r1")["state"] == "awaiting_answers"
    ctl2 = Controller(MockGateway(), named_config("baseline_A"), store, packs_dir=str(PACKS_DIR), run_id="r1")
    out_b = asyncio.run(ctl2.resume([{"question_key": "goal", "choice_ids": ["urgent"], "text": ""}]))
    assert out_b.state == "complete" and steps(out_b)["compose"] == "done"
    assert out_b.record.case.goal.endswith("urgent")


def test_user_answer_fixes_fact_new_record_version_and_rebuild():
    case = load_case_dir(FIX / "case_tiny")
    class Q(MockGateway):
        pass
    store = SQLiteStore(":memory:")
    ctl = Controller(Q(), named_config("baseline_A"), store, packs_dir=str(PACKS_DIR), run_id="r2")
    out_a = asyncio.run(ctl.run_until_questions(case))
    fid = next(f["id"] for f in out_a.facts if f["name"] == "Potassium" and f["value"] == "5.4")
    ctl2 = Controller(MockGateway(), named_config("baseline_A"), store, packs_dir=str(PACKS_DIR), run_id="r2")
    out_b = asyncio.run(ctl2.resume([{"question_key": f"confirm_{fid}", "choice_ids": ["no"]}]))
    assert out_b.record.case.record_version == 2
    assert fid not in {f["id"] for f in out_b.facts}          # rejected by the person
    old = [f for f in out_b.record.facts if f.id.startswith(fid)]
    assert len(old) == 2 and {f.status for f in old} == {"verified", "rejected"}   # nothing overwritten


def test_traces_shape_and_no_text():
    ctl, out = run(MockGateway(), named_config("B_full"))
    keys = {"step", "start", "end", "ms", "model", "effort", "prompt_version", "input_tokens", "output_tokens",
            "cost_usd", "status", "error_code"}
    for t in out.traces:
        assert keys <= set(t)
    blob = json.dumps(out.traces)
    assert "Hemoglobin" not in blob and "swollen" not in blob
    done = {t["step"]: t for t in out.traces if t["status"] == "done"}
    assert done["compose"]["prompt_version"] == "composer.v1" and done["compose"]["effort"] == "medium"
    assert done["interim_review"]["effort"] == "high"


def test_store_delete_case_removes_checkpoints():
    store = SQLiteStore(":memory:")
    ctl, out = run(MockGateway(), named_config("baseline_A"), store)
    assert store.delete_case("tiny-001") > 0 and store.latest_record(ctl.run_id) is None
