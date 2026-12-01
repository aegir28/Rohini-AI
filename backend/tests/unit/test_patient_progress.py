"""The patient-safe progress feed without a database: the one stage-to-code table, the monotonic rule, the in-memory store
that mirrors the SQL function, the pure response builder and the patient report view."""

import uuid
from typing import Any

import pytest

from app.api.patient_report import build_view
from app.api.progress import build_progress
from app.core.config import Settings
from app.orchestration import patient_stages as stages
from app.orchestration.store import InMemoryOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from app.safety.patient_surface import key_leaks
from app.schemas.report import PatientReport

pytestmark = pytest.mark.anyio


def test_every_stage_of_every_workflow_is_mapped_to_a_generic_code() -> None:
    registry = WorkflowRegistry.from_file()
    unmapped = {
        f"{wf}:{stage}"
        for wf in registry.ids()
        for stage in registry.get(wf).stage_ids
        if stages.code_for_stage(stage) is None
    }
    assert not unmapped, f"add these stages to app/orchestration/patient_stages.py: {sorted(unmapped)}"
    assert {stages.code_for_stage(s) for s in stages.mapped_stages()} <= set(stages.STEP_CODES)


def test_the_codes_are_the_contract_and_name_no_internals() -> None:
    assert stages.STEP_CODES == ("received", "history", "review", "connect", "prepare", "ready")
    assert {*stages.STEP_CODES, "failed"} == stages.ALL_CODES and stages.TOTAL_STEPS == 6
    assert not [c for c in stages.ALL_CODES if key_leaks(c)]


def test_the_mapping_walks_forward_through_the_case_analysis_order() -> None:
    order = WorkflowRegistry.from_file().get("case_analysis").stage_ids
    ranks = [stages.rank(stages.code_for_stage(s) or "") for s in order]
    assert ranks[0] == 1 and ranks[-1] == 5  # received first, prepare last (ready is the run's end)
    assert min(ranks) >= 1 and max(ranks) <= 5


def test_percent_is_a_pure_function_of_the_step_never_of_time() -> None:
    assert [stages.percent(n) for n in range(7)] == [0, 17, 33, 50, 67, 83, 100]
    assert stages.percent(-3) == 0 and stages.percent(99) == 100


def test_the_monotonic_rule_matches_the_database_function() -> None:
    assert stages.accepts([], "received") and stages.accepts(["received"], "history")
    assert not stages.accepts(["received", "review"], "history")  # never back
    assert not stages.accepts(["received"], "received")  # never twice
    assert stages.accepts(["received", "history"], "prepare")  # a skipped group is not required
    assert stages.accepts(["review"], "failed")
    assert not stages.accepts(["review", "ready"], "failed") and not stages.accepts(["failed"], "ready")
    assert (
        not stages.should_emit("skipped")
        and not stages.should_emit("pending")
        and stages.should_emit("running")
    )
    assert stages.code_for_run_end("complete") == "ready" and stages.code_for_run_end("partial") == "ready"
    assert stages.code_for_run_end("failed") == "failed"


async def test_the_in_memory_store_appends_events_at_real_boundaries_only() -> None:
    store = InMemoryOrchestrationStore()
    wf = WorkflowRegistry.from_file().get("case_analysis")
    run, _ = await store.create_run(uuid.uuid4(), uuid.uuid4(), "k-progress-1", wf.id, wf.stage_ids)
    assert store.events[run] == ["received"]
    for stage, status in [
        ("intake_safety", "done"),
        ("document_text", "running"),
        ("document_text", "done"),
        ("case_structuring", "done"),
        ("specialist_collect", "done"),
        ("document_text", "done"),
        ("interim_review", "running"),
        ("case_report", "skipped"),
        ("not_a_stage", "done"),
    ]:
        if stage in wf.stage_ids:
            await store.set_step(run, stage, status)
    assert store.events[run] == ["received", "history", "review", "connect"]  # skipped adds nothing
    await store.finish_run(run, "complete", None, [])
    assert store.events[run] == ["received", "history", "review", "connect", "ready"]
    await store.finish_run(run, "failed", {"code": "x", "title": "x", "body": "x"}, [])  # a run ends once
    assert store.events[run][-1] == "ready"


async def test_a_cancelled_run_never_looks_like_progress() -> None:
    store = InMemoryOrchestrationStore()
    wf = WorkflowRegistry.from_file().get("case_analysis")
    run, _ = await store.create_run(uuid.uuid4(), uuid.uuid4(), "k-progress-2", wf.id, wf.stage_ids)
    await store.set_step(run, "fact_extraction", "running")
    for stage in wf.stage_ids:  # what a cancellation does to every remaining stage
        if stage not in ("intake_safety", "fact_extraction"):
            await store.set_step(run, stage, "skipped", note="cancelled")
    await store.finish_run(run, "failed", {"code": "run_cancelled", "title": "x", "body": "x"}, [])
    assert store.events[run] == ["received", "history", "failed"]


def _events(*codes: str) -> list[tuple[int, str, str]]:
    return [(i, c, f"2026-12-01T09:0{i}:00+00:00") for i, c in enumerate(codes, start=1)]


def test_build_progress_states() -> None:
    nothing = build_progress(None, []).model_dump(exclude_none=True)
    assert nothing == {
        "state": "not_started",
        "step": 0,
        "total_steps": 6,
        "percent_from_events": 0,
        "events": [],
    }
    mid = build_progress("running", _events("received", "history", "review")).model_dump(exclude_none=True)
    assert (mid["state"], mid["stage_code"], mid["step"], mid["percent_from_events"]) == (
        "in_progress",
        "review",
        3,
        50,
    )
    queued = build_progress("queued", []).model_dump(exclude_none=True)
    assert (queued["state"], queued["stage_code"], queued["step"]) == ("in_progress", "received", 1)
    ready = build_progress("complete", _events("received")).model_dump(
        exclude_none=True
    )  # an old run with no ready event
    assert (ready["state"], ready["stage_code"], ready["percent_from_events"]) == ("ready", "ready", 100)
    partial = build_progress("partial", _events("received", "ready")).model_dump(exclude_none=True)
    assert partial["state"] == "ready"
    failed = build_progress("failed", _events("received", "history", "failed")).model_dump(exclude_none=True)
    assert (failed["state"], failed["stage_code"], failed["step"], failed["percent_from_events"]) == (
        "failed",
        "failed",
        2,
        33,
    )
    assert set(failed) == {
        "state",
        "stage_code",
        "step",
        "total_steps",
        "percent_from_events",
        "events",
        "failure_message",
    }


def _report(**section_items: list[dict[str, Any]]) -> PatientReport:
    def item(i: str | None, text: str, kind: str = "interpretation", **extra: Any) -> dict[str, Any]:
        if kind == "template":
            return {"text": text, "kind": "template", "evidence_ids": []} | extra
        return {"id": i, "text": text, "kind": kind, "evidence_ids": [f"{i}_e"]} | extra

    sections: list[dict[str, Any]] = []
    for n in range(1, 13):
        raw = section_items.get(f"s{n}", [])
        sections.append(
            {
                "number": n,
                "type": "bullets",
                "items": [item(**r) for r in raw] or [item(None, "empty", "template")],
                **(
                    {"question_audience": "current_doctor"}
                    if n == 9
                    else {"question_audience": "second_opinion_doctor"}
                    if n == 10
                    else {}
                ),
            }
        )
    return PatientReport.model_validate(
        {
            "schema_version": "report.v2",
            "id": "rep_1",
            "case_id": "case_1",
            "run_id": "run_1",
            "generated_at": "2026-12-01T09:00:00Z",
            "sections": sections,
        }
    )


def test_the_patient_report_view_has_only_summary_and_two_question_lists() -> None:
    report = _report(
        s1=[
            {"i": "a", "text": "You mention a fever."},
            {"i": "b", "text": "Unclear dose.", "flag": "disagreement"},
            {"i": "c", "text": "Date missing.", "flag": "missing"},
            {"i": "d", "text": "The specialist agents disagreed about routing."},
        ],
        s7=[{"i": "x", "text": "Cardiology agent view."}],
        s9=[
            {"i": "q1", "text": "Is this test needed?"},
            {"i": None, "text": "none generated", "kind": "template"},
        ],
        s10=[{"i": "q2", "text": "Would you advise another test?"}],
    )
    view = build_view(report, 3).model_dump(exclude_none=True)
    assert set(view) == {
        "snapshot_id",
        "version",
        "case_id",
        "generated_at",
        "summary",
        "questions_current_doctor",
        "questions_second_opinion",
        "partial",
    }
    assert view["partial"] is False
    assert view["version"] == 3 and view["snapshot_id"] == "rep_1"
    assert [(s["text"], s.get("flag")) for s in view["summary"]] == [
        ("You mention a fever.", None),
        ("Unclear dose.", "uncertain"),
        ("Date missing.", "missing"),
    ]
    assert view["questions_current_doctor"] == [{"id": "q1", "text": "Is this test needed?"}]
    assert view["questions_second_opinion"] == [{"id": "q2", "text": "Would you advise another test?"}]
    assert "Cardiology" not in str(view)


def test_the_view_says_when_a_document_could_not_be_read_clearly() -> None:
    report = _report(s1=[{"i": "a", "text": "You mention a fever."}])
    assert build_view(report, 1).model_dump(exclude_none=True)["partial"] is False
    assert build_view(report, 1, partial=True).model_dump(exclude_none=True)["partial"] is True


def test_each_summary_line_carries_where_it_comes_from() -> None:
    report = _report(
        s1=[
            {"i": "a", "text": "You mention a fever.", "kind": "patient_fact"},
            {"i": "b", "text": "This pattern is often looked at.", "kind": "interpretation"},
            {"i": "c", "text": "A general range.", "kind": "external_evidence"},
        ]
    )
    lines = build_view(report, 1).model_dump(exclude_none=True)["summary"]
    assert [x["source"] for x in lines] == ["your_information", "interpretation", "reference"]


def test_a_failed_run_carries_the_one_fixed_message_in_the_cases_language_and_nothing_else_does() -> None:
    en = build_progress("failed", _events("received", "history", "failed")).model_dump(exclude_none=True)
    assert en["failure_message"] == (
        "We couldn't finish your report this time. Your information is saved and your report credit has "
        "been returned. You can try again."
    )
    hi = build_progress("failed", _events("received"), "hi").model_dump(exclude_none=True)
    assert hi["failure_message"].startswith("इस बार हम आपकी रिपोर्ट पूरी नहीं कर सके")
    unknown = build_progress("failed", [], "xx").model_dump(exclude_none=True)
    assert unknown["failure_message"] == en["failure_message"]  # an unknown language falls back to English
    for status in (None, "running", "queued", "complete", "partial"):
        body = build_progress(status, _events("received")).model_dump(exclude_none=True)
        assert "failure_message" not in body, status


def test_the_safety_defaults_are_untouched() -> None:
    settings = Settings(environment="test", _env_file=None)
    assert settings.payments_enabled is False
    assert settings.data_mode == "synthetic_only"
    assert settings.chat_messages_per_case == 20 and settings.max_family_members == 4
    # the 2.0 defaults (the test environment overrides them for the older suites, so read the declared defaults)
    assert Settings.model_fields["consent_required"].default is True
    assert Settings.model_fields["patient_internal_views"].default is False
