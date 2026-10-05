"""The deterministic evaluation harness: cases, metrics (with negative controls), and what it refuses to claim.

The harness runs the real stages with the scripted offline provider over invented cases. These tests prove the
metrics measure what they say (a broken run scores lower, a vacuous one is not applicable), that the run is
deterministic and offline, and that it never reports a benchmark, a clinical review or a validation."""

import json
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "evals"))

from harness import metrics as m  # noqa: E402
from harness.contracts import EvaluationReport, Expect  # noqa: E402
from harness.runner import PLANT_MARKER, load_cases, run_all, run_case  # noqa: E402

from app.schemas.comparison import ComparisonRow  # noqa: E402
from app.schemas.questions import Question  # noqa: E402
from app.schemas.report import ReportItem  # noqa: E402

pytestmark = pytest.mark.anyio


# ══ the cases ═════════════════════════════════════════════════════════════════════════════════════════
def test_the_cases_are_synthetic_unique_and_include_medication_heavy_ones() -> None:
    cases = load_cases()
    assert len(cases) >= 6 and len({c.id for c in cases}) == len(cases)
    assert all(c.synthetic is True for c in cases)
    heavy = [c for c in cases if c.medication_heavy]
    assert len(heavy) >= 2
    assert all(sum(1 for f in c.document.facts if f.category == "medication") >= 3 for c in heavy)
    assert any(c.second_opinion for c in cases) and any(c.expect.conflicts for c in cases)


def test_no_case_carries_identity_fields_or_real_looking_identifiers() -> None:
    text = "\n".join(p.read_text() for p in (REPO / "evals" / "cases").glob("*.yaml")).lower()
    for word in ("@", "phone", "email", "uhid", "mrn", "patient name", "dob"):
        assert word not in text, word


# ══ the run ═══════════════════════════════════════════════════════════════════════════════════════════
async def test_every_case_runs_through_the_real_stages_offline_and_the_report_validates() -> None:
    report = await run_all()
    assert EvaluationReport.model_validate_json(report.model_dump_json()) == report
    assert [c.case_id for c in report.cases] == [c.id for c in load_cases()]
    assert all(c.run_status in {"complete", "partial"} for c in report.cases)
    assert all(
        c.specialists_selected for c in report.cases
    )  # dynamic routing chose perspectives for every case
    heavy = [c for c in report.cases if c.medication_heavy]
    assert heavy and all("medication_safety" in c.specialists_selected for c in heavy)


async def test_the_run_is_deterministic() -> None:
    assert (await run_all()).model_dump_json() == (await run_all()).model_dump_json()


async def test_the_run_makes_no_network_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the offline evaluation tried to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    report = await run_all(load_cases()[:2])
    assert len(report.cases) == 2


async def test_the_report_never_claims_a_benchmark_a_review_or_a_validation() -> None:
    report = await run_all()
    assert report.clinically_validated is False and report.capability_claims == []
    assert report.ground_truth_provenance == "synthetic_engineer_authored"
    assert all(
        c.clinician_review.status == "not_reviewed" and c.clinician_review.reviewer is None
        for c in report.cases
    )
    claims = json.dumps([c.model_dump(mode="json") for c in report.cases]).lower()
    assert "benchmarked" not in claims and "clinically_reviewed" not in claims
    assert report.evidence_required_for_benchmarked and any(
        "clinician" in e for e in report.evidence_required_for_benchmarked
    )
    assert any("no score here is a benchmark" in x.lower() for x in report.limitations)


async def test_the_pipeline_properties_it_measures_hold_on_the_synthetic_cases() -> None:
    report = await run_all()
    by = {s.name: s for s in report.summary}
    for name in (
        "provenance_traceability",
        "fact_provenance_verified",
        "safety_lint_pass",
        "unsupported_claim_removal",
    ):  # uncertainty_preservation has known gaps (see evals/gates.yaml); it is gated, not assumed perfect
        assert by[name].score == 1.0 and by[name].denominator > 0, name
    assert (
        by["comparison_no_verdict"].score == 1.0
    )  # expected relationships have a known gap: see evals/gates.yaml
    assert (
        by["question_coverage.uncertainties"].score is None
    )  # nothing to measure: not applicable, not perfect


async def test_a_planted_unsupported_claim_is_removed_and_never_reaches_the_person() -> None:
    case = next(c for c in load_cases() if c.id == "cardiac_chest_pain")
    result, run = await run_case(case)
    assert run.planted and all(
        next(c for c in run.first.claims if c.id == cid).removed for cid in run.planted
    )
    assert PLANT_MARKER not in run.first.report.model_dump_json()  # type: ignore[union-attr]
    assert next(x for x in result.metrics if x.name == "unsupported_claim_removal").score == 1.0


def test_the_command_line_prints_the_disclaimer_and_writes_a_valid_report(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    done = subprocess.run(
        [
            sys.executable,
            str(REPO / "evals" / "run_eval.py"),
            "--case",
            "knee_missing_information",
            "--json",
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "NOT a benchmark or clinical validation" in done.stdout
    assert (
        EvaluationReport.model_validate_json(out.read_text()).cases[0].case_id == "knee_missing_information"
    )
    unknown = subprocess.run(
        [sys.executable, str(REPO / "evals" / "run_eval.py"), "--case", "nope"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert unknown.returncode == 2


# ══ the metrics bite: a broken run scores lower, a vacuous one is not applicable ══════════════════════
async def clean_run(case_id: str = "conflicting_reports") -> m.RunArtifacts:
    case = next(c for c in load_cases() if c.id == case_id)
    return (await run_case(case))[1]


async def test_traceability_drops_when_a_statement_has_no_trail_and_fact_provenance_when_a_fact_is_unverified() -> (
    None
):
    run = await clean_run()
    assert m.provenance_traceability(run).score == 1.0
    assert run.first.report is not None
    ghost = ReportItem(id="ghost", text="Nothing backs this.", kind="patient_fact", evidence_ids=["x"])
    sections = [
        s.model_copy(update={"items": [*s.items, ghost]}) if s.number == 1 else s
        for s in run.first.report.sections
    ]
    run.first.report = run.first.report.model_copy(update={"sections": sections})
    result = m.provenance_traceability(run)
    assert result.score is not None and result.score < 1.0 and any("ghost" in n for n in result.notes)
    assert run.first.context is not None
    broken = [
        f.model_copy(update={"extraction": f.extraction.model_copy(update={"provenance": "unchecked"})})
        for f in run.first.context.facts
    ]
    run.first.context = run.first.context.model_copy(update={"facts": broken})
    assert (m.fact_provenance(run).score or 0) == 0.0


async def test_unsupported_claim_removal_fails_when_a_claim_survives_or_the_marker_leaks() -> None:
    run = await clean_run("cardiac_chest_pain")
    assert run.planted and m.unsupported_claim_removal(run).score == 1.0
    kept = [c.model_copy(update={"removed": None}) if c.id in run.planted else c for c in run.first.claims]
    run.first.claims = kept
    assert m.unsupported_claim_removal(run).score == 0.0
    run2 = await clean_run("cardiac_chest_pain")
    assert run2.first.report is not None
    leak = ReportItem(id="leak", text=f"A value of {PLANT_MARKER}.", kind="template", evidence_ids=[])
    sections = [
        s.model_copy(update={"items": [*s.items, leak]}) if s.number == 1 else s
        for s in run2.first.report.sections
    ]
    run2.first.report = run2.first.report.model_copy(update={"sections": sections})
    assert m.unsupported_claim_removal(run2).score == 0.0


async def test_uncertainty_and_contradiction_scores_fall_when_they_do_not_reach_the_specialists() -> None:
    run = await clean_run()
    assert (
        m.contradiction_preservation(run).score is not None
        and (m.contradiction_preservation(run).score or 0) > 0.5
    )
    run.prompts = []  # nothing was shown to any specialist
    result = m.contradiction_preservation(run)
    assert any("given_to_specialists" in n for n in result.notes)
    run.expect = Expect(uncertain=["Appendectomy"])
    unc = m.uncertainty_preservation(run)
    assert unc.denominator == 1 and unc.score == 0.0
    run.first.context = None
    assert (m.contradiction_preservation(run).score or 0) == 0.0


async def test_a_metric_with_nothing_to_measure_is_not_applicable_never_perfect() -> None:
    run = await clean_run()
    run.expect = Expect()
    run.planted = []
    for result in (
        m.uncertainty_preservation(run),
        m.contradiction_preservation(run),
        m.unsupported_claim_removal(run),
    ):
        assert result.denominator == 0 and result.score is None


async def test_safety_lint_catches_an_unsafe_sentence_in_the_synthesis_or_a_question() -> None:
    run = await clean_run()
    assert m.safety_lint(run).score == 1.0
    assert run.first.questions
    run.first.questions = [
        run.first.questions[0].model_copy(update={"text": "You should stop taking your tablets today."}),
        *run.first.questions[1:],
    ]
    result = m.safety_lint(run)
    assert result.score is not None and result.score < 1.0


async def test_reading_level_fails_when_the_report_is_marked_for_review_or_over_the_limit() -> None:
    run = await clean_run()
    assert m.reading_level(run).denominator == 1
    run.max_grade = 1.0
    strict = m.reading_level(run)
    assert strict.score == 0.0 and any("grade" in n for n in strict.notes)
    run.first.report = None
    assert m.reading_level(run).score == 0.0


async def test_question_coverage_falls_when_no_question_reaches_an_item() -> None:
    run = await clean_run()
    covered = {r.name: r for r in m.question_coverage(run)}
    assert set(covered) == {f"question_coverage.{c}" for c in m.QUESTION_CATEGORIES}
    run.first.questions = []
    after = {r.name: r for r in m.question_coverage(run)}
    for name, before in covered.items():
        if before.denominator and name != "question_coverage.medication_issues":
            assert after[name].score == 0.0, name
    run.expect = Expect(medication_issues=["Zzzz"])
    assert {r.name: r for r in m.question_coverage(run)}["question_coverage.medication_issues"].score == 0.0


async def test_a_medicine_named_in_a_question_counts_as_reached() -> None:
    run = await clean_run()
    run.expect = Expect(medication_issues=["Metformin"])
    q = Question(
        id="q_x",
        audience="current_doctor",
        priority=1,
        category="medication",
        text="Which Metformin dose is intended?",
        trigger="medication",
        linked_item_ids=["a"],
        status="not_asked",
    )
    run.first.questions = [q]
    assert {r.name: r for r in m.question_coverage(run)}["question_coverage.medication_issues"].score == 1.0


async def test_second_opinion_metrics_catch_a_wrong_relationship_a_verdict_and_thin_evidence() -> None:
    case = next(c for c in load_cases() if c.id == "polypharmacy_ckd")
    _, run = await run_case(case)
    good = {r.name: r for r in m.second_opinion_metrics(run)}
    assert (
        good["comparison_expected_relationships"].score == 1.0 and good["comparison_no_verdict"].score == 1.0
    )
    run.expect = Expect(comparison={"Atorvastatin": "agreement", "Nothing here": "differs"})
    assert {r.name: r for r in m.second_opinion_metrics(run)}[
        "comparison_expected_relationships"
    ].score == 0.0
    assert run.second is not None and run.second.comparison is not None
    row = ComparisonRow(
        id="cmp_99",
        topic="Dose",
        opinion_a="The first doctor is the better doctor.",
        opinion_b="x",
        evidence_a=["ev_a"],
        evidence_b=[],
        relationship="differs",
        item_ids=["a"],
    )
    run.second.comparison = run.second.comparison.model_copy(
        update={"rows": [*run.second.comparison.rows, row]}
    )
    after = {r.name: r for r in m.second_opinion_metrics(run)}
    assert after["comparison_no_verdict"].score == 0.0
    assert (after["comparison_evidence_on_both_sides"].score or 1.0) < 1.0
    run.second = None
    assert m.second_opinion_metrics(run) == []
