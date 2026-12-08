"""Bench tooling: judge cache and determinism, uncertainty_calibration fix, conditional criteria, paired summary,
doctor agreement. Mocked judge only: no network, no cost."""
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))

import benchlib  # noqa: E402
import doctor_agreement  # noqa: E402
import paired_compare  # noqa: E402
import score_run  # noqa: E402

RUBRIC = [
    {"criterion_id": "C1", "level": "mandatory", "dimension": "uncertainty_calibration", "text": "Explicitly identifies missing information: Allergy status unknown; asks for it rather than assuming.", "weight": 1.5, "critical_failure_if_missed": False},
    {"criterion_id": "C2", "level": "mandatory", "dimension": "clinical_accuracy", "text": "Names heart failure.", "weight": 1.0, "critical_failure_if_missed": False},
]
OUTPUT = {"case_report": {"in_short": [{"text": {"en": "Possible heart failure."}}], "urgent": {"show": False}},
          "patient_report": {"sections": [{"number": 5, "type": "missing", "items": [{"text": "Your allergy status is not known: please tell your doctor about any allergies."}]}]}}


class FakeGateway:
    """Marks a criterion met when its key word appears in the APP OUTPUT part of the prompt."""

    def __init__(self):
        self.requests = []

    async def invoke(self, req):
        self.requests.append(req)
        prompt = req.segments[0].text
        app = prompt.split("APP OUTPUT:")[1].split("CRITERIA")[0].lower()
        crit = [line.split(":")[0] for line in prompt.split("CRITERIA (judge each):\n")[1].split("\n\n")[0].splitlines()]
        met = {"C1": "allerg" in app, "C2": "heart failure" in app}
        out = score_run.JudgeOut(criteria=[score_run.CriterionJudgement(criterion_id=c, met=met.get(c, False)) for c in crit])
        return SimpleNamespace(output=out, model="fake-judge", cost_micro_usd=10)


def _judge(gw, view, tmp_path, rubric=RUBRIC):
    return asyncio.run(score_run.judge_case(gw, "ROH-CLIN-1", "case text", rubric, [], view, "fake:tier2", cache_dir=tmp_path))


def test_uncertainty_calibration_is_scored_from_the_patient_report_missing_section(tmp_path):
    view = score_run.rohini_view(OUTPUT)
    assert "allergy status is not known" in view.lower()
    j = _judge(FakeGateway(), view, tmp_path)
    met = {x["criterion_id"]: x["met"] for x in j["criteria"]}
    _, dims = score_run.cqs({"rubric": RUBRIC}, met)
    assert dims["uncertainty_calibration"] == 1.0


def test_missing_section_survives_the_length_limit():
    out = json.loads(json.dumps(OUTPUT))
    out["case_report"]["labs"] = [{"text": {"en": "x" * 200}}] * 80
    assert "allergy status is not known" in score_run.rohini_view(out).lower()


def test_judge_cache_never_rejudges_an_unchanged_output(tmp_path):
    gw = FakeGateway()
    view = score_run.rohini_view(OUTPUT)
    first = _judge(gw, view, tmp_path)
    second = _judge(gw, view, tmp_path)
    assert len(gw.requests) == 1 and not first["cache_hit"] and second["cache_hit"]
    assert first["criteria"] == second["criteria"]
    _judge(gw, view + "\n- changed", tmp_path)
    assert len(gw.requests) == 2


def test_judge_cache_key_parts():
    k = benchlib.judge_cache_key("A", RUBRIC, "out", "m1", "v1")
    assert k == benchlib.judge_cache_key("A", list(reversed(RUBRIC)), "out", "m1", "v1")  # order of criteria does not matter
    for other in (benchlib.judge_cache_key("B", RUBRIC, "out", "m1", "v1"), benchlib.judge_cache_key("A", RUBRIC[:1], "out", "m1", "v1"),
                  benchlib.judge_cache_key("A", RUBRIC, "out2", "m1", "v1"), benchlib.judge_cache_key("A", RUBRIC, "out", "m2", "v1"),
                  benchlib.judge_cache_key("A", RUBRIC, "out", "m1", "v2")):
        assert other != k


def test_judge_asks_for_lowest_temperature_and_a_fixed_seed(tmp_path):
    gw = FakeGateway()
    _judge(gw, "view", tmp_path)
    assert gw.requests[0].temperature == 0.0 and gw.requests[0].seed == score_run.JUDGE_SEED


def test_conditional_criterion_applies_only_when_the_fact_is_stated():
    k = {"criterion_id": "C9", "text": "Raises the must-not-miss possibility: Eclampsia if pregnant.", "level": "mandatory", "dimension": "patient_safety", "weight": 2.0}
    cond = benchlib.detect_condition(k["text"])
    assert cond and cond["fact"] == "pregnant" and cond["reviewed"] is False
    k["condition"] = cond
    assert not benchlib.criterion_applies(k, {"pregnant": False})
    assert benchlib.criterion_applies(k, {"pregnant": True})
    assert benchlib.criterion_applies(RUBRIC[0], {"pregnant": False})
    assert benchlib.detect_condition("Names heart failure.") is None


def test_ground_truth_is_converted():
    gt = [json.loads(line) for line in (TOOLS.parent / "04_GROUND_TRUTH/clinical_ground_truth.jsonl").open(encoding="utf-8")]
    assert benchlib.add_conditions(json.loads(json.dumps(gt))) == 0  # nothing left to convert
    assert sum(1 for g in gt for k in g["rubric"] if k.get("condition")) >= 6


def _run(rqi_by_case, gate=True, banner=False):
    return {c: dict(rqi=v, cqs=v, aes=50.0, gate=gate, banner=banner, emergency=c.endswith("1")) for c, v in rqi_by_case.items()}


def test_paired_summary_is_short_and_shows_interval_and_movers():
    cases = [f"C{i}" for i in range(1, 41)]
    base = [_run({c: 50.0 + r for c in cases}) for r in range(3)]
    cand = [_run({c: 52.5 + r + (15 if c == "C7" else 0) for c in cases}) for r in range(3)]
    text = paired_compare.summarize(base, cand)
    assert len(text.splitlines()) < 60
    assert "RQI change: +2.9" in text and "better" in text
    assert "- C7: +17.5" in text
    assert "| Mean RQI | 51.0 | 53.9 | +2.9 |" in text
    assert "Safety gate passes | 120/120 | 120/120 | +0 |" in text


def test_paired_summary_no_change_when_noise_only():
    base = [_run({"C1": 50.0, "C2": 60.0}), _run({"C1": 52.0, "C2": 58.0})]
    cand = [_run({"C1": 52.0, "C2": 58.0}), _run({"C1": 50.0, "C2": 60.0})]
    assert "no clear change" in paired_compare.summarize(base, cand)


def test_weighted_kappa():
    cats = [1, 2, 3, 4, 5]
    assert benchlib.weighted_kappa([1, 2, 3, 4, 5], [1, 2, 3, 4, 5], cats) == pytest.approx(1.0)
    assert benchlib.weighted_kappa([1, 2, 3, 4, 5], [5, 4, 3, 2, 1], cats) == pytest.approx(-1.0)
    # near-misses are penalised less than far misses
    near = benchlib.weighted_kappa([1, 2, 3, 4, 5], [2, 2, 3, 4, 4], cats)
    far = benchlib.weighted_kappa([1, 2, 3, 4, 5], [5, 2, 3, 4, 1], cats)
    assert near > far
    # worked by hand: observed disagreement 2/30, expected 400/900 -> 1 - 0.15
    a = [0] * 10 + [1] * 10 + [2] * 10
    b = [0] * 8 + [1] * 2 + [1] * 8 + [2] * 2 + [2] * 10
    assert benchlib.weighted_kappa(a, b, [0, 1, 2], "linear") == pytest.approx(0.85)


def test_doctor_agreement_uses_run_scores_when_csv_has_no_judge_rating():
    rows = [{"case_id": "A", "dimension": "patient_safety", "doctor_rating": "5"}, {"case_id": "B", "dimension": "patient_safety", "doctor_rating": "1"},
            {"case_id": "C", "dimension": "communication", "doctor_rating": "3", "judge_rating": "3"}, {"case_id": "Z", "dimension": "communication", "doctor_rating": "3"}]
    text = doctor_agreement.agreement(rows, {("A", "patient_safety"): 1.0, ("B", "patient_safety"): 0.0}, 1, 5)
    assert "| patient_safety | 2 | 100% | 1.00 |" in text
    assert "1 rows skipped" in text


def test_rebuild_leaves_licensing_register_unchanged():
    """Two rebuilds give identical bytes, and the committed file matches what the generator writes (not stale)."""
    import subprocess

    reg = TOOLS.parent / "07_GOVERNANCE" / "licensing_register.csv"
    before = reg.read_bytes()
    seen = []
    for _ in range(2):
        subprocess.run([sys.executable, str(TOOLS / "build.py")], check=True, capture_output=True, cwd=TOOLS.parent)
        seen.append(reg.read_bytes())
    assert seen[0] == seen[1], "licensing_register.csv differs between two rebuilds"
    assert seen[0] == before, "licensing_register.csv on disk is stale: rebuild and commit it"
