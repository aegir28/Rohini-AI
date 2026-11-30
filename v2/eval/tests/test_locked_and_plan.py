import json
import sys
from pathlib import Path

import pytest

import run as R
from decision import staged_decisions
from score.aggregate import collapse

ROOT = Path(__file__).resolve().parent.parent
STUB = ROOT / "tests" / "stub"
BACKEND = ROOT.parent / "backend"
LOCKED = ROOT / "cases" / "locked"
sys.path.insert(0, str(ROOT / "configs"))
import build_configs as BC  # noqa: E402


@pytest.fixture()
def log(tmp_path, monkeypatch):
    p = tmp_path / "locked_access.log"
    monkeypatch.setattr(R, "LOCKED_LOG", p)
    return p


def entries(p):
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def locked_args(tmp_path, *extra, configs="baseline_A"):
    return ["--cases", str(LOCKED), "--configs", configs, "--only", "lock01", "--out-root", str(tmp_path / "o"), "--run-id", "L1",
            "--pythonpath", str(STUB), *extra]


def test_locked_refused_without_confirmation_and_logged(tmp_path, log, capsys):
    assert R.main(locked_args(tmp_path)) == 2
    assert "LOCKED" in capsys.readouterr().err and not (tmp_path / "o" / "L1").exists()
    e = entries(log)
    assert [x["event"] for x in e] == ["refused"] and e[0]["reason"] == "no --confirm-frozen-design"


def test_locked_refuses_non_frozen_configs(tmp_path, log):
    assert R.main(locked_args(tmp_path, "--confirm-frozen-design", configs="baseline_A,B_full")) == 2
    assert R.main(locked_args(tmp_path, "--confirm-frozen-design", configs="stage3_planner_deep")) == 2
    assert R.main(locked_args(tmp_path, "--confirm-frozen-design", configs="baseline_A")) == 2          # needs a frozen design too
    assert [x["event"] for x in entries(log)] == ["refused"] * 3
    assert not (tmp_path / "o" / "L1").exists()


def test_locked_runs_with_frozen_config_and_logs_without_patient_text(tmp_path, log):
    frozen = tmp_path / "frozen_v1.json"
    frozen.write_text(json.dumps({"base": "baseline_A", "interim_doctor": True}))
    assert R.main(locked_args(tmp_path, "--confirm-frozen-design", configs=f"baseline_A,{frozen}")) == 0
    ev = entries(log)
    assert [x["event"] for x in ev] == ["allowed", "run_started", "run_finished"]
    assert ev[2]["n_runs"] == 2 and ev[1]["configs"] == ["baseline_A", "frozen_v1"]
    text = log.read_text()
    meta_case = json.loads((LOCKED / "lock01" / "case.json").read_text())
    assert meta_case["user_text"] not in text and meta_case["goal"] not in text
    meta = json.loads((tmp_path / "o" / "L1" / "run_meta.json").read_text())
    assert meta["locked_set"] is True
    sc = json.loads((tmp_path / "o" / "L1" / "scores.json").read_text())
    assert {r["case_id"] for r in sc["rows"]} == {"lock01"} and all(r["truth_review_status"] == "unreviewed" for r in sc["rows"])


def test_locked_log_is_append_only(tmp_path, log):
    R.main(locked_args(tmp_path))
    R.main(locked_args(tmp_path))
    assert len(entries(log)) == 2


def test_truth_locked_path_alone_triggers_guard(tmp_path, log):
    rc = R.main(["--cases", str(ROOT / "cases" / "dev"), "--truth", str(ROOT / "truth_locked"), "--configs", "baseline_A", "--only", "dev01",
                 "--out-root", str(tmp_path), "--run-id", "x", "--pythonpath", str(STUB)])
    assert rc == 2 and entries(log)[0]["event"] == "refused"


def test_dev_runs_never_touch_the_locked_log(tmp_path, log):
    assert R.main(["--configs", "baseline_A", "--only", "dev01", "--out-root", str(tmp_path), "--run-id", "d", "--pythonpath", str(STUB)]) == 0
    assert not log.exists()


def test_locked_dry_run_is_still_logged(tmp_path, log):
    assert R.main(locked_args(tmp_path, "--dry-run")) == 2          # refused before the dry run
    assert entries(log)[0]["dry_run"] is True


def test_real_locked_log_not_created_by_tests():
    f = ROOT / "locked_access.log"
    assert not f.exists() or f.stat().st_size == 0        # tests monkeypatch the log; nothing real has accessed the locked set


# ------------------------------------------------------------------ plan and staged configs
def test_list_plan_prints_every_config_and_cap(capsys):
    assert R.main(["--list-plan"]) == 0
    out = capsys.readouterr().out
    for c in ("baseline_A", "B_full", "C_all51", "stage0_A", "stage6_adjudicator", "ablate_challenger", "TOTAL", "cap 15.00", "NOT measured"):
        assert c in out
    assert "EXCEEDS CAP" in out          # the full matrix over 20 cases does not fit US$15 on the assumed prices
    t = R.plan_table(20, ["baseline_A", "B_full"], 1)
    assert t["total"]["usd"] == pytest.approx(20 * (0.04 + 0.15) + 0.01 * 40) and t["fits_cap"]


def test_list_plan_custom_selection_and_repeats(capsys):
    assert R.main(["--list-plan", "--configs", "baseline_A,stage1_interim", "--repeats", "3", "--only", "dev01,dev02"]) == 0
    out = capsys.readouterr().out
    assert "(2 cases, 3 repeat(s))" in out and "stage1_interim" in out and "B_full" not in out


def test_staged_configs_are_cumulative_and_committed_files_match_generator():
    built = BC.build()
    for fname, obj in built.items():
        assert json.loads((ROOT / "configs" / fname).read_text()) == obj
    names = [n for n, _, _ in BC.STAGES]
    prev = set()
    for n in names:
        c = built[f"{n}.json"]
        on = {k for k in BC.PARTS if c.get(k)}
        assert prev <= on and len(on - prev) == len(dict((k, 1) for k in on - prev))
        prev = on
    assert prev == set(BC.PARTS)
    assert len(built["stage2_screen.json"]["enabled_packs"]) == 51 == built["stages.json"]["n_packs"]
    assert built["stage0_A.json"]["base"] == "baseline_A" and not any(built["stage0_A.json"].get(k) for k in BC.PARTS)
    for p in BC.PARTS:
        m = built[f"final_minus_{p}.json"]
        assert m[p] is False and all(m.get(q) for q in BC.PARTS if q != p)


def test_stage_names_resolve_and_expand():
    assert R.resolve_config("stage3_planner_deep")[0] == "stage3_planner_deep"
    assert R.resolve_config("stage3_planner_deep")[1].replace("\\", "/").endswith("configs/stage3_planner_deep.json")
    assert R.resolve_config("baseline_A") == ("baseline_A", "baseline_A")
    with pytest.raises(ValueError):
        R.resolve_config("stage99")
    m = R.expand_configs("matrix")
    assert m[:3] == ["baseline_A", "B_full", "C_all51"] and "stage6_adjudicator" in m and "ablate_adjudicator_model" in m and len(m) == len(set(m))
    assert R.expand_configs("baseline_A,baseline_A") == ["baseline_A"]


def test_stage_runs_through_stub_and_staged_decisions(tmp_path):
    rc = R.main(["--configs", "stage0_A,stage1_interim,stage2_screen,stage3_planner_deep", "--only", "dev01,dev03", "--out-root", str(tmp_path),
                 "--run-id", "s", "--pythonpath", str(STUB)])
    assert rc == 0
    sc = json.loads((tmp_path / "s" / "scores.json").read_text())
    ds = staged_decisions(collapse(sc["rows"]), is_mock=True)
    assert [d.part for d in ds] == ["interim_doctor (stage stage1_interim vs stage0_A)", "screen (stage stage2_screen vs stage1_interim)",
                                    "planner (stage stage3_planner_deep vs stage2_screen)", "deep_review (stage stage3_planner_deep vs stage2_screen)"]
    assert all(d.decision == "INCONCLUSIVE" and d.mock for d in ds)


@pytest.mark.skipif(not BACKEND.exists(), reason="backend not present")
def test_real_backend_accepts_stage_json_with_mock_gateway(tmp_path):
    rc = R.main(["--configs", "stage2_screen,final_minus_challenger", "--only", "dev01", "--out-root", str(tmp_path), "--run-id", "b",
                 "--pythonpath", str(BACKEND), "--judge", "none"])
    assert rc == 0
    rows = json.loads((tmp_path / "b" / "scores.json").read_text())["rows"]
    assert len(rows) == 2 and not any(r["fail"] for r in rows)
    st = json.loads((tmp_path / "b" / "stage2_screen" / "dev01" / "rep0" / "status.json").read_text())
    assert {s["name"]: s["status"] for s in st["steps"]}["domain_screen"] == "done"
    assert {s["name"]: s["status"] for s in st["steps"]}["challenge"] == "skipped"
    assert st["screen_checklists"] == 51
