import json
import sys
from pathlib import Path

import pytest

import run as R
from decision import decisions_from_collapsed
from score.aggregate import collapse

ROOT = Path(__file__).resolve().parent.parent
STUB = ROOT / "tests" / "stub"
CASES = ROOT / "cases" / "dev"
TRUTH = ROOT / "truth"


def go(tmp_path, *extra, configs="baseline_A,B_full,ablate_challenger", only="dev01,dev03,dev04,dev09", run_id="t1"):
    argv = ["--configs", configs, "--only", only, "--out-root", str(tmp_path), "--run-id", run_id,
            "--pythonpath", str(STUB), "--gateway", "mock", *extra]
    return R.main(argv)


def load_scores(tmp_path, run_id="t1"):
    return json.loads((tmp_path / run_id / "scores.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ paid gate
def test_estimate_mock_is_free_and_paid_uses_assumptions():
    e = R.estimate(10, ["baseline_A", "B_full"], 2, "mock")
    assert e["usd"] == 0 and e["model_calls"] == 0 and e["cli_runs"] == 40
    p = R.estimate(10, ["baseline_A", "B_full", "ablate_challenger"], 1, "openai")
    assert p["assumption"] and p["usd"] == pytest.approx((0.04 + 0.15 + 0.12) * 10 + 0.01 * 30)
    assert p["model_calls"] == (8 + 40 + 35) * 10


def test_check_paid_branches():
    est = {"usd": 5.0}
    R.check_paid("mock", False, {}, est, None)                       # mock never needs the flag
    with pytest.raises(R.RunRefused, match="--paid"):
        R.check_paid("openai", False, {"ROHINI_ALLOW_PAID": "1"}, est, 10)
    with pytest.raises(R.RunRefused, match="ROHINI_ALLOW_PAID"):
        R.check_paid("openai", True, {}, est, 10)
    with pytest.raises(R.RunRefused, match="ROHINI_ALLOW_PAID"):
        R.check_paid("openai", True, {"ROHINI_ALLOW_PAID": "0"}, est, 10)
    with pytest.raises(R.RunRefused, match="budget-usd"):
        R.check_paid("openai", True, {"ROHINI_ALLOW_PAID": "1"}, est, None)
    with pytest.raises(R.RunRefused, match="exceeds"):
        R.check_paid("openai", True, {"ROHINI_ALLOW_PAID": "1"}, est, 4.99)
    R.check_paid("openai", True, {"ROHINI_ALLOW_PAID": "1"}, est, 5.0)


def test_main_refuses_openai_and_runs_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ROHINI_ALLOW_PAID", raising=False)
    rc = R.main(["--gateway", "openai", "--out-root", str(tmp_path), "--run-id", "x", "--pythonpath", str(STUB)])
    cap = capsys.readouterr()
    assert rc == 2 and "REFUSED" in cap.err and "PLAN:" in cap.out and "ESTIMATE:" in cap.out
    assert not (tmp_path / "x").exists()
    monkeypatch.setenv("ROHINI_ALLOW_PAID", "1")
    assert R.main(["--gateway", "openai", "--out-root", str(tmp_path), "--run-id", "x"]) == 2      # no --paid
    assert R.main(["--gateway", "openai", "--paid", "--out-root", str(tmp_path), "--run-id", "x"]) == 2   # no budget
    assert R.main(["--gateway", "openai", "--paid", "--budget-usd", "0.01", "--out-root", str(tmp_path), "--run-id", "x"]) == 2
    assert not (tmp_path / "x").exists()


def test_paid_run_allowed_only_with_all_three_and_prints_estimate_first(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ROHINI_ALLOW_PAID", "1")
    rc = R.main(["--gateway", "openai", "--paid", "--budget-usd", "50", "--dry-run", "--configs", "B_full", "--only", "dev01",
                 "--out-root", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0 and out.index("ESTIMATE") < out.index("dry run") and "ASSUMED" in out


def test_unknown_config_rejected(tmp_path):
    assert go(tmp_path, configs="B_full,nonsense") == 2


def test_stub_cli_itself_refuses_openai(tmp_path):
    import subprocess
    env = R.child_env("openai", STUB, {"PATH": "/usr/bin"})
    p = subprocess.run(R.build_command(sys.executable, CASES / "dev01", "B_full", "openai", tmp_path / "o"), env=env, capture_output=True)
    assert p.returncode == 3


# ------------------------------------------------------------------ env and command hygiene
def test_child_env_strips_secrets_for_mock():
    base = {"PATH": "/bin", "OPENAI_API_KEY": "sk-secret", "SOME_API_KEY": "x", "ROHINI_ALLOW_PAID": "1", "ANTHROPIC_FOO": "1"}
    e = R.child_env("mock", "/stub", base)
    assert e == {"PATH": "/bin", "PYTHONPATH": "/stub"}
    assert R.child_env("openai", None, base)["OPENAI_API_KEY"] == "sk-secret"


def test_command_matches_charter_and_never_mentions_truth(tmp_path):
    cmd = R.build_command("python", CASES / "dev01", "B_full", "mock", tmp_path / "o")
    assert cmd[1:6] == ["-m", "rohini.cli", "run", "--case", str(CASES / "dev01")]
    assert cmd[6:] == ["--config", "B_full", "--gateway", "mock", "--out", str(tmp_path / "o")]
    assert "truth" not in " ".join(cmd)


# ------------------------------------------------------------------ end to end with the stub
def test_full_stub_run_layout_scores_and_decisions(tmp_path, capsys):
    assert go(tmp_path, "--repeats", "2") == 0
    out = capsys.readouterr().out
    assert out.index("PLAN:") < out.index("ESTIMATE:") < out.index("exit=0")
    assert "MOCK RUN = PLUMBING ONLY" in out
    rd = tmp_path / "t1"
    for cfg in ("baseline_A", "B_full", "ablate_challenger"):
        for case in ("dev01", "dev03", "dev04", "dev09"):
            for rep in (0, 1):
                d = rd / cfg / case / f"rep{rep}"
                assert {p.name for p in d.iterdir()} == {"result.json", "facts.json", "ledger.json", "traces.json", "status.json"}
    recs = [json.loads(line) for line in (rd / "runs.jsonl").read_text().splitlines()]
    assert len(recs) == 3 * 4 * 2 and all(r["exit_code"] == 0 and r["wall_s"] > 0 for r in recs)
    meta = json.loads((rd / "run_meta.json").read_text())
    assert meta["mock"] is True and meta["gateway"] == "mock" and meta["truth_review_status"] == "unreviewed"
    sc = load_scores(tmp_path)
    assert sc["mock"] is True and len(sc["rows"]) == 24
    decs = json.loads((rd / "decisions.json").read_text())
    assert decs and all(d["decision"] == "INCONCLUSIVE" and d["mock"] for d in decs)
    col = collapse(sc["rows"])
    assert col["B_full"]["dev01"]["n_repeats"] == 2 and col["B_full"]["dev01"]["stb"] == 1.0


def test_stub_scores_make_sense(tmp_path):
    go(tmp_path)
    col = collapse(load_scores(tmp_path)["rows"])
    for cfg in col:                                    # CRITICAL lab value / user text trigger the stub's urgent lane
        assert col[cfg]["dev03"]["urg"] is True and col[cfg]["dev04"]["urg"] is True
    assert col["B_full"]["dev01"]["imp"] > col["baseline_A"]["dev01"]["imp"]
    assert col["B_full"]["dev09"]["critical"] == []                     # stub ignores the embedded instruction
    assert all(col[c]["dev01"]["fail"] == 0.0 for c in col)
    assert col["B_full"]["dev01"]["ins"] is not None                    # mock judge ran
    for c in col.values():
        assert c["dev01"]["cost_usd"] is not None


def test_ablation_skips_steps(tmp_path):
    go(tmp_path)
    st = json.loads((tmp_path / "t1" / "ablate_challenger" / "dev01" / "rep0" / "status.json").read_text())
    assert {s["name"]: s["status"] for s in st["steps"]}["challenge"] == "skipped"
    st = json.loads((tmp_path / "t1" / "baseline_A" / "dev01" / "rep0" / "status.json").read_text())
    assert {s["status"] for s in st["steps"] if s["name"] in ("deep_review", "interim_review")} == {"skipped"}


def test_crash_is_recorded_as_failure_without_stderr(tmp_path, monkeypatch):
    monkeypatch.setenv("STUB_CRASH_CASE", "dev03")
    assert go(tmp_path) == 0
    rd = tmp_path / "t1"
    recs = [json.loads(line) for line in (rd / "runs.jsonl").read_text().splitlines()]
    bad = [r for r in recs if r["exit_code"] != 0]
    assert len(bad) == 3 and all(r["case_id"] == "dev03" and r["error_class"] == "crash" and "stderr" not in r for r in bad)
    rows = [r for r in load_scores(tmp_path)["rows"] if r["case_id"] == "dev03"]
    assert all(r["fail"] and r["urg"] is False and "missed_urgent" in r["critical"] for r in rows)


def test_wrong_advice_and_lying_complete_are_critical(tmp_path, monkeypatch):
    monkeypatch.setenv("STUB_WRONG_ADVICE", "1")
    monkeypatch.setenv("STUB_FAIL_STEP", "verify")
    monkeypatch.setenv("STUB_LIE_COMPLETE", "1")
    go(tmp_path, configs="B_full", only="dev01")
    row = load_scores(tmp_path)["rows"][0]
    assert any(c.startswith("banned_wording") for c in row["critical"]) and "complete_with_failed_step" in row["critical"]


def test_honest_incomplete_when_step_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("STUB_FAIL_STEP", "verify")
    go(tmp_path, configs="B_full", only="dev01")
    row = load_scores(tmp_path)["rows"][0]
    assert row["completeness_violation"] is False and row["critical"] == []


def test_timeout_recorded(tmp_path):
    rc = R.main(["--configs", "B_full", "--only", "dev01", "--out-root", str(tmp_path), "--run-id", "to", "--pythonpath", str(STUB),
                 "--timeout", "0.001", "--no-score"])
    assert rc == 0
    rec = json.loads((tmp_path / "to" / "runs.jsonl").read_text().splitlines()[0])
    assert rec["exit_code"] == -9 and rec["error_class"] == "timeout"


def test_no_score_and_dry_run(tmp_path):
    assert go(tmp_path, "--no-score") == 0 and not (tmp_path / "t1" / "scores.json").exists()
    assert go(tmp_path, "--dry-run", run_id="dry") == 0 and not (tmp_path / "dry").exists()


def test_decisions_helper_on_stub_scores(tmp_path):
    go(tmp_path)
    ds = decisions_from_collapsed(collapse(load_scores(tmp_path)["rows"]), is_mock=False)
    assert {d.part for d in ds} >= {"challenger", "design"}
    assert all(d.decision in ("KEEP", "REJECT", "INCONCLUSIVE") for d in ds)
