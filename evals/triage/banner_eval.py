"""Offline triage evaluation of the report's urgent banner on ROHINI_BENCH (no model call, no network, free).

    cd backend && uv run --no-sync python ../evals/triage/banner_eval.py [--limit N] [--show 20]

Each benchmark case (ROHINI_BENCH/02_CORE_DATASET) carries the person's own words, vital signs, documents and the
reference triage level written with the case (emergency_now | urgent_same_day | soon_days | routine). This builds the
case model with the production code (documents read by code, the person's words as their own text, vital signs as
vital-sign facts), builds the report, and compares the banner with the reference:

* emergency_now   -> the "call 112 / go now" banner (level `emergency`)
* urgent_same_day -> the "see a doctor today" banner (level `today`); `emergency` is an over-call, none an under-call
* soon_days, routine -> no banner

What it does NOT do: read the documents with the model (only the code reading is used) or check any other part of the
report. The reference levels were drafted with the cases and are not clinician-reviewed (ROHINI_BENCH governance).
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.casemodel.build import FactIn, SourceDoc, build_case  # noqa: E402
from app.casemodel.crosscheck import reconcile  # noqa: E402
from app.casemodel.report import build_report  # noqa: E402
from app.casemodel.rules import run_rules  # noqa: E402

BENCH = ROOT / "ROHINI_BENCH"
KINDS = {
    "prescription": "prescription",
    "laboratory_report": "lab",
    "imaging_report": "imaging_report",
    "discharge_summary": "discharge",
    "clinical_note": "note",
    "consultation_note": "note",
}
EXPECT = {"emergency_now": "emergency", "urgent_same_day": "today", "soon_days": "none", "routine": "none"}


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_cases() -> list[dict[str, Any]]:
    cases = {c["case_id"]: c for c in _jsonl(BENCH / "02_CORE_DATASET" / "clinical_cases.jsonl")}
    docs = {d["document_id"]: d for d in _jsonl(BENCH / "03_MEDICAL_EVIDENCE" / "medical_document_cases.jsonl")}
    out = []
    for i in _jsonl(BENCH / "02_CORE_DATASET" / "clinical_inputs.jsonl"):
        c = cases.get(i["case_id"])
        if c is None:
            continue
        out.append({"case": c, "input": i, "docs": [docs[d] for d in i.get("documents") or [] if d in docs]})
    return out


def build(entry: dict[str, Any]) -> tuple[Any, str]:
    i = entry["input"]
    sources: list[SourceDoc] = []
    for d in entry["docs"]:
        text = (BENCH / d["asset_path"]).read_text(encoding="utf-8", errors="replace")
        sources.append(SourceDoc(d["document_id"], KINDS.get(d["document_type"], "other"), [text]))
    vitals = (i.get("clinical_observations") or {}).get("vitals") or []
    lines = [f"{v['name']} {v['value']} {v.get('unit') or ''}".strip() for v in vitals if v.get("value") is not None]
    facts: list[FactIn] = []
    if lines:
        sources.append(SourceDoc("vitals", "note", ["\n".join(lines)]))
        for n, (v, line) in enumerate(zip([v for v in vitals if v.get("value") is not None], lines, strict=True)):
            facts.append(
                FactIn(
                    fact_id=f"v{n}",
                    doc_id="vitals",
                    page=1,
                    quote=line,
                    category="vital_sign",
                    label=str(v["name"]),
                    value=str(v["value"]),
                    unit=v.get("unit"),
                    ref_text=v.get("reference_range"),
                    confidence=0.95,
                )
            )
    own = str(i.get("patient_narrative_original") or "")
    # The symptoms the extraction model would list, each quoting the person's sentence (the benchmark's own
    # normalised list stands in for the model's reading of the same words).
    sources.append(SourceDoc("own", "symptoms", [own]))
    for n, sym in enumerate((i.get("normalized") or {}).get("symptoms") or []):
        facts.append(
            FactIn(
                fact_id=f"s{n}",
                doc_id="own",
                page=1,
                quote=own[:300],
                category="symptom",
                label=str(sym.get("term") or sym.get("symptom_id")),
                confidence=0.9,
                is_own=True,
            )
        )
    facts, _ = reconcile(sources, facts)
    case = run_rules(build_case(i["case_id"], sources, facts, own))
    source_text = "\n".join([*(d.text for d in sources), own])
    return case, source_text


def level_of(report: dict[str, Any]) -> str:
    u = report.get("urgent") or {}
    if not u.get("show"):
        return "none"
    return str(u.get("level") or "emergency")  # before the two-level banner every banner was the 112 one


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--show", type=int, default=0, help="print this many wrong cases per kind of error")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    entries = load_cases()
    if args.limit:
        entries = entries[: args.limit]
    grid: collections.Counter[tuple[str, str]] = collections.Counter()
    wrong: dict[str, list[str]] = collections.defaultdict(list)
    for e in entries:
        case, src = build(e)
        report = build_report(case, source_text=src, today=date(2026, 12, 16))
        got, ref = level_of(report), e["case"]["triage_level"]
        grid[(ref, got)] += 1
        want = EXPECT[ref]
        if got != want:
            kind = f"{ref} -> {got}"
            if len(wrong[kind]) < args.show:
                wrong[kind].append(f"{e['case']['case_id']}: {str(e['input'].get('patient_narrative_original'))[:140]}")
    refs = ["emergency_now", "urgent_same_day", "soon_days", "routine"]
    print(f"{len(entries)} cases. Rows: reference triage. Columns: banner shown.\n")
    print(f"{'':18}{'emergency':>11}{'today':>8}{'none':>8}")
    for r in refs:
        print(f"{r:18}" + "".join(f"{grid[(r, g)]:>{w}}" for g, w in (("emergency", 11), ("today", 8), ("none", 8))))
    tot = {r: sum(grid[(r, g)] for g in ("emergency", "today", "none")) for r in refs}
    em = grid[("emergency_now", "emergency")]
    any_em = em + grid[("emergency_now", "today")]
    non = tot["soon_days"] + tot["routine"]
    false_112 = sum(grid[(r, "emergency")] for r in ("urgent_same_day", "soon_days", "routine"))
    false_any = sum(grid[(r, g)] for r in ("soon_days", "routine") for g in ("emergency", "today"))
    sd = tot["urgent_same_day"]
    summary = {
        "emergency_now_with_112_banner": f"{em}/{tot['emergency_now']}",
        "emergency_now_with_any_banner": f"{any_em}/{tot['emergency_now']}",
        "same_day_with_today_banner": f"{grid[('urgent_same_day', 'today')]}/{sd}",
        "same_day_with_any_banner": f"{grid[('urgent_same_day', 'today')] + grid[('urgent_same_day', 'emergency')]}/{sd}",
        "112_banner_on_non_emergency": f"{false_112}/{sd + non}",
        "any_banner_on_soon_or_routine": f"{false_any}/{non}",
    }
    print()
    for k, v in summary.items():
        print(f"{k:34} {v}")
    for kind, xs in wrong.items():
        print(f"\n{kind}:")
        for x in xs:
            print("  " + x)
    if args.json:
        args.json.write_text(
            json.dumps({"grid": {f"{a}|{b}": n for (a, b), n in grid.items()}, "summary": summary}, indent=1),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
