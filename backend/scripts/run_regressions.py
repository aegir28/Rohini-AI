"""Run every regression case (evals/regressions). Exit code 1 when any fails. No model call, no network."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.casemodel.regress import run_all


def main() -> int:
    results = run_all(drafts="--drafts" in sys.argv)
    for r in results:
        print(("PASS " if r.ok else "FAIL ") + r.case_id)
        for line in r.failures:
            print("   -", line)
    print(f"{sum(r.ok for r in results)}/{len(results)} regression cases pass")
    return 0 if all(r.ok for r in results) and results else 1


if __name__ == "__main__":
    raise SystemExit(main())
