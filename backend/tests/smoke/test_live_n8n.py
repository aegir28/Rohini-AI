"""LIVE n8n smoke test (Phase 2). See conftest.py for what is real and what is stubbed.

Real: n8n 2.x running the five exported workflows, the FastAPI backend, the backend capability API, the AI Gateway
with its ledger and budget guard, PostgreSQL with the real roles and RLS. Fake: the model provider (offline
`FakeProvider`, no network, no key) and Supabase's JWKS/Storage endpoints (stubs).

Every assertion here is about what really happened in the running system: database rows, the backend's request
log, n8n's own process, database and log files."""

import json
import re
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from app.orchestration.workflows import WorkflowRegistry
from tests.docs_support import make_pdf
from tests.orch_support import PAGE
from tests.smoke.conftest import SMOKE_PROVIDER, Case, Stack, run_sql
from tests.smoke.stack import (
    CANARY_PROVIDER_KEY,
    CANARY_SERVICE_ROLE,
    HMAC_SECRET,
    REPO,
    read_jsonl,
)

pytestmark = pytest.mark.smoke
INTERNAL = "/internal/orchestrator/v1"


# ── helpers ─────────────────────────────────────────────────────────────────────────────────────────
class ConnectionSampler:
    """Samples TCP connections of every `node` process (n8n and its task runner) while a run is going."""

    def __init__(self) -> None:
        self.seen: set[tuple[str, str]] = set()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        while not self._stop.is_set():
            out = subprocess.run(
                ["lsof", "-nP", "-iTCP", "-sTCP:ESTABLISHED", "-F", "cn"],
                capture_output=True,
                text=True,
                check=False,
            ).stdout
            command = ""
            for line in out.splitlines():
                if line.startswith("c"):
                    command = line[1:]
                elif (
                    line.startswith("n")
                    and command.startswith(("node", "n8n", "MainThread"))
                    and "->" in line
                ):
                    local, remote = line[1:].split("->")
                    # keep (local port, remote): the test separates n8n's own listeners from its outbound calls
                    self.seen.add((local.rsplit(":", 1)[1], remote))
            time.sleep(0.2)

    def __enter__(self) -> "ConnectionSampler":
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=5)


@dataclass
class Happy:
    case: Case
    run_id: str
    run: dict[str, Any]
    connections: set[tuple[str, str]] = field(default_factory=set)  # (local port, remote host:port)


def started_run_id(response: httpx.Response) -> str:
    assert response.status_code == 202, response.text
    return str(response.json()["run_id"])


@pytest.fixture(scope="module")
def happy(stack: Stack) -> Happy:
    case = stack.new_case()
    with ConnectionSampler() as sampler:
        run_id = started_run_id(stack.start_analysis(case, key="smoke-happy-0001"))
        run = stack.wait_for_end(run_id)
    return Happy(case, run_id, run, sampler.seen)


# ── 1. the real path, end to end ────────────────────────────────────────────────────────────────────
def test_the_workflows_were_imported_and_published_in_a_real_n8n(stack: Stack) -> None:
    db = stack.n8n.database()
    rows = db.execute("select id, name from workflow_entity order by id").fetchall()
    assert {r[0] for r in rows} == {
        "advisorai-master",
        "advisorai-signed-call",
        "advisorai-run-stage",
        "advisorai-fanout-stage",
        "advisorai-error-recovery",
    }
    assert all("Successfully imported 1 workflow" in out for out in stack.import_output[::2])
    # `publish:workflow` made the master reachable: its webhook answers (401/403 for an unsigned call is fine).
    response = httpx.post(f"http://127.0.0.1:{stack.n8n.port}/webhook/advisorai-case-analysis", json={})
    assert response.status_code != 404


def test_a_run_started_through_fastapi_is_orchestrated_by_n8n_to_completion(
    stack: Stack, happy: Happy
) -> None:
    run = happy.run
    assert run["status"] == "complete", (run, stack.steps(happy.run_id))
    assert run["orchestrator"] == "n8n" and run["definition"] == "case_analysis"
    assert run["external_execution_id"], "n8n reported its execution id to the backend"
    steps = stack.steps(happy.run_id)
    assert len(steps) == 16
    assert {s["status"] for s in steps.values()} <= {"done", "skipped"}


def test_stage_descriptors_come_from_configuration_and_are_executed_in_order(
    stack: Stack, happy: Happy
) -> None:
    log = stack.requests_for(happy.run_id)
    calls = [r["path"].split(happy.run_id)[1] for r in log]
    assert calls[0] == "/begin" and calls[-1] == "/finish"
    stage_calls = [c.split("/")[2] for c in calls if c.startswith("/stages/") and c.count("/") == 2]
    expected = [
        "intake_safety",
        "document_text",
        "fact_extraction",
        "case_structuring",
        "evidence_retrieval",
        "routing",
        "specialist_fanout",
        "specialist_collect",
        "evidence_verification",
        "cross_review",
        "interim_review",
        "personalized_questions",
        "final_report",
    ]
    assert stage_calls == expected, "n8n ran the stages in the order the backend described, no more, no fewer"


def test_every_call_from_n8n_to_the_backend_was_signed(stack: Stack, happy: Happy) -> None:
    log = stack.requests_for(happy.run_id)
    assert log and all(r["signed"] for r in log if r["path"].startswith(INTERNAL))
    assert all(r["status"] and r["status"] < 300 for r in log)


def test_conditional_stage_is_skipped_by_n8n_with_the_reason_preserved(stack: Stack, happy: Happy) -> None:
    steps = stack.steps(happy.run_id)
    assert (
        steps["vision_ocr"]["status"] == "skipped"
        and steps["vision_ocr"]["note"] == "condition_not_met:needs_ocr"
    )
    skip_calls = [
        r for r in stack.requests_for(happy.run_id) if r["path"].endswith("/stages/vision_ocr/skip")
    ]
    assert len(skip_calls) == 1, (
        "n8n evaluated `when` from the flags and asked the backend to record the skip"
    )
    assert not any(r["path"].endswith("/stages/vision_ocr") for r in stack.requests_for(happy.run_id))
    art = stack.artifacts(happy.run_id)["stage:vision_ocr"]
    assert art["payload"]["status"] == "skipped" and art["payload"]["condition"] == "needs_ocr"


def test_generic_fanout_ran_a_plan_then_every_item_then_fanned_in(stack: Stack, happy: Happy) -> None:
    paths = [r["path"].split(happy.run_id)[1] for r in stack.requests_for(happy.run_id)]
    assert (
        paths.count("/stages/specialist_fanout") == 1 and paths.count("/stages/specialist_fanout/plan") == 1
    )
    items = [p for p in paths if p.startswith("/stages/specialist_fanout/items/")]
    assert sorted(items) == [
        "/stages/specialist_fanout/items/general_medicine",
        "/stages/specialist_fanout/items/medication_safety",
    ]
    assert paths.index("/stages/specialist_collect") > max(paths.index(i) for i in items)
    arts = stack.artifacts(happy.run_id)
    assert (
        arts["specialist:general_medicine"]["status"] == "ok"
        and arts["specialist:medication_safety"]["status"] == "ok"
    )


def test_the_model_path_is_n8n_to_backend_to_gateway_to_the_fake_provider(stack: Stack, happy: Happy) -> None:
    usage = stack.usage(happy.run_id)
    assert usage, "the AI Gateway recorded every model call in the ledger"
    expected = (
        "openai" if SMOKE_PROVIDER == "wire" else "fake"
    )  # `openai` = the REAL adapter, LOCAL wire server
    assert {u["provider"] for u in usage} == {expected}, "no other provider was ever involved"
    nodes = {u["node"] for u in usage}
    assert {"fact_extraction", "agent.general_medicine", "agent.medication_safety", "interim_review"} <= nodes
    assert all(u["outcome"] == "success" for u in usage)


def test_artifacts_and_the_final_report_are_persisted_and_served(stack: Stack, happy: Happy) -> None:
    arts = stack.artifacts(happy.run_id)
    for key in (
        "case_context:-",
        "routing_plan:-",
        "verification:-",
        "synthesis:-",
        "questions:-",
        "report:-",
    ):
        assert key in arts and arts[key]["status"] == "ok", key
    response = httpx.get(
        f"{stack.base}/api/v1/analysis/{happy.run_id}/report", headers=stack.headers(happy.case), timeout=30
    )
    assert response.status_code == 200
    report = response.json()
    assert [s["number"] for s in report["sections"]] == list(range(1, 13))
    assert report["review_status"] == "ready"


def test_n8n_only_ever_talked_to_the_backend(stack: Stack, happy: Happy) -> None:
    """Outbound connections of the n8n processes (n8n itself and its task runner), sampled during a whole run.
    A connection INTO n8n (its webhook port) or between n8n and its own task broker is not outbound."""
    own_listeners = {str(stack.n8n.port), "5679"}
    outbound = {remote for local, remote in happy.connections if local not in own_listeners}
    internal = {remote for local, remote in happy.connections if local in own_listeners}
    assert outbound, "the sampler saw n8n calling the backend"
    # n8n's own task-runner broker (5679) is n8n talking to itself, not an outbound call.
    external = {r for r in outbound if r.rsplit(":", 1)[1] not in own_listeners}
    assert {r.rsplit(":", 1)[1] for r in external} == {str(stack.backend.port)}, (outbound, internal)
    # In particular: nothing on the Postgres port, nothing on 443 (a model provider), no other host at all.
    assert all(r.startswith("127.0.0.1:") for r in outbound)


# ── 2. HMAC, both directions ────────────────────────────────────────────────────────────────────────
def test_the_backend_refuses_internal_calls_that_are_not_correctly_signed(stack: Stack, happy: Happy) -> None:
    path = f"{INTERNAL}/runs/{happy.run_id}/stages/intake_safety"
    ok = stack.signed_internal("POST", path)
    # Positive control: a valid signature is accepted. (The run is finished, so the backend answers that it is not
    # active; it does not re-run anything. The cached-result behaviour is tested on an ACTIVE run below.)
    assert ok.status_code == 200 and ok.json()["code"] == "run_not_active", ok.text
    assert httpx.post(f"{stack.base}{path}", timeout=30).status_code in (401, 403), "unsigned"
    assert stack.signed_internal("POST", path, secret="0" * 64).status_code in (401, 403), "wrong secret"
    assert stack.signed_internal("POST", path, ts_offset=-3600).status_code in (401, 403), "stale timestamp"
    assert stack.signed_internal("POST", path, ts_offset=3600).status_code in (401, 403), "future timestamp"
    assert stack.signed_internal("POST", path, tamper=True).status_code in (401, 403), (
        "body changed after signing"
    )
    other = f"{INTERNAL}/runs/{happy.run_id}/stages/routing"
    ts, sig = (
        lambda r: (r.request.headers["X-Advisorai-Timestamp"], r.request.headers["X-Advisorai-Signature"])
    )(ok)
    replayed_elsewhere = httpx.post(
        f"{stack.base}{other}",
        content=b"{}",
        headers={
            "X-Advisorai-Timestamp": ts,
            "X-Advisorai-Signature": sig,
            "Content-Type": "application/json",
        },
        timeout=30,
    )
    assert replayed_elsewhere.status_code in (401, 403), "a signature for one path is useless on another"


def test_n8n_refuses_a_start_request_that_is_not_correctly_signed(stack: Stack) -> None:
    case = stack.new_case()
    run_id = str(uuid.uuid4())
    body = json.dumps(
        {
            "schema_version": "orchestration_start.v1",
            "run_id": run_id,
            "case_id": str(case.case_id),
            "workflow": "case_analysis",
            "resume": False,
        },
        separators=(",", ":"),
    ).encode()
    url = f"http://127.0.0.1:{stack.n8n.port}/webhook/advisorai-case-analysis"
    before = len(read_jsonl(stack.request_log))
    unsigned = httpx.post(url, content=body, headers={"Content-Type": "application/json"}, timeout=30)
    bad = httpx.post(
        url,
        content=body,
        timeout=30,
        headers={
            "Content-Type": "application/json",
            "X-Advisorai-Timestamp": str(int(time.time())),
            "X-Advisorai-Signature": "0" * 64,
        },
    )
    time.sleep(4)
    assert unsigned.status_code >= 400 and bad.status_code >= 400, (unsigned.status_code, bad.status_code)
    assert not [r for r in read_jsonl(stack.request_log)[before:] if run_id in r["path"]], (
        "n8n never called back"
    )


# ── 3. idempotency ──────────────────────────────────────────────────────────────────────────────────
def test_a_retried_start_returns_the_same_run_and_n8n_runs_it_once(stack: Stack) -> None:
    case = stack.new_case()
    first = stack.start_analysis(case, key="smoke-idem-00001")
    second = stack.start_analysis(case, key="smoke-idem-00001")
    assert first.status_code == second.status_code == 202
    assert first.json()["run_id"] == second.json()["run_id"]
    assert first.json()["created"] is True and second.json()["created"] is False
    run_id = first.json()["run_id"]
    stack.wait_for_end(run_id)
    begins = [r for r in stack.requests_for(run_id) if r["path"].endswith("/begin")]
    assert len(begins) == 1, "n8n was triggered exactly once"


def test_re_running_a_finished_stage_of_an_active_run_is_cached_and_never_re_billed(stack: Stack) -> None:
    """Hold the run open at `finish`, then call the already-finished stages again, as a retrying n8n would."""
    case = stack.new_case()
    stack.set_control(faults=[{"match": "/finish$", "delay_s": 25, "times": 1}])
    run_id = started_run_id(stack.start_analysis(case))
    deadline = time.time() + 120
    while time.time() < deadline and stack.steps(run_id)["final_report"]["status"] != "done":
        time.sleep(0.5)
    assert stack.run(run_id)["status"] == "running", "the run is still open"
    before = len(stack.usage(run_id))
    assert before >= 4
    for stage in ("fact_extraction", "interim_review", "final_report"):
        response = stack.signed_internal("POST", f"{INTERNAL}/runs/{run_id}/stages/{stage}")
        assert response.status_code == 200 and response.json()["cached"] is True, (stage, response.text)
    item = stack.signed_internal(
        "POST", f"{INTERNAL}/runs/{run_id}/stages/specialist_fanout/items/general_medicine"
    )
    assert item.status_code == 200 and item.json()["cached"] is True
    assert len(stack.usage(run_id)) == before, "no new model call, no new ledger row"
    stack.wait_for_end(run_id)
    stack.set_control()


# ── 4. retries and timeouts ─────────────────────────────────────────────────────────────────────────
def test_a_transient_backend_failure_is_retried_by_n8n_and_the_run_still_completes(stack: Stack) -> None:
    case = stack.new_case()
    stack.set_control(faults=[{"match": "/stages/routing$", "status": 503, "times": 1}])
    run_id = started_run_id(stack.start_analysis(case))
    run = stack.wait_for_end(run_id)
    stack.set_control()
    routing = [r for r in stack.requests_for(run_id) if r["path"].endswith("/stages/routing")]
    assert [r["status"] for r in routing][:2] == [503, 200], routing
    assert routing[1]["t"] - routing[0]["t"] >= 4, "n8n waited the configured backoff before retrying"
    assert run["status"] == "complete"


def test_a_stage_that_times_out_is_retried_and_the_retry_is_cached_not_billed_twice(stack: Stack) -> None:
    """The backend does the work but answers after n8n's timeout (10 s for fact_extraction in this run)."""
    case = stack.new_case()
    stack.set_control(faults=[{"match": "/stages/fact_extraction$", "delay_after": 14, "times": 1}])
    run_id = started_run_id(stack.start_analysis(case))
    run = stack.wait_for_end(run_id)
    stack.set_control()
    # The delayed first request is logged when the backend finally answers it (after n8n gave up and the run
    # moved on), so wait for that line before counting.
    deadline = time.time() + 20
    while time.time() < deadline:
        calls = [r for r in stack.requests_for(run_id) if r["path"].endswith("/stages/fact_extraction")]
        if len(calls) >= 2:
            break
        time.sleep(0.5)
    assert len(calls) == 2, "n8n timed out once and retried"
    assert run["status"] == "complete"
    extraction = [u for u in stack.usage(run_id) if u["node"] == "fact_extraction"]
    documents = [k for k in stack.artifacts(run_id) if k.startswith("facts:")]
    # One model call per document (the case has its uploaded document AND the person's own description). A
    # duplicate execution of the stage would show as more calls than documents.
    assert documents and len(extraction) == len(documents), (
        "each document was extracted once: the retry returned the stored result"
    )
    retry = [r for r in calls if not r["injected"]]
    assert retry and all(r["seconds"] < 5 for r in retry), (
        "the retry was answered from the stored result, not recomputed"
    )


def test_a_persistent_failure_of_a_critical_stage_fails_the_run_safely(stack: Stack) -> None:
    case = stack.new_case()
    stack.set_control(faults=[{"match": "/stages/routing$", "status": 500, "times": 20}])
    run_id = started_run_id(stack.start_analysis(case))
    run = stack.wait_for_end(run_id)
    stack.set_control()
    assert run["status"] == "failed"
    steps = stack.steps(run_id)
    assert steps["routing"]["status"] in ("failed", "pending")
    assert steps["final_report"]["status"] == "pending", "nothing after the failure ran"
    assert "report:-" not in stack.artifacts(run_id), "no report is invented for a failed run"


# ── 5. partial failure and a flag-driven skip ───────────────────────────────────────────────────────
def test_one_specialist_failing_does_not_fail_the_run_and_nothing_is_invented(stack: Stack) -> None:
    case = stack.new_case()
    stack.set_control(fail_medication=True)
    run_id = started_run_id(stack.start_analysis(case))
    run = stack.wait_for_end(run_id)
    stack.set_control()
    assert run["status"] == "partial", run
    arts = stack.artifacts(run_id)
    assert arts["specialist:general_medicine"]["status"] == "ok"
    down = arts["specialist:medication_safety"]
    assert down["status"] == "unavailable" and down["payload"].get("report") is None
    steps = stack.steps(run_id)
    # one usable specialist < min_specialists_for_cross_review: the flag is false and n8n skips the stage
    assert steps["cross_review"]["status"] == "skipped"
    assert steps["cross_review"]["note"] == "condition_not_met:enough_specialists"
    assert steps["final_report"]["status"] in ("done", "warning")
    summary = arts["run_summary:-"]["payload"]
    assert summary["agents_unavailable"] == ["medication_safety"] and summary["agents_ok"] == [
        "general_medicine"
    ]


# ── 5b. any set of specialists through the same, unchanged workflows ────────────────────────────────
def test_a_larger_registry_selects_more_specialists_and_the_unchanged_n8n_workflows_run_them(
    stack: Stack,
) -> None:
    """Enable the whole library in the backend (a registry/configuration change only) and run the same case: the router
    selects the perspectives its signals justify (diabetes: diabetology and endocrinology join the baseline and the
    medicine review), the plan carries their ids, and the SAME imported n8n workflows fan out and in."""
    import hashlib

    workflows = sorted((REPO / "n8n" / "workflows").glob("*.json"))
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in workflows]
    every = "general_medicine,medication_safety,diabetology,endocrinology,cardiology,neurology,orthopedics,radiology"
    stack.backend.stop()
    stack.backend.env["SMOKE_ENABLED_AGENTS"] = every
    stack.backend.start()
    try:
        case = stack.new_case()
        run_id = started_run_id(stack.start_analysis(case))
        run = stack.wait_for_end(run_id)
    finally:
        stack.backend.stop()
        stack.backend.env["SMOKE_ENABLED_AGENTS"] = "general_medicine,medication_safety"
        stack.backend.start()
    assert run["status"] in ("complete", "partial"), run
    paths = [r["path"].split(run_id)[1] for r in stack.requests_for(run_id)]
    items = sorted(p.rsplit("/", 1)[1] for p in paths if p.startswith("/stages/specialist_fanout/items/"))
    # `specialists.plan: all_enabled`: every enabled specialist is planned for every case.
    assert items == sorted(every.split(","))
    assert paths.count("/stages/specialist_fanout/plan") == 1  # one plan, however many items
    arts = stack.artifacts(run_id)
    assert all(arts[f"specialist:{i}"]["status"] == "ok" for i in items)
    assert not any(k.startswith("specialist:") and k.split(":")[1] not in items for k in arts)
    assert stack.steps(run_id)["cross_review"]["status"] == "done"
    assert before == [hashlib.sha256(p.read_bytes()).hexdigest() for p in workflows]


# ── 6. another workflow definition through the same, unchanged master ───────────────────────────────
def test_second_opinion_definition_runs_through_the_same_n8n_master(stack: Stack) -> None:
    """The second-opinion graph is configuration only: the same, unchanged master and fan-out run it. It needs a
    finished baseline analysis and a ready second-opinion document."""
    case = stack.new_case()
    baseline = started_run_id(stack.start_analysis(case))
    assert stack.wait_for_end(baseline)["status"] in ("complete", "partial")
    doc_id = uuid.uuid4()
    path = f"{case.user_id}/{case.case_id}/{doc_id}"
    run_sql(
        "insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path,"
        " mime_type, size_bytes, pages, role) values (:d, :o, :c, 'lab', 'second.pdf', 'ready', :path,"
        " 'application/pdf', 1000, 1, 'second_opinion')",
        {"d": doc_id, "o": case.user_id, "c": case.case_id, "path": path},
    )
    stack.objects[path] = make_pdf([PAGE])
    response = httpx.post(
        f"{stack.base}/__smoke__/start",
        params={
            "user": str(case.user_id),
            "case": str(case.case_id),
            "key": "smoke-second-0001",
            "workflow": "second_opinion",
            "baseline": baseline,
        },
        timeout=30,
    )
    run_id = response.json()["run_id"]
    run = stack.wait_for_end(run_id)
    assert run["definition"] == "second_opinion" and run["status"] in ("complete", "partial"), run
    steps = stack.steps(run_id)
    expected = WorkflowRegistry.from_file().get("second_opinion").stage_ids
    assert expected[-1] == "comparison" and "specialist_fanout" in expected
    assert list(steps) == expected
    assert steps["comparison"]["status"] in ("done", "warning"), steps["comparison"]
    assert "comparison:-" in stack.artifacts(run_id)


# ── 7. errors are recoverable ───────────────────────────────────────────────────────────────────────
def test_a_crashed_master_is_failed_by_the_error_workflow_not_left_running(stack: Stack) -> None:
    """`begin` succeeds on the backend (n8n's execution id is recorded) but its reply is corrupted on the way
    back, so the master throws. n8n runs the error workflow (90), which tells the backend to fail that run."""
    case = stack.new_case()
    stack.set_control(faults=[{"match": "/begin$", "replace_body": '{"stages": "broken"}', "times": 1}])
    run_id = started_run_id(stack.start_analysis(case))
    run = stack.wait_for_end(run_id, timeout=300)
    stack.set_control()
    assert run["status"] == "failed", run
    assert run["external_execution_id"], "the backend knew which n8n execution to fail"
    fails = [
        r
        for r in read_jsonl(stack.request_log)
        if "/executions/" in r["path"] and r["path"].endswith("/fail")
    ]
    assert any(r["path"].endswith(f"/executions/{run['external_execution_id']}/fail") for r in fails)
    assert "report:-" not in stack.artifacts(run_id)


def test_a_run_survives_n8n_being_killed_and_resumes_without_redoing_work(stack: Stack) -> None:
    case = stack.new_case()
    stack.set_control(faults=[{"match": "/stages/routing$", "delay_s": 40, "times": 1}])
    run_id = started_run_id(stack.start_analysis(case))
    deadline = time.time() + 60
    while time.time() < deadline and not [
        r for r in stack.requests_for(run_id) if r["path"].endswith("/stages/routing")
    ]:
        time.sleep(0.3)
    time.sleep(1)
    stack.restart_n8n(kill=True)  # n8n dies mid-run (SIGKILL); the run is left `running`
    stack.set_control()
    assert stack.run(run_id)["status"] == "running"
    done_before = {k: v["status"] for k, v in stack.steps(run_id).items() if v["status"] == "done"}
    billed_before = [u["node"] for u in stack.usage(run_id)]
    resume = httpx.post(
        f"{stack.base}/api/v1/analysis/{run_id}/resume", headers=stack.headers(case), timeout=30
    )
    assert resume.status_code == 202, resume.text
    run = stack.wait_for_end(run_id, timeout=300)
    assert run["status"] == "complete", (run, stack.steps(run_id))
    assert "fact_extraction" in done_before
    after = [u["node"] for u in stack.usage(run_id)]
    documents = [k for k in stack.artifacts(run_id) if k.startswith("facts:")]
    assert documents, "the documents were extracted"
    # One extraction per document, and resuming after the kill billed none of them again.
    assert after.count("fact_extraction") == billed_before.count("fact_extraction") == len(documents), (
        "not re-billed"
    )


# ── 7b. accounting integrity: a call whose cost cannot be recorded fails closed ─────────────────────
def test_a_ledger_write_failure_fails_the_call_and_holds_its_budget_reservation(stack: Stack) -> None:
    case = stack.new_case()
    run_sql("delete from public.ai_budget_reservations")
    stack.set_control(fail_ledger=True)
    run_id = started_run_id(stack.start_analysis(case))
    run = stack.wait_for_end(run_id)
    stack.set_control()
    assert run["status"] == "failed", "the first model call (fact extraction, critical) could not be recorded"
    steps = stack.steps(run_id)
    assert (
        steps["fact_extraction"]["status"] == "failed" and steps["fact_extraction"]["reason_code"] is not None
    )
    assert "report:-" not in stack.artifacts(run_id) and "facts:-" not in stack.artifacts(run_id)
    held = run_sql(
        "select micro_usd, held, expires_at = 'infinity' as forever from public.ai_budget_reservations"
    )
    assert held and all(r["held"] and r["forever"] and r["micro_usd"] > 0 for r in held), (
        "cost is still counted"
    )
    assert stack.usage(run_id) == [], "no usage row was written: the held reservation carries the cost"
    # A person reconciles the hold (here: nothing real was spent, so it is simply released), and the next case runs.
    run_sql("delete from public.ai_budget_reservations where held")
    time.sleep(31)  # the backend pauses new reservations for its cooldown after a ledger failure
    ok = stack.new_case()
    assert stack.wait_for_end(started_run_id(stack.start_analysis(ok)))["status"] == "complete"


# ── 8. the boundary, and no secrets ─────────────────────────────────────────────────────────────────
FORBIDDEN_ENV = re.compile(
    r"OPENAI|ANTHROPIC|API_KEY|DATABASE|POSTGRES|SERVICE_ROLE|SUPABASE|JWT|AUDIT", re.I
)


def test_n8n_holds_no_provider_key_no_database_credential_and_no_other_secret(
    stack: Stack, happy: Happy
) -> None:
    env = stack.n8n.environ_of_process()
    assert not [
        k
        for k in env
        if k.startswith("ADVISORAI_")
        and k
        not in ("ADVISORAI_API_BASE_URL", "ADVISORAI_N8N_HMAC_SECRET", "ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS")
    ]
    assert not [k for k in env if FORBIDDEN_ENV.search(k)], (
        "no provider/database/service-role variable in n8n"
    )
    values = " ".join(env.values())
    assert CANARY_PROVIDER_KEY not in values and CANARY_SERVICE_ROLE not in values
    assert not re.search(r"postgres(ql)?(\+\w+)?://", values)
    db = stack.n8n.database()
    assert db.execute("select count(*) from credentials_entity").fetchone()[0] == 0, (
        "n8n has no stored credential"
    )
    for name, nodes in db.execute("select name, nodes from workflow_entity").fetchall():
        types = {n["type"] for n in json.loads(nodes)}
        assert not [
            t for t in types if re.search(r"postgres|supabase|openai|anthropic|mysql|mongo|redis", t, re.I)
        ], (name, types)
        assert "credentials" not in nodes, name


def test_no_secret_appears_in_any_log_or_in_n8n_storage(stack: Stack, happy: Happy) -> None:
    secrets_to_find = {
        "provider key": CANARY_PROVIDER_KEY,
        "service role key": CANARY_SERVICE_ROLE,
        "hmac secret": HMAC_SECRET,
        **{f"{role} password": pw for role, pw in stack.db_passwords.items()},
    }
    files = [stack.n8n.log, stack.workdir / "backend.log", stack.request_log]
    files += [p for p in stack.n8n.folder.rglob("*") if p.is_file() and p != stack.n8n.log]
    for path in files:
        data = path.read_bytes()
        for label, secret in secrets_to_find.items():
            assert secret.encode() not in data, f"{label} found in {path.name}"
    # the backend's own log must not carry the identity or the document text either
    backend_log = (stack.workdir / "backend.log").read_text(errors="ignore")
    assert "Metformin" not in backend_log and "HbA1c" not in backend_log
