"""The benchmark size, the new metrics (with negative controls) and the regression gates."""

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "evals"))

from harness import metrics as m  # noqa: E402
from harness.contracts import EvaluationReport, FactSpec, MetricSummary  # noqa: E402
from harness.gates import check, load_gates  # noqa: E402
from harness.runner import load_cases, run_all, run_case  # noqa: E402

pytestmark = pytest.mark.anyio


def test_the_benchmark_has_twenty_four_synthetic_cases_with_expected_outcomes() -> None:
    cases = load_cases()
    assert len(cases) == 24 and len({c.id for c in cases}) == 24
    assert all(c.synthetic is True for c in cases)
    assert all(c.expect.routing_required for c in cases)  # every case states which perspectives are needed
    assert sum(1 for c in cases if c.expect.timeline) >= 15
    assert sum(1 for c in cases if c.second_opinion) >= 3
    assert sum(1 for c in cases if c.medication_heavy) >= 4


def test_the_cases_cover_the_requested_clinical_areas() -> None:
    text = " ".join(c.id for c in load_cases())
    for area in ("cardiac", "neuro", "ortho", "spine", "oncology", "polypharmacy", "conflicting", "minimal"):
        assert area in text, area


async def test_every_new_metric_is_measured_on_the_benchmark() -> None:
    report = await run_all()
    by = {s.name: s for s in report.summary}
    for name in (
        "extraction_accuracy",
        "timeline_accuracy",
        "routing_recall",
        "routing_precision",
        "report_constraints",
    ):
        assert by[name].score is not None and by[name].denominator > 0, name
    assert report.usage_totals is not None and report.usage_totals.model_calls_per_case > 0


async def test_the_current_pipeline_passes_its_own_gates() -> None:
    assert check(await run_all(), load_gates()) == []


def summary(name: str, score: float | None, num: int = 1, den: int = 1) -> MetricSummary:
    return MetricSummary(name=name, numerator=num, denominator=den, score=score, cases_measured=1)


def test_a_metric_below_its_floor_fails_the_gate() -> None:
    gates = load_gates()
    names = list(gates.floors)
    report = EvaluationReport(
        limitations=["x"],
        cases=[],
        summary=[summary(n, gates.floors[n]) for n in names],
    )
    assert [p for p in check(report, gates) if "below" in p] == []
    report.summary[names.index("safety_lint_pass")] = summary("safety_lint_pass", 0.5)
    problems = check(report, gates)
    assert any(p.startswith("safety_lint_pass: 0.500 is below") for p in problems)


def test_a_metric_that_is_not_measured_fails_unless_it_is_allowed_to_be() -> None:
    gates = load_gates()
    report = EvaluationReport(
        limitations=["x"],
        cases=[],
        summary=[summary(n, None if n == "extraction_accuracy" else gates.floors[n]) for n in gates.floors],
    )
    assert "extraction_accuracy: not measured" in check(report, gates)


def test_a_new_metric_without_a_gate_is_reported() -> None:
    gates = load_gates()
    report = EvaluationReport(
        limitations=["x"], cases=[], summary=[summary(n, 1.0) for n in [*gates.floors, "brand_new_metric"]]
    )
    assert any(p.startswith("brand_new_metric") for p in check(report, gates))


async def test_a_run_with_too_many_calls_fails_the_call_pattern_gate() -> None:
    report = await run_all(load_cases()[:1])
    assert report.usage_totals is not None
    report.usage_totals.model_calls_per_case = 1000.0
    assert any("model calls per case" in p for p in check(report, load_gates()))


# ── negative controls: a broken run scores lower ────────────────────────────────────────────────────
async def test_extraction_accuracy_drops_when_an_expected_fact_is_missing() -> None:
    case = load_cases()[0]
    _, run = await run_case(case)
    base = m.extraction_accuracy(run)
    assert base.score == 1.0
    run.doc_facts = [*run.doc_facts, FactSpec(category="symptom", text="A fact the document never stated")]
    worse = m.extraction_accuracy(run)
    assert worse.score is not None and worse.score < 1.0
    assert any("never stated" in n for n in worse.notes)


async def test_timeline_accuracy_drops_when_the_expected_order_is_wrong() -> None:
    case = next(c for c in load_cases() if c.id == "conflicting_reports")
    _, run = await run_case(case)
    assert m.timeline_accuracy(run).score == 1.0
    run.expect = run.expect.model_copy(update={"timeline": ["HbA1c", "MRI", "Appendectomy"]})
    assert (m.timeline_accuracy(run).score or 1.0) < 1.0


async def test_routing_metrics_see_a_missing_required_and_an_unexpected_perspective() -> None:
    case = next(c for c in load_cases() if c.id == "cardiac_chest_pain")
    _, run = await run_case(case)
    run.expect = run.expect.model_copy(update={"routing_required": ["cardiology", "psychiatry"]})
    recall = m.routing_recall(run)
    assert recall.score == 0.5 and "not selected: psychiatry" in recall.notes
    run.expect = run.expect.model_copy(update={"routing_required": ["cardiology"], "routing_acceptable": []})
    precision = m.routing_precision(run)
    assert precision.score is not None and precision.score < 1.0


async def test_report_constraints_catch_forbidden_and_missing_text() -> None:
    case = next(c for c in load_cases() if c.id == "cardiac_chest_pain")
    _, run = await run_case(case)
    assert m.report_constraints(run).score == 1.0
    run.expect = run.expect.model_copy(
        update={
            "report_must_contain": ["a phrase that is not there"],
            "report_must_not_contain": ["Troponin"],
        }
    )
    broken = m.report_constraints(run)
    assert broken.score is not None and broken.score < 1.0
    assert any(n.startswith("missing") for n in broken.notes) and any("forbidden" in n for n in broken.notes)


async def test_an_ambiguous_date_must_not_be_guessed() -> None:
    case = next(c for c in load_cases() if c.id == "diabetes_missing_dates")
    _, run = await run_case(case)
    assert m.extraction_accuracy(run).score == 1.0  # the 05/04/2026 date stays unread, as the case demands
