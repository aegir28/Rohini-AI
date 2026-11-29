"""Evaluation runner: cases x configs x repeats -> backend CLI -> v2/eval/out/<run_id>/...

  python run.py --configs baseline_A,B_full,ablate_challenger --repeats 1 --gateway mock --run-id r1

Calls the backend exactly as in the charter:
  python -m rohini.cli run --case <case_dir> --config <name|json> --gateway mock|openai --out <out_dir>
The hidden truth directory is never passed to the backend. The paid gateway is refused unless --paid AND env
ROHINI_ALLOW_PAID=1 AND --budget-usd are given and the estimate fits the budget. The estimate is printed first.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

NAMED = ("baseline_A", "B_full", "C_all51")
ABLATE_RE = re.compile(r"^ablate_[a-z0-9_]+$")
# ASSUMPTIONS from 04-eval-cost-plan.md section 6 (estimates, NOT measurements), USD per case, plus rough model calls per case
EST_USD = {"baseline_A": 0.04, "B_full": 0.15, "C_all51": 0.60, "ablate": 0.12, "custom": 0.15}
EST_CALLS = {"baseline_A": 8, "B_full": 40, "C_all51": 130, "ablate": 35, "custom": 40}
EST_JUDGE_USD = 0.01
PAID_ENV = "ROHINI_ALLOW_PAID"


class RunRefused(Exception):
    pass


def config_kind(name: str) -> str:
    if name in NAMED:
        return name
    if ABLATE_RE.match(name):
        return "ablate"
    if name.endswith(".json"):
        return "custom"
    raise ValueError(f"unknown config {name!r}: use baseline_A, B_full, C_all51, ablate_<part> or a .json file")


def estimate(n_cases: int, configs, repeats: int, gateway: str, judge: bool = True) -> dict:
    runs = n_cases * len(configs) * repeats
    if gateway == "mock":
        return {"cli_runs": runs, "model_calls": 0, "usd": 0.0, "basis": "mock gateway: no paid calls", "assumption": False}
    usd = sum(EST_USD[config_kind(c)] for c in configs) * n_cases * repeats + (EST_JUDGE_USD * runs if judge else 0.0)
    calls = sum(EST_CALLS[config_kind(c)] for c in configs) * n_cases * repeats
    return {"cli_runs": runs, "model_calls": calls, "usd": round(usd, 2),
            "basis": "ASSUMED per-case costs from 04-eval-cost-plan.md section 6, not measured", "assumption": True}


def check_paid(gateway: str, paid: bool, env: dict, est: dict, budget_usd):
    if gateway != "openai":
        return
    if not paid:
        raise RunRefused("refusing --gateway openai without --paid")
    if env.get(PAID_ENV) != "1":
        raise RunRefused(f"refusing --gateway openai: env {PAID_ENV}=1 is not set")
    if budget_usd is None:
        raise RunRefused("refusing --gateway openai without --budget-usd")
    if est["usd"] > budget_usd:
        raise RunRefused(f"estimate ${est['usd']:.2f} exceeds --budget-usd {budget_usd}")


def list_cases(cases_dir: Path, only=None, limit=None):
    dirs = sorted(p for p in cases_dir.iterdir() if (p / "case.json").exists())
    if only:
        dirs = [d for d in dirs if d.name in only]
    return dirs[:limit] if limit else dirs


def child_env(gateway: str, pythonpath, base=None):
    env = dict(os.environ if base is None else base)
    if pythonpath:
        env["PYTHONPATH"] = os.pathsep.join([str(pythonpath)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    if gateway == "mock":
        for k in list(env):
            if "API_KEY" in k.upper() or k.upper().startswith(("OPENAI_", "ANTHROPIC_")) or k == PAID_ENV:
                env.pop(k)
    return env


def build_command(python, case_dir, config, gateway, out_dir):
    return [python, "-m", "rohini.cli", "run", "--case", str(case_dir), "--config", config, "--gateway", gateway, "--out", str(out_dir)]


def run_one(cmd, env, timeout):
    t0 = time.monotonic()
    try:
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)
        code, err = p.returncode, p.stderr
    except subprocess.TimeoutExpired:
        code, err = -9, "timeout"
    return code, time.monotonic() - t0, err


def run_all(args, out_root: Path, echo=print):
    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    for c in configs:
        config_kind(c)
    cases_dir = Path(args.cases)
    cases = list_cases(cases_dir, set(args.only.split(",")) if args.only else None, args.max_cases)
    est = estimate(len(cases), configs, args.repeats, args.gateway, judge=args.judge != "none")
    echo(f"PLAN: {len(cases)} cases x {len(configs)} configs x {args.repeats} repeats = {est['cli_runs']} CLI runs, gateway={args.gateway}")
    echo(f"ESTIMATE: ~{est['model_calls']} model calls, ~${est['usd']:.2f} ({est['basis']})")
    check_paid(args.gateway, args.paid, os.environ, est, args.budget_usd)
    if args.dry_run:
        echo("dry run: nothing executed")
        return None
    run_id = args.run_id or datetime.now(timezone.utc).strftime("run-%Y%m%d-%H%M%S")
    run_dir = out_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    meta = {"run_id": run_id, "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "gateway": args.gateway,
            "mock": args.gateway == "mock", "configs": configs, "cases": [c.name for c in cases], "repeats": args.repeats,
            "estimate": est, "cli": "python -m rohini.cli", "truth_review_status": "unreviewed",
            "note": "mock runs prove plumbing only" if args.gateway == "mock" else "paid run"}
    (run_dir / "run_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    env = child_env(args.gateway, args.pythonpath)
    recs = []
    with (run_dir / "runs.jsonl").open("w", encoding="utf-8") as fh:
        for cfg in configs:
            for case in cases:
                for rep in range(args.repeats):
                    out_dir = run_dir / cfg / case.name / f"rep{rep}"
                    out_dir.mkdir(parents=True, exist_ok=True)
                    code, wall, err = run_one(build_command(args.python, case, cfg, args.gateway, out_dir), env, args.timeout)
                    rec = {"config": cfg, "case_id": case.name, "rep": rep, "case_dir": str(case), "out_dir": str(out_dir),
                           "exit_code": code, "wall_s": round(wall, 3)}
                    if code != 0:
                        rec["error_class"] = "timeout" if code == -9 else "crash"   # no stderr text stored (may hold patient text)
                    fh.write(json.dumps(rec) + "\n")
                    fh.flush()
                    recs.append(rec)
                    echo(f"  {cfg:22s} {case.name:8s} rep{rep} exit={code} {wall:5.1f}s")
    return run_dir, recs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", default=str(HERE / "cases" / "dev"))
    ap.add_argument("--truth", default=str(HERE / "truth"))
    ap.add_argument("--configs", default="baseline_A,B_full")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--gateway", choices=["mock", "openai"], default="mock")
    ap.add_argument("--paid", action="store_true", help="required (with env ROHINI_ALLOW_PAID=1 and --budget-usd) for --gateway openai")
    ap.add_argument("--budget-usd", type=float, default=None)
    ap.add_argument("--out-root", default=str(HERE / "out"))
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pythonpath", default=None, help="extra PYTHONPATH for the backend CLI (e.g. the backend source dir or a stub)")
    ap.add_argument("--only", default=None, help="comma list of case ids")
    ap.add_argument("--max-cases", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=600.0)
    ap.add_argument("--judge", choices=["mock", "none"], default="mock")
    ap.add_argument("--no-score", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    try:
        res = run_all(args, Path(args.out_root))
    except RunRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    if res is None or args.no_score:
        return 0
    run_dir, _ = res
    from score import MockJudge, score_run
    from score.aggregate import collapse
    from decision import decisions_from_collapsed
    judge = MockJudge() if args.judge == "mock" and args.gateway == "mock" else None
    if args.judge == "mock" and args.gateway != "mock":
        print("note: no real judge wired yet; INS/QUS/LANG not scored for paid runs (not measured)")
    scored = score_run(run_dir, args.truth, judge=judge)
    ds = decisions_from_collapsed(collapse(scored["rows"]), is_mock=scored["mock"])
    (run_dir / "decisions.json").write_text(json.dumps([d.to_dict() for d in ds], indent=1, default=str), encoding="utf-8")
    print(f"scored {len(scored['rows'])} runs -> {run_dir/'scores.json'}; {len(ds)} decisions -> {run_dir/'decisions.json'}")
    if scored["mock"]:
        print("MOCK RUN = PLUMBING ONLY. Scores are not quality results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
