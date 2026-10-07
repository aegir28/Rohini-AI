"""Server-side diagnostics for the two quality failures: a specialist rejected as `invalid_output`, and a report that
misses the reading level. They log fixed codes, ids and numbers only, never statements or report text, and they change
no behaviour (the stored results and stage outcomes are exactly what they were)."""

import json
import logging

import pytest

from app.agents.validate import Violation
from app.orchestration.report import reading_diagnostics
from app.orchestration.service import _violation_summary
from app.schemas.report import PatientReport
from tests.orch_support import Rig, drive, make_rig, specialist_json
from tests.unit.test_reading_level_enforcement import policy, report_payload

pytestmark = pytest.mark.anyio


def messages(caplog: pytest.LogCaptureFixture, start: str) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith(start)]


async def test_a_rejected_specialist_logs_the_violation_code_and_id_and_is_still_invalid_output(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bad = json.loads(specialist_json())
    bad["findings"][0]["fact_refs"] = ["f_nonexistent_9"]
    rig = await make_rig(responders={"SpecialistModelOutput:general": lambda _: json.dumps(bad)})
    with caplog.at_level(logging.INFO, logger="advisorai.orchestration"):
        await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "general_medicine")
    assert art is not None and art.payload["reason_code"] == "invalid_output"  # behaviour unchanged
    lines = messages(caplog, "specialist output rejected")
    assert len(lines) == 2  # the first answer, and the one bounded re-ask (it repeated the same bad id)
    assert "agent=general_medicine" in lines[0] and f"run={rig.run_id}" in lines[0]
    assert "attempt=1" in lines[0] and "attempt=2" in lines[1]
    assert all("unknown_fact_ref:f_nonexistent_9" in line for line in lines)
    assert bad["findings"][0]["statement"] not in "\n".join(r.getMessage() for r in caplog.records)


def test_a_ref_that_is_not_id_shaped_is_redacted_and_the_list_is_capped() -> None:
    prose = "Asha Rao has diabetes and takes Metformin 500 mg"
    summary = _violation_summary([Violation("unknown_fact_ref", prose), Violation("limitations_missing")])
    assert summary == "unknown_fact_ref:<redacted>,limitations_missing"
    assert "Asha" not in summary and "Metformin" not in summary
    many = _violation_summary([Violation("duplicate_id", f"f{i}") for i in range(25)])
    assert many.endswith("+5_more") and many.count("duplicate_id") == 20


async def test_an_unmet_reading_level_logs_which_requirement_tripped_with_numbers_only(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = await make_rig(policy=policy(4.0, 4.0, "needs_review"))
    with caplog.at_level(logging.INFO, logger="advisorai.orchestration"):
        result = await drive(rig)
    assert result["final_report"] == "unavailable"  # behaviour unchanged: same code, same stage outcome
    steps = await rig.store.step_statuses(rig.run_id)
    assert steps["final_report"][:2] == ("warning", "reading_level_not_met")
    lines = messages(caplog, "reading level not met")
    assert len(lines) == 1
    line = lines[0]
    assert (
        "reading_level_above_target" in line and "max_grade=4.0" in line and "max_section_grade=4.0" in line
    )
    assert "when_unmet=needs_review" in line and "grades=overall=" in line and "s1=" in line
    report = await report_payload(rig)
    assert report is not None
    everything = "\n".join(r.getMessage() for r in caplog.records)
    assert not [i.text for s in report.sections for i in s.items if len(i.text) > 30 and i.text in everything]
    sim = messages(caplog, "report simplification")
    assert sim and all("grade_before=" in m or "code=" in m for m in sim)


async def test_a_report_that_meets_the_requirement_logs_no_reading_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig: Rig = await make_rig()
    with caplog.at_level(logging.INFO, logger="advisorai.orchestration"):
        await drive(rig)
    assert messages(caplog, "reading level not met") == []


async def test_the_diagnostics_are_numbers_keyed_by_section_and_skip_the_disclaimer() -> None:
    rig = await make_rig()
    await drive(rig)
    report = await rig.service.final_report(rig.run_id)
    assert isinstance(report, PatientReport)
    grades = reading_diagnostics(report)
    assert "overall" in grades and "s19" not in grades
    assert all(isinstance(v, float) and v >= 0 for v in grades.values())
