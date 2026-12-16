"""Production monitoring rows: numbers and fixed codes only, built from the service's own timings."""

import uuid
from typing import Any

import pytest

from app.metrics.case_metrics import banner_in, build_metrics
from tests.orch_support import drive, make_rig

pytestmark = pytest.mark.anyio
RUN = uuid.uuid4()


def test_steps_outcome_timeout_and_banner_are_built_without_any_content() -> None:
    timings = [
        (str(RUN), "interim_review", "ok", 4000),
        (str(RUN), "interim_review", "ok", 500),  # a retried stage adds up
        (str(RUN), "final_report", "timeout", 900),
        (str(uuid.uuid4()), "other_run", "ok", 99999),
    ]
    m = build_metrics(RUN, timings, "partial", None, True)
    assert m.step_ms == {"interim_review": 4500, "final_report": 900}
    assert m.outcome == "partial" and m.timed_out and m.banner_shown


def test_a_failure_code_is_kept_only_if_it_is_a_fixed_code() -> None:
    assert (
        build_metrics(RUN, [], "failed", "orchestrator_crashed", False).failure_code == "orchestrator_crashed"
    )
    assert build_metrics(RUN, [], "failed", "Patient John has chest pain", False).failure_code is None
    assert build_metrics(RUN, [], "failed", "run_deadline", False).timed_out
    assert build_metrics(RUN, [], "weird", None, False).outcome == "failed"


def test_the_banner_flag_reads_only_whether_it_is_shown() -> None:
    assert banner_in({"urgent": {"show": True, "text": {"en": "Call 112"}}})
    assert banner_in({"case_report": {"urgent": {"show": True}}})
    assert not banner_in({"urgent": {"show": False}}) and not banner_in(None)


async def test_a_finished_run_sends_one_row_to_the_hook_and_a_broken_hook_never_fails_the_run() -> None:
    rig = await make_rig()
    rows: list[Any] = []

    async def hook(row: Any) -> None:
        rows.append(row)

    rig.service.set_metrics_hook(hook)
    await drive(rig)
    assert len(rows) >= 1 and rows[0].run_id == rig.run_id
    assert rows[0].outcome in {"complete", "partial"} and rows[0].step_ms

    broken = await make_rig()

    async def boom(_row: Any) -> None:
        raise RuntimeError("database down")

    broken.service.set_metrics_hook(boom)
    await drive(broken)  # does not raise
    run = await broken.store.get_run(broken.run_id)
    assert run is not None and run.status in {"complete", "partial"}
