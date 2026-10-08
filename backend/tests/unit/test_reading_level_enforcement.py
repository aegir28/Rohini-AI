"""The configured reading level is enforced on the patient report (hardening gap 2).

A report that cannot meet it, even after one simplification pass, is never shipped as a normal final report: it is
marked `needs_review` (run `partial`) or the report stage fails safely (`when_unmet: fail`). The medically
faithful content is kept either way, and a rewrite that changes a fact is never accepted."""

import json

import pytest

from app.ai.types import ModelRequest
from app.orchestration.policy import OrchestrationPolicy, Reading
from app.orchestration.service import _faithful_rewrite
from app.schemas.report import PatientReport
from tests.orch_support import Rig, drive, make_rig

pytestmark = pytest.mark.anyio


def policy(max_grade: float, section: float, when_unmet: str) -> OrchestrationPolicy:
    base = OrchestrationPolicy.from_file()
    reading = Reading(max_grade=max_grade, max_section_grade=section, when_unmet=when_unmet)
    return base.model_copy(update={"reading": reading})


async def report_payload(rig: Rig, kind: str = "report") -> PatientReport | None:
    art = await rig.store.get_artifact(rig.run_id, kind)
    return PatientReport.model_validate(art.payload) if art is not None else None


async def test_a_report_that_meets_the_requirement_is_ready_and_the_stage_is_ok() -> None:
    rig = await make_rig()
    result = await drive(rig)
    report = await report_payload(rig)
    assert report is not None and report.review_status == "ready" and report.review_reasons is None
    assert result["final_report"] == "ok"


async def test_an_unmet_requirement_marks_the_report_needs_review_and_the_run_partial() -> None:
    rig = await make_rig(policy=policy(4.0, 4.0, "needs_review"))  # simplification (default fake reply) fails
    result = await drive(rig)
    report = await report_payload(rig)
    assert report is not None
    assert report.review_status == "needs_review"
    assert report.review_reasons and "reading_level_above_target" in report.review_reasons
    assert result["final_report"] == "unavailable" and result["finish"] == "partial"
    steps = await rig.store.step_statuses(rig.run_id)
    assert steps["final_report"][:2] == ("warning", "reading_level_not_met")
    # The marker is said in plain words in the disclaimer section, not only in a field.
    assert any("marked for review" in i.text for i in report.sections[11].items)


async def test_needs_review_keeps_the_medically_faithful_content_untouched() -> None:
    ready = await make_rig()
    await drive(ready)
    strict = await make_rig(policy=policy(4.0, 4.0, "needs_review"))
    await drive(strict)
    a, b = await report_payload(ready), await report_payload(strict)
    assert a is not None and b is not None

    def content(r: PatientReport) -> list[list[str]]:
        return [[i.text for i in s.items] for s in r.sections if s.number != 12]

    assert content(a) == content(b), "only the status and its note differ; no clinical text was changed"


async def test_when_unmet_fail_stops_the_report_stage_safely_and_keeps_the_draft() -> None:
    rig = await make_rig(policy=policy(4.0, 4.0, "fail"))
    result = await drive(rig)
    assert result["final_report"] == "failed" and result["finish"] == "failed"
    assert await report_payload(rig) is None, "nothing is served as a final report"
    assert await rig.service.final_report(rig.run_id) is None
    draft = await report_payload(rig, "report_draft")
    assert draft is not None and any("8.2" in i.text for s in draft.sections for i in s.items)
    steps = await rig.store.step_statuses(rig.run_id)
    assert steps["final_report"][1] == "reading_level_not_met"


async def test_a_faithful_simplification_is_accepted_and_a_changed_fact_is_not() -> None:
    def simplify_with(replacement: str):  # type: ignore[no-untyped-def]
        def respond(request: ModelRequest) -> str:
            items = json.loads(request.messages[1].content)
            return json.dumps({"items": [{"id": k, "text": replacement} for k in items]})

        return respond

    # Wrong number in the rewrite: every rewritten item is refused, the original wording stays.
    rig = await make_rig(
        policy=policy(4.0, 4.0, "needs_review"),
        responders={"SimplifiedModelOutput": simplify_with("Your sugar test number was 99.9.")},
    )
    await drive(rig)
    report = await report_payload(rig)
    assert report is not None
    text = json.dumps(report.model_dump(mode="json"))
    assert "99.9" not in text and "8.2" in text


def test_a_rewrite_may_not_add_a_number_or_a_negation() -> None:
    original = "Your HbA1c on 12 March 2026 was 8.2 %."
    assert _faithful_rewrite(original, "Your HbA1c was 8.2 % on 12 March 2026.")
    assert not _faithful_rewrite(original, "Your HbA1c was 8.2 % in March 2026.")  # the day (12) was dropped
    assert not _faithful_rewrite(original, "Your HbA1c was 11.9 %.")
    assert not _faithful_rewrite(original, "Your HbA1c was not 8.2 %.")
    assert _faithful_rewrite("This does not show a clear cause.", "This does not point to one cause.")


def test_the_policy_refuses_nonsense_reading_settings() -> None:
    for bad in (
        {"max_grade": 2.0, "max_section_grade": 10.0, "when_unmet": "needs_review"},
        {"max_grade": 8.0, "max_section_grade": 10.0, "when_unmet": "ignore"},
        {"max_grade": 8.0, "max_section_grade": 10.0},
    ):
        with pytest.raises(ValueError):
            Reading.model_validate(bad)
