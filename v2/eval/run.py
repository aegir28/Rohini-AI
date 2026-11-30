"""Evaluation runner: cases x configs x repeats -> backend CLI -> v2/eval/out/<run_id>/...

  python run.py --configs baseline_A,B_full,ablate_challenger --repeats 1 --gateway mock --run-id r1

Calls the backend exactly as in the charter:
  python -m rohini.cli run --case <case_dir> --config <name|json> --gateway mock|openai --out <out_dir>
Config labels: baseline_A, B_full, C_all51, ablate_<part>, a stage/ablation name from v2/eval/configs/ (stage0_A ...
stage6_adjudicator, final_minus_<part>), a path to a config JSON, or the shorthand "matrix". `--list-plan` prints runs,
calls and estimated cost per config and exits.
LOCKED set: only with --confirm-frozen-design AND configs that are baseline_A or frozen_*.json; every access is appended
to v2/eval/locked_access.log. The hidden truth directory is never passed to the backend.
The paid gateway is refused unless --paid AND env ROHINI_ALLOW_PAID=1 AND --budget-usd are given and the estimate fits the budget. The estimate is printed first.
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
CONFIG_DIR = HERE / "configs"
LOCKED_LOG = HERE / "locked_access.log"
HARD_CAP_USD = 15.0          # backend ledger hard cap (rohini.budget.HARD_CAP_USD); the plan is compared against it
PARTS = ["interviewer_model", "interim_doctor", "planner", "screen", "deep_review", "challenger", "adjudicator_model"]
MATRIX_PARTS = PARTS       # backend ablate_<flag> names (ablate_interviewer / ablate_adjudicator do not exist there)


class RunRefused(Exception):
    pass


def stage_index() -> dict:
    p = CONFIG_DIR / "stages.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def expand_configs(spec: str) -> list:
    out = []
    for c in [c.strip() for c in spec.split(",") if c.strip()]:
        if c == "matrix":
            out += ["baseline_A", "B_full", "C_all51"] + [x["name"] for x in stage_index().get("stages", [])] \
                + [f"ablate_{p}" for p in MATRIX_PARTS]
        else:
            out.append(c)
    seen, res = set(), []
    for c in out:
        if c not in seen:
            seen.add(c)
            res.append(c)
    return res


def resolve_config(label: str):
    """label -> (label used in out dirs and scores, argument passed to the CLI --config)."""
    if label in NAMED or ABLATE_RE.match(label):
        return label, label
    if label.endswith(".json") or "/" in label:
        p = Path(label)
        if not p.is_file():
            raise ValueError(f"config file not found: {label}")
        return p.stem, str(p.resolve())
    p = CONFIG_DIR / f"{label}.json"
    if p.is_file():
        return label, str(p.resolve())
    raise ValueError(f"unknown config {label!r}: use baseline_A, B_full, C_all51, ablate_<part>, a name in v2/eval/configs/, or a .json path")


def config_kind(name: str) -> str:
    if name in NAMED:
        return name
    if ABLATE_RE.match(name):
        return "ablate"
    resolve_config(name)
    return "custom"


def per_case_est(label: str):
    """(usd, calls) per case: doc 04 assumptions; staged values from configs/stages.json (pro-rata ASSUMPTIONS)."""
    idx = stage_index()
    for st in idx.get("stages", []):
        if st["name"] == label:
            return st["est_usd_per_case"], st["est_calls_per_case"]
    if label.startswith("final_minus_"):
        return idx.get("final_minus_est_usd_per_case", EST_USD["ablate"]), idx.get("final_minus_est_calls_per_case", EST_CALLS["ablate"])
    k = config_kind(label)
    return EST_USD[k], EST_CALLS[k]


def estimate(n_cases: int, configs, repeats: int, gateway: str, judge: bool = True) -> dict:
    runs = n_cases * len(configs) * repeats
    if gateway == "mock":
        return {"cli_runs": runs, "model_calls": 0, "usd": 0.0, "basis": "mock gateway: no paid calls", "assumption": False}
    usd = sum(per_case_est(c)[0] for c in configs) * n_cases * repeats + (EST_JUDGE_USD * runs if judge else 0.0)
    calls = sum(per_case_est(c)[1] for c in configs) * n_cases * repeats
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


def plan_table(n_cases: int, configs, repeats: int, judge: bool = True) -> dict:
    """Paid-equivalent plan (what the same matrix would cost on the paid gateway), per config and in total."""
    rows = []
    for c in configs:
        u, k = per_case_est(c)
        runs = n_cases * repeats
        rows.append({"config": c, "runs": runs, "model_calls": k * runs, "usd": round(u * runs + (EST_JUDGE_USD * runs if judge else 0), 2)})
    tot = {"runs": sum(r["runs"] for r in rows), "model_calls": sum(r["model_calls"] for r in rows), "usd": round(sum(r["usd"] for r in rows), 2)}
    return {"rows": rows, "total": tot, "cap_usd": HARD_CAP_USD, "fits_cap": tot["usd"] <= HARD_CAP_USD,
            "basis": "ASSUMED per-case costs from 04-eval-cost-plan.md section 6 (A 0.04, B 0.15, C 0.60 USD), staged values pro-rata; "
                     "judge 0.01 USD per run; NOT measurements"}


def print_plan(n_cases, configs, repeats, judge=True, echo=print):
    t = plan_table(n_cases, configs, repeats, judge)
    echo(f"PLAN ({n_cases} cases, {repeats} repeat(s)); paid-equivalent estimate, NOT measured")
    echo(f"{'config':26s} {'runs':>5s} {'model calls':>12s} {'est USD':>9s}")
    for r in t["rows"]:
        echo(f"{r['config']:26s} {r['runs']:5d} {r['model_calls']:12d} {r['usd']:9.2f}")
    echo(f"{'TOTAL':26s} {t['total']['runs']:5d} {t['total']['model_calls']:12d} {t['total']['usd']:9.2f}   cap {t['cap_usd']:.2f} -> "
         + ("fits" if t["fits_cap"] else "EXCEEDS CAP"))
    echo(t["basis"])
    return t


# ------------------------------------------------------------------ locked set guard
def is_locked_path(p) -> bool:
    parts = [x.lower() for x in Path(p).resolve().parts]
    return "locked" in parts or any(x.startswith("truth_locked") for x in parts)


def log_locked(event: str, **kw):
    """Append-only access log. Ids, counts and outcomes only: never patient text."""
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, "user": os.environ.get("USER", "?"), **kw}
    with LOCKED_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")


def is_frozen_config(label: str) -> bool:
    n = Path(label).name
    return n.startswith("frozen_") and n.endswith(".json")


def check_locked(args, configs, cases):
    """Refuse the locked set unless --confirm-frozen-design is given and every config is baseline_A or frozen_*.json."""
    base = {"run_id": args.run_id, "configs": configs, "n_cases": len(cases), "gateway": args.gateway, "dry_run": bool(args.dry_run)}
    if not args.confirm_frozen_design:
        log_locked("refused", reason="no --confirm-frozen-design", **base)
        raise RunRefused("the LOCKED set needs --confirm-frozen-design (one frozen design vs the baseline; never used to choose parts)")
    bad = [c for c in configs if c != "baseline_A" and not is_frozen_config(c)]
    if bad:
        log_locked("refused", reason="config not baseline_A or frozen_*.json", **base)
        raise RunRefused(f"the LOCKED set only runs baseline_A and frozen_*.json configs; refused: {', '.join(bad)}")
    if not any(is_frozen_config(c) for c in configs):
        log_locked("refused", reason="no frozen_*.json config", **base)
        raise RunRefused("the LOCKED set needs a frozen_*.json config (the one frozen final design)")
    log_locked("allowed", **base)


def run_all(args, out_root: Path, echo=print):
    labels_in = expand_configs(args.configs)
    resolved = [resolve_config(c) for c in labels_in]
    labels = [r[0] for r in resolved]
    cases_dir = Path(args.cases)
    cases = list_cases(cases_dir, set(args.only.split(",")) if args.only else None, args.max_cases)
    locked = is_locked_path(cases_dir) or is_locked_path(args.truth)
    if locked:
        check_locked(args, labels_in, cases)
    est = estimate(len(cases), labels, args.repeats, args.gateway, judge=args.judge != "none")
    echo(f"PLAN: {len(cases)} cases x {len(labels)} configs x {args.repeats} repeats = {est['cli_runs']} CLI runs, gateway={args.gateway}"
         + (" [LOCKED SET]" if locked else ""))
    echo(f"ESTIMATE: ~{est['model_calls']} model calls, ~${est['usd']:.2f} ({est['basis']})")
    check_paid(args.gateway, args.paid, os.environ, est, args.budget_usd)
    if args.dry_run:
        echo("dry run: nothing executed")
        return None
    run_id = args.run_id or datetime.now(timezone.utc).strftime("run-%Y%m%d-%H%M%S")
    run_dir = out_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    meta = {"run_id": run_id, "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "gateway": args.gateway,
            "mock": args.gateway == "mock", "configs": labels, "cases": [c.name for c in cases], "repeats": args.repeats,
            "estimate": est, "cli": "python -m rohini.cli", "truth_review_status": "unreviewed", "locked_set": locked,
            "note": "mock runs prove plumbing only" if args.gateway == "mock" else "paid run"}
    (run_dir / "run_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    if locked:
        log_locked("run_started", run_id=run_id, configs=labels, n_cases=len(cases), gateway=args.gateway)
    env = child_env(args.gateway, args.pythonpath)
    recs = []
    with (run_dir / "runs.jsonl").open("w", encoding="utf-8") as fh:
        for label, cli_cfg in resolved:
            for case in cases:
                for rep in range(args.repeats):
                    out_dir = run_dir / label / case.name / f"rep{rep}"
                    out_dir.mkdir(parents=True, exist_ok=True)
                    code, wall, err = run_one(build_command(args.python, case, cli_cfg, args.gateway, out_dir), env, args.timeout)
                    rec = {"config": label, "case_id": case.name, "rep": rep, "case_dir": str(case), "out_dir": str(out_dir),
                           "exit_code": code, "wall_s": round(wall, 3)}
                    if code != 0:
                        rec["error_class"] = "timeout" if code == -9 else "crash"   # no stderr text stored (may hold patient text)
                    fh.write(json.dumps(rec) + "\n")
                    fh.flush()
                    recs.append(rec)
                    echo(f"  {label:22s} {case.name:8s} rep{rep} exit={code} {wall:5.1f}s")
    if locked:
        log_locked("run_finished", run_id=run_id, n_runs=len(recs), n_failed=sum(1 for r in recs if r["exit_code"] != 0))
    return run_dir, recs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", default=str(HERE / "cases" / "dev"))
    ap.add_argument("--truth", default=None, help="default: truth/ (truth_locked/ when --cases is the locked set)")
    ap.add_argument("--configs", default="baseline_A,B_full")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--gateway", choices=["mock", "openai"], default="mock")
    ap.add_argument("--paid", action="store_true", help="required (with env ROHINI_ALLOW_PAID=1 and --budget-usd) for --gateway openai")
    ap.add_argument("--budget-usd", type=float, default=None)
    ap.add_argument("--confirm-frozen-design", action="store_true", help="required to touch the LOCKED set (see docstring)")
    ap.add_argument("--list-plan", action="store_true", help="print runs, calls and estimated cost per config, then exit")
    ap.add_argument("--out-root", default=str(HERE / "out"))
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pythonpath", default=None, help="extra PYTHONPATH for the backend CLI (e.g. the backend source dir or a stub)")
    ap.add_argument("--only", default=None, help="comma list of case ids")
    ap.add_argument("--max-cases", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=600.0)
    ap.add_argument("--judge", choices=["mock", "gateway", "none"], default="mock")
    ap.add_argument("--no-score", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if args.truth is None:
        args.truth = str(HERE / ("truth_locked" if is_locked_path(args.cases) else "truth"))
    try:
        if args.list_plan:
            spec = "matrix" if args.configs == "baseline_A,B_full" else args.configs
            labels = [resolve_config(c)[0] for c in expand_configs(spec)]
            n = len(list_cases(Path(args.cases), set(args.only.split(",")) if args.only else None, args.max_cases))
            print_plan(n, labels, args.repeats, judge=args.judge != "none")
            return 0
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
    judge = None
    if args.judge == "mock" and args.gateway == "mock":
        judge = MockJudge()
    elif args.judge == "gateway":
        from judge_gateway import make_gateway_judge
        judge = make_gateway_judge(args.gateway, paid=args.paid, budget_usd=args.budget_usd, pythonpath=args.pythonpath)
    elif args.judge == "mock":
        print("note: no real judge selected (use --judge gateway); INS/QUS/LANG not scored for paid runs (not measured)")
    scored = score_run(run_dir, args.truth, judge=judge)
    ds = decisions_from_collapsed(collapse(scored["rows"]), is_mock=scored["mock"])
    (run_dir / "decisions.json").write_text(json.dumps([d.to_dict() for d in ds], indent=1, default=str), encoding="utf-8")
    print(f"scored {len(scored['rows'])} runs -> {run_dir/'scores.json'}; {len(ds)} decisions -> {run_dir/'decisions.json'}")
    if scored["mock"]:
        print("MOCK RUN = PLUMBING ONLY. Scores are not quality results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
