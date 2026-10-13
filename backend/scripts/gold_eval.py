"""Runs the gold set through the real code pipeline and scores it, field by field.

    backend/.venv/bin/python backend/scripts/gold_eval.py [--gate] [--out FILE] [--fail-list]

The pipeline is the production one: the two readings (code over the text, and the scripted stand-in for the model's
facts) are compared, the case model is built and rule-checked, the report is built and checked. No model call. The
scripted extraction stands in for the model, so the scores measure the pipeline's own correctness on synthetic cases:
they are NOT medical accuracy and not a measure of what a live model reads. `--gate` applies the release gate and exits 1
when it fails:

* shown-fact accuracy below 98 %, or any hallucination, or a regression case fails,
* lab range/status accuracy below 99 %, or medicine purpose accuracy below 99 %."""

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.casemodel import completeness, consistency, regress  # noqa: E402
from app.casemodel.fixture import case_and_report, read_input  # noqa: E402
from app.casemodel.goldscore import score_case, summarize  # noqa: E402
from app.casemodel.ledger import Ledger  # noqa: E402
from app.casemodel.report import build_report  # noqa: E402

GOLD = BACKEND.parent / "evals" / "gold" / "cases"
MIN_ACCURACY = 0.98
MIN_FIELD_ACCURACY = 0.99
MIN_TYPE_ACCURACY = 0.95
MIN_COMPLETENESS = 0.95


def run(cases_dir: Path = GOLD) -> dict[str, Any]:
    scores = []
    started = time.perf_counter()
    for d in sorted(p for p in cases_dir.iterdir() if (p / "expected.json").exists()):
        data = read_input(d / "input.json")
        exp = json.loads((d / "expected.json").read_text(encoding="utf-8"))
        case, source, cross = case_and_report(data)
        report = build_report(case, source_text=source, lang="en", today=date.fromisoformat(data["today"]))
        sc = score_case(exp, report)
        led = Ledger.load(report.get("ledger") or [])
        sc.contradictions = [f"{v.code}:{v.detail}" for v in consistency.contradictions(report, case, led)]
        items = completeness.build_map(report, case, led)
        sc.map_total, sc.map_missing = len(items), len(completeness.missing(items))
        scores.append(sc)
        del cross
    out = summarize(scores)
    from app.casemodel import specialist_gold

    out["specialists"] = specialist_gold.summary(specialist_gold.score())
    out["seconds"] = round(time.perf_counter() - started, 1)
    out["seconds_per_case"] = round(out["seconds"] / max(len(scores), 1), 3)
    return out


def gate(result: dict[str, Any], regressions_ok: bool) -> list[str]:
    problems = []
    acc = result["overall"]["accuracy"]
    if acc is None or acc < MIN_ACCURACY:
        problems.append(f"shown-fact accuracy {acc} is below {MIN_ACCURACY}")
    if result["hallucinations"]:
        problems.append(
            f"{len(result['hallucinations'])} hallucination(s), e.g. {result['hallucinations'][0]}"
        )
    comp = result["overall"].get("completeness", 1.0)
    if comp is None or comp < MIN_COMPLETENESS:
        problems.append(f"completeness {comp} is below {MIN_COMPLETENESS}")
    if result.get("contradictions"):
        problems.append(
            f"{len(result['contradictions'])} contradiction(s), e.g. {result['contradictions'][0]}"
        )
    for name, group in (
        ("case type", result.get("by_case_type", {})),
        ("case kind", result.get("by_kind", {})),
    ):
        for t, v in group.items():
            if v["accuracy"] is not None and v["accuracy"] < MIN_TYPE_ACCURACY:
                problems.append(f"{name} {t}: accuracy {v['accuracy']} is below {MIN_TYPE_ACCURACY}")
            if v.get("completeness") is not None and v["completeness"] < MIN_COMPLETENESS:
                problems.append(f"{name} {t}: completeness {v['completeness']} is below {MIN_COMPLETENESS}")
    if not regressions_ok:
        problems.append("a regression case fails")
    for key in ("lab_range_status_accuracy", "medicine_purpose_accuracy"):
        v = result[key]
        if v is None or v < MIN_FIELD_ACCURACY:
            problems.append(f"{key} {v} is below {MIN_FIELD_ACCURACY}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--fail-list", action="store_true")
    args = ap.parse_args()
    result = run()
    regs = regress.run_all()
    result["regressions"] = {"cases": len(regs), "passed": sum(1 for r in regs if r.ok)}
    o = result["overall"]
    print(
        f"{result['cases']} gold cases   accuracy {o['accuracy']}   completeness {o['completeness']}   "
        f"contradictions {o['contradictions']}   "
        f"hallucinations {len(result['hallucinations'])}   {result['seconds_per_case']}s/case"
    )
    for f, v in o["fields"].items():
        print(
            f"  {f:<18} shown {v['shown']:>5}  accuracy {v['accuracy']}   present {v['present']:>5}  coverage {v['coverage']}"
        )
    sp = result["specialists"]
    print(
        f"specialists: {sp['cases']} cases   recall {sp['recall']}   precision {sp['precision']}   "
        f"pack recall {sp['pack_recall']}   flagged below {sp['min_precision']}: {len(sp['flagged'])}"
    )
    print("by case type:", {t: v["accuracy"] for t, v in result["by_case_type"].items()})
    print("top errors:", result["top_errors"])
    print(f"regressions: {result['regressions']['passed']}/{result['regressions']['cases']}")
    if args.fail_list:
        for fail in result["failures"][:25]:
            print(" ", fail["case"], fail["errors"][:3])
        for h in result["hallucinations"][:15]:
            print("  HALLUCINATION", h)
    if args.out:
        args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.gate:
        problems = gate(result, result["regressions"]["passed"] == result["regressions"]["cases"])
        for p in problems:
            print("GATE FAIL:", p)
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
