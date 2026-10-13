"""The gold set, the scorer and the release gate."""

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[3]
GOLD = BACKEND.parent / "evals" / "gold" / "cases"


@pytest.fixture(scope="module")
def gold_eval():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("gold_eval", BACKEND / "scripts" / "gold_eval.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gold_eval"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_the_gold_set_has_at_least_100_cases_with_the_required_coverage() -> None:
    cases = [
        json.loads((d / "expected.json").read_text())
        for d in sorted(GOLD.iterdir())
        if (d / "expected.json").exists()
    ]
    assert len(cases) >= 300
    kinds = {c["kind"] for c in cases}
    for needed in (
        "lab_layout",
        "diabetes",
        "pregnancy",
        "heart",
        "child",
        "skin",
        "injury",
        "discharge",
        "poor_quality",
        "missing_info",
        "unit_trap_absolute",
        "unit_trap_si",
        "range_elsewhere",
        "edge_values",
        "missing_range",
        "duplicates_controls",
        "similar_names",
        "frequency_words",
        "conflicting_dates",
        "two_patients",
        "missing_page",
        "handwritten_blurred",
        "multi_page",
        "mixed_language",
        "imaging_mri",
        "imaging_usg",
        "imaging_xray",
        "cancer_report",
        "ent",
        "eye",
        "mental_health",
    ):
        assert needed in kinds, needed
    types = {t for c in cases for t in c["case_type_any"]}
    assert {
        "infection",
        "injury",
        "long_term",
        "pregnancy",
        "heart",
        "child",
        "skin",
        "post_surgery",
    } <= types
    for c in cases:
        for key in (
            "labs",
            "medicines",
            "symptoms",
            "timeline",
            "case_type_any",
            "conditions_ok",
            "forbidden",
            "questions",
        ):
            assert key in c


def test_every_gold_case_is_synthetic_and_marked_so() -> None:
    for d in GOLD.iterdir():
        if (d / "input.json").exists():
            data = json.loads((d / "input.json").read_text())
            assert data["synthetic"] is True and "SYNTHETIC TEST FIXTURE" in data["docs"][0]["pages"][0]


def test_a_sample_of_the_gold_set_scores_cleanly(gold_eval, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    dirs = [d for d in sorted(GOLD.iterdir()) if (d / "expected.json").exists()]
    for d in dirs[:: max(len(dirs) // 14, 1)]:
        shutil.copytree(d, tmp_path / d.name)
    res = gold_eval.run(tmp_path)
    assert res["cases"] >= 10 and res["overall"]["accuracy"] >= 0.98 and res["hallucinations"] == []


def test_the_gate_blocks_each_kind_of_failure(gold_eval) -> None:  # type: ignore[no-untyped-def]
    ok = {
        "overall": {"accuracy": 0.99},
        "hallucinations": [],
        "lab_range_status_accuracy": 0.995,
        "medicine_purpose_accuracy": 1.0,
    }
    assert gold_eval.gate(ok, True) == []
    assert any("accuracy" in p for p in gold_eval.gate({**ok, "overall": {"accuracy": 0.97}}, True))
    assert any("hallucination" in p for p in gold_eval.gate({**ok, "hallucinations": ["x"]}, True))
    assert any("regression" in p for p in gold_eval.gate(ok, False))
    assert any(
        "lab_range_status" in p for p in gold_eval.gate({**ok, "lab_range_status_accuracy": 0.98}, True)
    )
    assert any(
        "medicine_purpose" in p for p in gold_eval.gate({**ok, "medicine_purpose_accuracy": 0.98}, True)
    )


def test_the_gate_fails_on_a_weak_case_type_a_low_completeness_or_a_contradiction(gold_eval) -> None:  # type: ignore[no-untyped-def]
    good = {
        "overall": {"accuracy": 0.99, "completeness": 0.99},
        "hallucinations": [],
        "contradictions": [],
        "lab_range_status_accuracy": 1.0,
        "medicine_purpose_accuracy": 1.0,
        "by_case_type": {"infection": {"accuracy": 0.99, "completeness": 0.99}},
        "by_kind": {"x": {"accuracy": 0.99, "completeness": 0.99}},
    }
    assert gold_eval.gate(good, True) == []
    weak_type = {**good, "by_case_type": {"skin": {"accuracy": 0.9, "completeness": 0.99}}}
    assert any("skin" in p for p in gold_eval.gate(weak_type, True))
    weak_comp = {**good, "overall": {"accuracy": 0.99, "completeness": 0.9}}
    assert any("completeness" in p for p in gold_eval.gate(weak_comp, True))
    contra = {**good, "contradictions": ["GOLD-1: summary_counts"]}
    assert any("contradiction" in p for p in gold_eval.gate(contra, True))
