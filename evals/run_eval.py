#!/usr/bin/env python3
"""Run the deterministic offline evaluation and print the metrics.

    cd backend && uv run --no-sync python ../evals/run_eval.py [--case ID] [--json PATH]

Runs the real pipeline stages with the scripted offline provider. No model, no network, no key. The numbers describe
what the pipeline guarantees; they are NOT a benchmark, a clinical review or a validation of any specialist."""

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Measure the router the way the test suite does (tests/conftest.py): every enabled specialist is planned and the router's
# own choices are scored (reviewed-by-everyone additions are excluded in harness/metrics.py). Without this the CLI
# measured the deployed `routed` plan, which trims the router's choices to five and so reported a better routing
# precision (0.98) than the gate test saw (0.956). Set SEVOAI_SPECIALIST_PLAN=routed to measure the lean plan instead.
os.environ.setdefault("SEVOAI_SPECIALIST_PLAN", "policy")
os.environ.setdefault("SPECIALIST_SIGNAL_GATE", "false")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness.gates import check, load_gates  # noqa: E402
from harness.runner import load_cases, run_all  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", help="run only this case id (repeatable)")
    parser.add_argument("--gate", action="store_true", help="exit 1 when a regression gate is violated")
    parser.add_argument("--json", help="write the evaluation_report.v1 JSON here")
    args = parser.parse_args()
    cases = [c for c in load_cases() if not args.case or c.id in args.case]
    if not cases:
        print("no such case", file=sys.stderr)
        return 2
    report = asyncio.run(run_all(cases))
    width = max(len(s.name) for s in report.summary)
    print(
        f"{len(report.cases)} synthetic case(s), scripted offline provider. NOT a benchmark or clinical validation.\n"
    )
    for s in report.summary:
        score = "n/a" if s.score is None else f"{s.score:.2f}"
        print(f"  {s.name:<{width}}  {score:>5}  ({s.numerator}/{s.denominator}, {s.cases_measured} case(s))")
    for c in report.cases:
        for m in c.metrics:
            if m.notes and m.score is not None and m.score < 1:
                print(f"\n  [{c.case_id}] {m.name}: {'; '.join(m.notes[:3])}")
    if args.json:
        Path(args.json).write_text(report.model_dump_json(indent=2) + "\n")
    if report.usage_totals is not None:
        u = report.usage_totals
        print(
            f"\n  per case: {u.model_calls_per_case:.1f} model calls, {u.tokens_per_case:.0f} tokens "
            "(scripted provider: the call pattern, not provider latency or price)"
        )
    if args.gate:
        problems = check(report, load_gates())
        for p in problems:
            print(f"  GATE: {p}", file=sys.stderr)
        if problems:
            return 1
        print("\n  regression gates: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
