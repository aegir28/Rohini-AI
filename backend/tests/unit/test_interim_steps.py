"""Interim Doctor steps: own time budgets with a stated fallback, order/concurrency, unchanged output shape, trace."""

import asyncio
import time
from typing import Any

import pytest

from app.orchestration.interim_doctor import (
    AssessmentModelOutput,
    InterimAssessmentArtifact,
    InterimComparisonArtifact,
    StepTrace,
)
from app.orchestration.policy import Timeouts
from app.orchestration.workflows import WorkflowRegistry
from tests.orch_support import drive, make_rig
from tests.specialist_support import relaxed_reading_policy

pytestmark = pytest.mark.anyio


async def run_with(**timeouts: int) -> Any:
    policy = relaxed_reading_policy()
    policy = policy.model_copy(
        update={"timeouts": Timeouts.model_validate({**policy.timeouts.model_dump(), **timeouts})}
    )
    rig = await make_rig(policy=policy)
    await drive(rig)
    return rig


async def art(rig: Any, kind: str, key: str = "-") -> Any:
    return await rig.store.get_artifact(rig.run_id, kind, key)


def test_assessment_runs_beside_the_specialists_and_comparison_needs_both_inputs() -> None:
    stages = {s.id: s for s in WorkflowRegistry.from_file().get("case_analysis").stages}
    assert "specialist_fanout" not in stages["interim_assessment"].depends_on, "pass A needs no specialist"
    assert set(stages["interim_comparison"].depends_on) >= {"interim_review", "interim_assessment"}


async def test_output_shape_is_unchanged_and_each_step_has_time_and_tokens_in_the_trace() -> None:
    rig = await run_with()
    a = await art(rig, "interim_assessment")
    c = await art(rig, "interim_comparison")
    assert InterimAssessmentArtifact.model_validate(a.payload).status == "ok"
    assert InterimComparisonArtifact.model_validate(c.payload).status == "ok"
    for step in ("interim_assessment", "interim_review", "interim_comparison"):
        t = StepTrace.model_validate((await art(rig, "step_trace", step)).payload)
        assert t.status == "ok" and t.calls >= 1 and t.duration_ms >= 0 and t.tokens_in >= 0, step


async def test_a_slow_assessment_is_cut_off_and_stated_unavailable_not_dropped() -> None:
    policy = relaxed_reading_policy()
    policy = policy.model_copy(
        update={
            "timeouts": Timeouts.model_validate(
                {**policy.timeouts.model_dump(), "interim_assessment_seconds": 1}
            )
        }
    )
    rig = await make_rig(policy=policy)
    gw = rig.service._gw
    real = gw.invoke

    async def slow_assessment(request: Any) -> Any:
        if request.schema is AssessmentModelOutput:
            await asyncio.sleep(30)  # cut off by the 1 s budget, not waited out
        return await real(request)

    gw.invoke = slow_assessment  # type: ignore[method-assign]
    began = time.monotonic()
    await drive(rig)
    assert time.monotonic() - began < 20
    a = InterimAssessmentArtifact.model_validate((await art(rig, "interim_assessment")).payload)
    assert a.status == "unavailable" and a.reason_code == "assessment_stage_deadline_exceeded"
    t = StepTrace.model_validate((await art(rig, "step_trace", "interim_assessment")).payload)
    assert t.status == "unavailable" and t.calls_timed_out == 1 and t.budget_seconds == 1
    assert (await art(rig, "interim_comparison")) is not None, "the next step still ran with the fallback"
