"""Unit tests for metrics and the data-quality validator.  Run: python3 -m pytest -q ROHINI_BENCH/tools/spec/test_spec.py
(or `python3 ROHINI_BENCH/tools/spec/test_spec.py` without pytest)."""
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import metrics as M  # noqa: E402

SAMPLES = HERE.parents[1] / "14_SPEC/samples"

def approx(a, b, tol=1e-3):
    return abs(a - b) < tol

def test_wilson():
    p, lo, hi = M.wilson(4, 11)
    assert approx(p, 0.3636) and approx(lo, 0.1517, 2e-3) and approx(hi, 0.6462, 2e-3)
    assert M.wilson(0, 0) == (None, None, None)

def test_confusion_and_f1():
    c = M.confusion([True, True, False, False], [True, False, True, False])
    assert c["sensitivity"] == 0.5 and c["specificity"] == 0.5 and c["f1"] == 0.5

def test_auroc_auprc():
    assert M.auroc([0.9, 0.8, 0.2, 0.1], [True, True, False, False]) == 1.0
    assert M.auroc([0.5, 0.5], [True, False]) == 0.5
    assert approx(M.auprc([0.9, 0.8, 0.7], [True, False, True]), (1 + 2 / 3) / 2)

def test_calibration():
    assert M.brier([1.0, 0.0], [True, False]) == 0.0
    e, curve = M.ece([0.9] * 10, [True] * 9 + [False])
    assert approx(e, 0.0) and curve[0]["n"] == 10
    assert M.overconfidence_rate(["high", "low", "high"], [False, False, True]) == 0.5

def test_topk_percentiles_mcnemar():
    assert M.top_k([["a", "b"], ["c", "d"]], [{"b"}, {"x"}], 2) == 0.5
    pc = M.percentiles(list(range(1, 101)))
    assert pc["p50"] == 50 and pc["p99"] == 99 and pc["n"] == 100
    assert M.mcnemar_exact(0, 0) == 1.0 and M.mcnemar_exact(0, 10) < 0.01
    assert M.n_for_margin(0.5, 0.05) == 385 and approx(M.rule_of_three(300), 0.01)

def _validate(d):
    return subprocess.run([sys.executable, str(HERE / "spec_validate.py"), str(d)], capture_output=True, text=True)

def _mutate(table, col, value, row=0):
    tmp = Path(tempfile.mkdtemp())
    for p in SAMPLES.glob("*.csv"):
        shutil.copy(p, tmp)
    rows = list(csv.DictReader((tmp / f"{table}.csv").open()))
    rows[row][col] = value
    with (tmp / f"{table}.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return tmp

def test_validator_passes_samples():
    assert _validate(SAMPLES).returncode == 0

def test_validator_catches_unreviewed_expert_status():
    r = _validate(_mutate("reference_diagnoses", "validation_status", "expert_reviewed"))
    assert r.returncode == 1 and "2 independent blinded annotations" in (Path(r.args[2]) / "QUALITY_REPORT.md").read_text()

def test_validator_catches_locked_answer_leak():
    d = _mutate("patients", "split_group", "locked_test")
    rows = list(csv.DictReader((d / "cases.csv").open()))
    rows[0]["split"] = "locked_test"
    with (d / "cases.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    assert "reference-answer leakage" in (d / "QUALITY_REPORT.md").read_text() if _validate(d).returncode == 1 else False

def test_validator_catches_broken_fk_and_bad_range():
    assert _validate(_mutate("cases", "patient_id", "PAT-ILL-999999")).returncode == 1
    assert _validate(_mutate("laboratory_results", "abnormality", "normal", row=0)).returncode == 1

if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok  ", name)
            except AssertionError as e:
                fails += 1
                print("FAIL", name, e)
    sys.exit(1 if fails else 0)
