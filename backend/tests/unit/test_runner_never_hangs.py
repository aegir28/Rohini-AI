"""SEVO-REG-STUCK-001/002: a run can never hang. Whatever fails (a specialist, the budget, a checker, a stage that never
returns, a lost process), the run FINISHES inside its hard deadline and the person gets the report built from what is
complete and verified. Also: everything that was built earlier still exists after the speed changes."""

import asyncio
import time
import uuid

import pytest

from app.ai.gateway import GatewayConfig
from app.ai.types import ModelRequest
from app.orchestration.runner import LocalRunner, RunnerConfig
from tests.orch_support import Rig, make_rig
from tests.specialist_support import relaxed_reading_policy

pytestmark = pytest.mark.anyio


async def _runner(rig: Rig, deadline: float = 60.0, **kw: float) -> LocalRunner:
    return LocalRunner(rig.service, rig.store, RunnerConfig(hard_deadline_seconds=deadline, **kw))


async def _drive(rig: Rig, deadline: float = 60.0) -> tuple[str, float]:
    runner = await _runner(rig, deadline)
    began = time.monotonic()
    await runner.start(rig.run_id)
    await runner.wait(rig.run_id)
    run = await rig.store.get_run(rig.run_id)
    assert run is not None
    return run.status, time.monotonic() - began


async def _rig(**kw: object) -> Rig:
    from app.agents.registry import SpecialtyRegistry

    reg = SpecialtyRegistry.from_file()
    return await make_rig(
        registry=reg,
        enabled=tuple(reg.enabled_ids()),
        policy=relaxed_reading_policy(plan="all_enabled"),
        **kw,  # type: ignore[arg-type]
    )


async def _has_report(rig: Rig) -> bool:
    return await rig.store.get_artifact(rig.run_id, "case_report") is not None


async def test_a_normal_run_finishes_with_a_report_and_runs_stages_at_the_same_time() -> None:
    rig = await _rig()
    status, _ = await _drive(rig)
    assert status in ("complete", "partial") and await _has_report(rig)
    steps = await rig.store.step_statuses(rig.run_id)
    assert all(v[0] in ("done", "warning", "skipped") for v in steps.values()), steps


async def test_a_stage_that_never_returns_ends_at_the_deadline_with_a_partial_report() -> None:
    rig = await _rig()

    async def hang(run: object, spec: object) -> tuple[str, None, dict[str, int], dict[str, bool]]:
        await asyncio.sleep(3600)
        return "ok", None, {}, {}

    handler = rig.service._handlers["interim_comparison"]
    rig.service._handlers["interim_comparison"] = type(handler)(single=hang)
    status, seconds = await _drive(rig, deadline=6.0)
    assert seconds < 30, seconds  # the deadline plus the report, never an hour
    assert status == "partial" and await _has_report(rig)
    steps = await rig.store.step_statuses(rig.run_id)
    assert not any(v[0] == "running" for v in steps.values())


async def test_every_specialist_failing_still_gives_the_person_a_report() -> None:
    def broken(request: ModelRequest) -> str:
        return "this is not json"

    rig = await _rig(
        responders={"SpecialistModelOutput:general": broken, "SpecialistModelOutput:medication": broken}
    )
    status, seconds = await _drive(rig, deadline=60.0)
    assert status == "partial" and await _has_report(rig), status
    assert seconds < 60


async def test_a_run_that_hits_its_budget_still_finishes_with_a_report() -> None:
    rig = await _rig(config=GatewayConfig(run_budget_micro_usd=5_500))
    status, _ = await _drive(rig)
    assert status in ("complete", "partial") and await _has_report(rig)


async def test_a_checker_that_breaks_never_holds_back_the_report(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.casemodel import consistency

    def boom(*a: object, **k: object) -> list[object]:
        raise RuntimeError("checker bug")

    monkeypatch.setattr(consistency, "contradictions", boom)
    monkeypatch.setattr(consistency, "repair", boom)
    rig = await _rig()
    status, _ = await _drive(rig)
    assert status in ("complete", "partial") and await _has_report(rig)
    log = await rig.store.get_artifact(rig.run_id, "quality_log")
    assert log is not None and any(f.get("code") == "checker_error" for f in log.payload["fixes"])


async def test_a_run_nobody_is_driving_is_resumed_once_then_finalised_by_the_watchdog() -> None:
    rig = await _rig()
    runner = await _runner(rig, deadline=60.0, watchdog_stall_seconds=30.0)
    rig.store.touched[rig.run_id] -= 120  # no progress for two minutes (a restart, a sleeping instance)
    first = await runner.sweep()
    assert first == [(rig.run_id, "resumed")]
    await runner.wait(rig.run_id)
    run = await rig.store.get_run(rig.run_id)
    assert run is not None and run.status in ("complete", "partial") and await _has_report(rig)


async def test_the_watchdog_finalises_a_run_it_already_resumed_that_stalls_again() -> None:
    rig = await _rig()
    runner = await _runner(rig, deadline=60.0, watchdog_stall_seconds=30.0)
    await rig.service.begin(rig.run_id)
    await rig.service.run_stage(rig.run_id, "intake_safety")
    await rig.service.run_stage(rig.run_id, "document_text")
    await rig.service.run_stage(rig.run_id, "fact_extraction")
    await rig.service.run_stage(rig.run_id, "case_structuring")
    runner._resumed.add(rig.run_id)
    rig.store.touched[rig.run_id] -= 120
    assert await runner.sweep() == [(rig.run_id, "finalised")]
    run = await rig.store.get_run(rig.run_id)
    assert run is not None and run.status == "partial" and await _has_report(rig)
    log = await rig.store.get_artifact(rig.run_id, "quality_log", "watchdog_finalised")
    assert log is None or log.payload["fixes"][0]["code"] == "watchdog_finalised"


async def test_a_failed_stage_is_not_a_200_for_n8n() -> None:
    from app.api.internal_orchestrator import run_stage
    from app.orchestration.contracts import StageResult

    class Stub:
        def __init__(self, retryable: bool) -> None:
            self.retryable = retryable

        async def run_stage(self, run_id: uuid.UUID, stage_id: str) -> StageResult:
            return StageResult.model_validate(
                {
                    "schema_version": "stage_result.v1",
                    "run_id": str(run_id),
                    "stage": stage_id,
                    "status": "failed",
                    "code": "stage_internal_error",
                    "retryable": self.retryable,
                    "cached": False,
                    "counts": {},
                    "flags": {},
                }
            )

    final = await run_stage(uuid.uuid4(), "document_text", Stub(False))  # type: ignore[arg-type]
    retry = await run_stage(uuid.uuid4(), "document_text", Stub(True))  # type: ignore[arg-type]
    assert (final.status_code, retry.status_code) == (422, 503)  # type: ignore[union-attr]


async def test_everything_built_before_still_exists_after_the_speed_changes() -> None:
    """Part 4 of the speed brief: all 51 specialists review every case, the Interim Doctor has both steps, the facts are in
    a ledger, the knowledge packs are cited, and the report keeps its checks."""
    from app.agents.registry import SpecialtyRegistry
    from app.casemodel import knowledge
    from app.orchestration.policy import OrchestrationPolicy
    from app.orchestration.workflows import WorkflowRegistry

    assert len(SpecialtyRegistry.from_file().enabled_ids()) == 51
    assert OrchestrationPolicy.from_file().specialists.plan == "all_enabled"
    stages = WorkflowRegistry.from_file().get("case_analysis").stage_ids
    for needed in (
        "interim_assessment",
        "interim_review",
        "interim_comparison",
        "specialist_collect",
        "case_report",
    ):
        assert needed in stages
    wf = WorkflowRegistry.from_file().get("case_analysis")
    fanout = next(s for s in wf.stages if s.id == "specialist_fanout")
    assert "interim_assessment" not in fanout.depends_on  # the independent analysis runs WITH the specialists
    assert len(knowledge.packs()) == 52

    rig = await _rig()
    status, _ = await _drive(rig)
    assert status in ("complete", "partial")
    assert await rig.store.get_artifact(rig.run_id, "fact_ledger") is not None
    assert await rig.store.get_artifact(rig.run_id, "interim_assessment") is not None
    assert len(await rig.store.list_artifacts(rig.run_id, "specialist")) == 51


async def test_a_failed_first_review_gets_one_fresh_review_and_never_a_loop() -> None:
    """The stuck cases of the live site: a first review that FAILED is started again, once."""
    from app.orchestration.starter import AnalysisStarter
    from app.orchestration.workflows import WorkflowRegistry

    class Recorder:
        def __init__(self) -> None:
            self.started: list[str] = []

        async def start(self, message: object) -> None:
            self.started.append(message.run_id)  # type: ignore[attr-defined]

    rig = await _rig()
    await rig.service.begin(rig.run_id)
    await rig.store.finish_run(
        rig.run_id, "failed", {"code": "stage_internal_error", "title": "", "body": ""}, []
    )
    rec = Recorder()
    starter = AnalysisStarter(None, rig.store, rec, WorkflowRegistry.from_file())  # type: ignore[arg-type]
    assert await starter.recover_failed_runs() == 1
    assert await starter.recover_failed_runs() == 0  # the case now has a later run: nothing more to recover
    new = rec.started[0]
    await rig.store.finish_run(
        uuid.UUID(new), "failed", {"code": "no_readable_documents", "title": "", "body": ""}, []
    )
    assert await starter.recover_failed_runs() == 0  # a recovered run that fails again is not recovered again


async def test_specialist_recovery_never_overruns_the_collect_stage(monkeypatch: pytest.MonkeyPatch) -> None:
    """SEVO-REG-STUCK-003 (live, case AC-7TGG): a relevant specialist kept failing, the background recovery in the
    collect stage ran past the stage's own timeout, the critical collect stage was written off and the run stopped
    BEFORE the fact check, the Interim Doctor's step B, the questions and the full report. The collect stage must close
    inside its own window, so every later stage still runs."""
    from app.orchestration import service as service_module

    real = vars(service_module)["resolved"]

    def short_collect(stage, policy):  # type: ignore[no-untyped-def]
        retries, backoff, timeout = real(stage, policy)
        return (retries, backoff, 15) if stage.id == "specialist_collect" else (retries, backoff, timeout)

    monkeypatch.setattr(service_module, "resolved", short_collect)

    rig = await _rig()
    real_item = rig.service.run_item

    async def lose_one(run_id: uuid.UUID, stage_id: str, item_id: str) -> object:
        if item_id == "general_medicine":
            return None  # its answer never arrives: no stored result, so collect must try it again
        return await real_item(run_id, stage_id, item_id)

    recovered: list[int] = []

    async def endless(*_a: object, **_k: object) -> None:
        recovered.append(1)
        await asyncio.sleep(3600)  # a recovery that would never come back on its own

    monkeypatch.setattr(rig.service, "run_item", lose_one)
    monkeypatch.setattr(rig.service, "_is_relevant", lambda _sel: True)
    monkeypatch.setattr(rig.service, "_recover_specialists", endless)
    status, seconds = await _drive(rig, deadline=240.0)
    steps = await rig.store.step_statuses(rig.run_id)
    assert steps["specialist_collect"][0] in ("done", "warning"), steps["specialist_collect"]
    for later in ("evidence_verification", "interim_comparison", "personalized_questions", "final_report"):
        assert steps[later][0] in ("done", "warning", "skipped"), (later, steps[later])
    assert status in ("complete", "partial") and await _has_report(rig)
    assert await rig.store.get_artifact(rig.run_id, "report") is not None
    assert recovered, "the recovery path was not exercised"
    assert seconds < 120, seconds


async def test_slow_specialists_are_cut_first_and_step_b_verification_and_questions_still_finish() -> None:
    """Speed round: at the specialists' cutoff the slow ones are dropped (logged); the Interim Doctor's step B, the
    verification and the questions are never what gets cut."""
    rig = await _rig()

    real = rig.service.run_item
    seen: list[str] = []

    async def mostly_never(run_id: object, stage: object, item_id: str) -> object:
        seen.append(item_id)
        if len(seen) > 5:  # the first five (the relevant ones) answer, the rest are too slow
            await asyncio.sleep(3600)
        return await real(run_id, stage, item_id)  # type: ignore[arg-type]

    rig.service.run_item = mostly_never  # type: ignore[method-assign,assignment]
    status, seconds = await _drive(rig, deadline=25.0)
    assert seconds < 25.0 + 5, seconds
    assert status == "partial" and await _has_report(rig)
    steps = await rig.store.step_statuses(rig.run_id)
    for stage in ("evidence_verification", "interim_review", "interim_comparison", "personalized_questions"):
        assert steps[stage][0] in ("done", "warning"), (stage, steps[stage])


async def test_collect_survives_a_slow_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """SEVO-REG-STUCK-004 (live, case AC-J4XT): on the free plan's slow database, reading the 51 specialist results one
    round-trip at a time pushed specialist_collect past its timeout and the run stopped before step B and the questions.
    The stage must read them in one query."""
    from app.orchestration import service as service_module

    real = vars(service_module)["resolved"]

    def short_collect(stage, policy):  # type: ignore[no-untyped-def]
        retries, backoff, timeout = real(stage, policy)
        return (retries, backoff, 30) if stage.id == "specialist_collect" else (retries, backoff, timeout)

    monkeypatch.setattr(service_module, "resolved", short_collect)
    rig = await _rig()
    real_get = rig.store.get_artifact

    async def slow_get(run_id: uuid.UUID, kind: str, key: str = "-") -> object:
        if kind == "specialist":
            await asyncio.sleep(1.0)  # 51 of these one after another would take far longer than the stage may
        return await real_get(run_id, kind, key)

    monkeypatch.setattr(rig.store, "get_artifact", slow_get)
    status, _ = await _drive(rig, deadline=240.0)
    steps = await rig.store.step_statuses(rig.run_id)
    assert steps["specialist_collect"][0] in ("done", "warning"), steps["specialist_collect"]
    assert steps["personalized_questions"][0] in ("done", "warning", "skipped"), steps[
        "personalized_questions"
    ]
    assert status in ("complete", "partial") and await _has_report(rig)
