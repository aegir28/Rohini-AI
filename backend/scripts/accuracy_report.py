"""Writes docs/accuracy.md (how accuracy is measured, the current scores, the top error types and what to fix next)
and appends a line to docs/accuracy-history.json.

    backend/.venv/bin/python backend/scripts/accuracy_report.py [--publish]

`--publish` also stores the run in the database (table eval_runs, read by the admin accuracy page) when
ADVISORAI_DATABASE_URL is set. The scores are computed with the scripted stand-in for the model: they measure the
pipeline's own correctness on synthetic cases, never medical accuracy."""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

from gold_eval import (  # noqa: E402
    MIN_ACCURACY,
    MIN_COMPLETENESS,
    MIN_FIELD_ACCURACY,
    MIN_TYPE_ACCURACY,
    gate,
    run,
)

from app.casemodel import regress  # noqa: E402

DOCS = BACKEND.parent / "docs"
FIX_NEXT = {
    "question": "Review the questions the engine asks for this case type with a doctor (rubric: specific, health related).",
    "case_type": "Add signals for this kind of case to registry/analysis_profiles.yaml.",
    "med_purpose": "Review or add the medicine in registry/medicines.yaml.",
    "med_frequency": "Check the dose-time shorthand in registry/abbreviations.yaml and backend/app/casemodel/rxparse.py.",
    "med_duration": "Check the duration shorthand (x 5/7, weeks, months) in rxparse.days_of.",
    "lab_range": "Check the lab layout in backend/app/casemodel/labparse.py or the usual range in registry/lab_ranges.yaml.",
    "lab_status": "Check the range or unit conversion (registry/units.yaml) for this test.",
    "lab_value": "Check the lab layout in backend/app/casemodel/labparse.py.",
    "lab_unit": "Add the unit spelling to registry/units.yaml and backend/app/casemodel/labs.py.",
    "count": "Compare the counts in sections.in_short with the cards (grounding.verify).",
    "symptom": "Check the symptom patterns in registry/explanations.yaml.",
    "forbidden": "Add the forbidden output to the case-type rules (registry/case_types.yaml, registry/red_flags.yaml).",
}


def sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def pct(x: float | None) -> str:
    return "-" if x is None else f"{x * 100:.2f} %"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true")
    args = ap.parse_args()
    res = run()
    regs = regress.run_all()
    res["regressions"] = {"cases": len(regs), "passed": sum(1 for r in regs if r.ok)}
    problems = gate(res, res["regressions"]["passed"] == res["regressions"]["cases"])
    o = res["overall"]
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# How accurate is SevoAI?",
        "",
        f"_Generated {now} at commit `{sha()}` by `backend/scripts/accuracy_report.py`._",
        "",
        "> **Read this first.** These numbers measure the **correctness of SevoAI's own pipeline on synthetic cases**, with a",
        "> scripted stand-in for the extraction model. They are **not** medical accuracy, and they say nothing about what a live",
        "> model reads from a real photo. No clinician has reviewed the ground truth yet; every registry item is `draft` until a",
        "> doctor approves it in the admin Clinical review area. A live run with the real model has **not** been made.",
        "",
        "> **Why a score near 100 % does not mean 98-99 % in the real world.** The gold set was written together with the code",
        "> and every failure it showed was fixed until it passed, so a high score here is a floor that guards against regressions,",
        "> not an estimate of accuracy on real reports. Real photos, real layouts and a live model will score lower. The score",
        "> becomes meaningful only as harder cases are added (de-identified real layouts, doctor-rated reports) and the live model",
        "> is run on the same documents.",
        "",
        "## How accuracy is measured",
        "",
        "* The **gold set** (`evals/gold`, regenerate with `python evals/gold/generate.py`) holds synthetic cases: Indian lab",
        "  layouts (look-alikes of the big chains and small local labs), count units (lakh/cumm, cells/cumm, x10^3/µL, Thou/mm3),",
        "  range formats, lab comments and kit-control lines, prescriptions in Indian shorthand (OD, BD, TDS, HS, x 5/7, brands,",
        "  typos), imaging and ECG reports, discharge summaries, eight kinds of case, a model that skips, misreads or invents a",
        "  result, and poor-quality or incomplete records.",
        "* Each case has an `expected.json` written from the same numbers the text was printed from, never from the code under test.",
        "* A **shown fact** is one fact the report shows (a value, a unit, a range, a status, a medicine's dose or purpose, a symptom's",
        "  wording, a count, the case type, a possible condition, a question). **Accuracy** = correct shown facts / all shown facts.",
        "  **Coverage** = facts shown / facts present in the documents. A **hallucination** is a shown fact that is not in the documents.",
        "* Code, not the model, decides status, counts, dates, durations and unit conversions (`ranges.py`, `labs.py`, `registries.py`).",
        "",
        "## Current scores",
        "",
        f"* Gold cases: **{res['cases']}**   Regression cases passing: **{res['regressions']['passed']}/{res['regressions']['cases']}**",
        f"* Shown-fact accuracy: **{pct(o['accuracy'])}**   Coverage: **{pct(o['coverage'])}**   Hallucinations: **{len(res['hallucinations'])}**",
        f"* Lab range and status accuracy: **{pct(res['lab_range_status_accuracy'])}**   Medicine purpose accuracy: **{pct(res['medicine_purpose_accuracy'])}**",
        f"* Time: {res['seconds_per_case']} s per case (code only, no model call)",
        f"* Release gate (accuracy >= {MIN_ACCURACY:.0%}, no hallucination, no failing regression, range/status and purpose >= {MIN_FIELD_ACCURACY:.0%}): "
        + ("**PASS**" if not problems else "**FAIL** - " + "; ".join(problems)),
        "",
        f"* Completeness (expected facts found plus the verified facts of the completeness map): **{pct(o['completeness'])}**   "
        f"Contradictions: **{o['contradictions']}**   Completeness-map items: {o['map_total']} ({o['map_missing']} missing)",
        f"* Gate per case type: accuracy >= {MIN_TYPE_ACCURACY:.0%} and completeness >= {MIN_COMPLETENESS:.0%} for every case type and every kind of test case",
        "",
        "### Per field",
        "",
        "| Field | Shown | Accuracy | Present | Coverage |",
        "|---|---:|---:|---:|---:|",
    ]
    for f, v in o["fields"].items():
        lines.append(f"| {f} | {v['shown']} | {pct(v['accuracy'])} | {v['present']} | {pct(v['coverage'])} |")
    lines += [
        "",
        "### Per kind of case",
        "",
        "| Case type | Cases | Accuracy | Completeness |",
        "|---|---:|---:|---:|",
    ]
    for t, v in res["by_case_type"].items():
        lines.append(f"| {t} | {v['cases']} | {pct(v['accuracy'])} | {pct(v['completeness'])} |")
    lines += [
        "",
        "### Per kind of test case",
        "",
        "| Kind | Cases | Accuracy | Completeness |",
        "|---|---:|---:|---:|",
    ]
    for t, v in res["by_kind"].items():
        lines.append(f"| {t} | {v['cases']} | {pct(v['accuracy'])} | {pct(v['completeness'])} |")
    sp = res["specialists"]
    lines += [
        "",
        "### Specialists (right specialist for the case)",
        "",
        f"{sp['cases']} gold snippets, {sp['method']}. Recall **{pct(sp['recall'])}**, precision **{pct(sp['precision'])}**, "
        f"knowledge-pack recall **{pct(sp['pack_recall'])}**. A specialist below {pct(sp['min_precision'])} precision is flagged "
        f"({len(sp['flagged'])} of {len(sp['specialties'])} now): the signal lexicons in `registry/signals.yaml` are a starter list "
        "and need a clinician's review.",
        "",
        "| Specialist | Cases | Recall | Precision | Pack recall | Flagged |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for t, v in sp["specialties"].items():
        lines.append(
            f"| {t} | {v['cases']} | {pct(v['recall'])} | {pct(v['precision'])} | {pct(v['pack_recall'])} | {'yes' if v['flagged'] else ''} |"
        )
    lines += ["", "## Top 10 error types", ""]
    if res["top_errors"]:
        lines += ["| Error | Count | What to fix |", "|---|---:|---|"]
        for code, n in res["top_errors"]:
            lines.append(
                f"| {code} | {n} | {FIX_NEXT.get(code.removeprefix('missing_'), 'Look at the failing case in the gate output.')} |"
            )
    else:
        lines.append("None: every shown fact on the gold set is correct and every present fact is shown.")
    lines += [
        "",
        "## What to fix next",
        "",
        "1. **Run the live model on the gold documents.** The gold set scores the pipeline with a scripted extraction; the largest",
        "   unknown is how well the real vision model reads photos. Export the gold documents as images and run `gold_eval.py` with the",
        "   real extraction (needs a provider key; not done yet).",
        "2. **Clinician review.** Approve the registries item by item (`/admin/clinical-review`) and rate sample reports",
        "   (`/admin/clinical-review` sample queue); doctor ratings become regression cases.",
        "3. **Grow the gold set to 200+** with real-world look-alike layouts from users' reports (de-identified) and every mistake a",
        "   doctor or user reports (`backend/scripts/feedback_to_regression.py`).",
        "4. **Hindi and Hinglish wording** of the new medicine lines has had no native-speaker medical review.",
        "",
    ]
    DOCS.mkdir(exist_ok=True)
    (DOCS / "accuracy.md").write_text("\n".join(lines), encoding="utf-8")
    hist_path = DOCS / "accuracy-history.json"
    hist = json.loads(hist_path.read_text()) if hist_path.exists() else []
    hist.append(
        {
            "at": now,
            "sha": sha(),
            "cases": res["cases"],
            "accuracy": o["accuracy"],
            "coverage": o["coverage"],
            "hallucinations": len(res["hallucinations"]),
            "fields": {f: v["accuracy"] for f, v in o["fields"].items()},
            "regressions": res["regressions"],
        }
    )
    hist_path.write_text(json.dumps(hist[-200:], indent=1) + "\n", encoding="utf-8")
    print("wrote docs/accuracy.md")
    if args.publish:
        from publish_eval import publish

        publish(res, sha())
    return 0


if __name__ == "__main__":
    sys.exit(main())
