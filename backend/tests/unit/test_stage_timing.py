"""Every stage that runs leaves one timing line (run id, stage, outcome, milliseconds) and no clinical content."""

import logging

import pytest

from tests.orch_support import drive, make_rig
from tests.specialist_support import relaxed_reading_policy

pytestmark = pytest.mark.anyio


async def test_each_executed_stage_is_timed_with_the_run_id_and_without_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = await make_rig(policy=relaxed_reading_policy(plan="all_enabled"))
    with caplog.at_level(logging.INFO, logger="app.orchestration.service"):
        stages = await drive(rig)
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("stage_timing ")]
    timed = {line.split("stage=")[1].split()[0] for line in lines}
    ran = {k for k, v in stages.items() if v != "skipped" and k != "finish"}
    assert ran <= timed, ran - timed
    assert all(f"run={rig.run_id}" in line and "duration_ms=" in line for line in lines)
    assert {t[1] for t in rig.service.stage_timings} >= {"interim_assessment", "interim_comparison"}
    assert all(isinstance(t[3], int) and t[3] >= 0 for t in rig.service.stage_timings)
    text = " ".join(lines).lower()
    assert "metformin" not in text and "hba1c" not in text  # codes and numbers only
