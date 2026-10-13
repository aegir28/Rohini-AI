"""Stores one gold-set run in the database (table eval_runs, suite 'gold'), read by the admin accuracy page.

    ADVISORAI_EVAL_DATABASE_URL=postgresql+asyncpg://...  backend/.venv/bin/python backend/scripts/publish_eval.py

Needs the table owner's credentials (the table is closed to every API role). Holds ratios and counts only."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402


def trimmed(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "overall": result["overall"],
        "by_case_type": result["by_case_type"],
        "by_kind": result["by_kind"],
        "hallucinations": result["hallucinations"][:20],
        "lab_range_status_accuracy": result["lab_range_status_accuracy"],
        "medicine_purpose_accuracy": result["medicine_purpose_accuracy"],
        "top_errors": result["top_errors"],
        "regressions": result.get("regressions"),
        "seconds_per_case": result["seconds_per_case"],
    }


def publish(result: dict[str, Any], git_sha: str) -> None:
    url = os.environ.get("ADVISORAI_EVAL_DATABASE_URL")
    if not url:
        print("ADVISORAI_EVAL_DATABASE_URL is not set: nothing was stored")
        return
    from gold_eval import gate

    passed = not gate(
        result,
        (result.get("regressions") or {}).get("passed") == (result.get("regressions") or {}).get("cases"),
    )

    async def go() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "insert into public.eval_runs (git_sha, branch, cases, passed, scores, suite) "
                    "values (:s, :b, :c, :p, cast(:j as jsonb), 'gold')"
                ),
                {
                    "s": git_sha if git_sha != "unknown" else "0000000",
                    "b": os.environ.get("GITHUB_REF_NAME", "local"),
                    "c": result["cases"],
                    "p": passed,
                    "j": json.dumps(trimmed(result)),
                },
            )
        await engine.dispose()

    asyncio.run(go())
    print("stored the run in eval_runs")


def main() -> int:
    from gold_eval import run

    from app.casemodel import regress

    res = run()
    regs = regress.run_all()
    res["regressions"] = {"cases": len(regs), "passed": sum(1 for r in regs if r.ok)}
    sha = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
    ).stdout.strip()
    publish(res, sha or "unknown")
    return 0


if __name__ == "__main__":
    sys.exit(main())
