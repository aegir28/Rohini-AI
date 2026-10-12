"""Run the case-model evaluation: `python scripts/casemodel_eval.py [--json out.json] [--md out.md]`.

Exits 1 when a gate fails."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from app.casemodel.evaluate import markdown, run

ROOT = Path(__file__).resolve().parents[2] / "evals" / "casemodel"


async def record(result: dict[str, object], dsn: str) -> None:
    """Add one row to public.eval_runs (counts and ratios only; the table is owner-only)."""
    import asyncpg

    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    ).stdout.strip()
    branch = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, check=False
    ).stdout.strip()
    conn = await asyncpg.connect(dsn.replace("postgresql+asyncpg://", "postgresql://"))
    try:
        await conn.execute(
            "insert into public.eval_runs (git_sha, branch, cases, passed, scores)"
            " values ($1, $2, $3, $4, $5::jsonb)",
            sha[:40] or "0000000",
            branch or "unknown",
            int(result["cases"]),  # type: ignore[call-overload]
            bool(result["passed"]),
            json.dumps(result["metrics"]),
        )
    finally:
        await conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path)
    ap.add_argument("--md", type=Path)
    ap.add_argument(
        "--record", action="store_true", help="also add a row to eval_runs (needs EVAL_DATABASE_URL)"
    )
    args = ap.parse_args()
    result = run(ROOT)
    md = markdown(result)
    print(md)
    for p in result["per_case"]:
        flag = "" if not p["false_alarms"] and p["charts_ok"] else f"  <-- {p['false_alarms']} {p['notes']}"
        line = (
            f"{p['case_id']:<20} planted {p['planted']:<5} relevance {p['relevance']:<5} guard {p['guard']}"
        )
        print(line + flag)
    if args.json:
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
    if args.record:
        dsn = os.environ.get("EVAL_DATABASE_URL")
        if not dsn:
            print("--record needs EVAL_DATABASE_URL (not set); nothing was recorded", file=sys.stderr)
        else:
            asyncio.run(record(result, dsn))
            print("recorded one row in eval_runs")
    if args.md:
        args.md.write_text(md + "\n", encoding="utf-8")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
