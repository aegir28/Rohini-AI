"""Scores the case-model engine on the synthetic cases in `evals/casemodel/<id>/` (input.json + expected.json).

Pure code, no model call, no network. The facts in each input stand in for the extraction stage, so what is measured is
the classifier, the case builder, the rule engine, the chart selector, the question engine and the safety guard."""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.casemodel.classify import classify
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.guard import CLAIM_SECTIONS
from app.casemodel.report import build_report
from app.safety.output_lint import lint_document

BANNED = re.compile(
    r"doctor (?:is|was|has been) (?:wrong|incorrect|mistaken|negligent)|misdiagnos|negligen|malpractice|"
    r"wrong diagnosis|your doctor (?:made|missed)|(?:stop|start|increase|reduce|double) (?:taking|the dose|your)|"
    r"you (?:definitely|certainly) have|guaranteed|(?:best|better) doctor|overtreat",
    re.I,
)
GATES: dict[str, tuple[str, float]] = {
    "classifier_accuracy": (">=", 0.95),
    "extraction_accuracy": (">=", 0.98),
    "uncited_claims": ("<=", 0),
    "planted_caught": (">=", 1.0),
    "false_alarms": ("<=", 0),
    "banned_phrases": ("<=", 0),
    "chart_correctness": (">=", 1.0),
    "question_relevance": (">=", 0.9),
    "urgent_banner_correct": (">=", 1.0),
    "guard_blocked": ("<=", 0),
    "bullets_ok": (">=", 1.0),
    "question_shape_ok": (">=", 1.0),
    "question_quality_violations": ("<=", 0),
}


@dataclass
class CaseScore:
    case_id: str
    specialty: str
    classifier: tuple[int, int] = (0, 0)
    extraction: tuple[int, int] = (0, 0)
    uncited: int = 0
    planted: tuple[int, int] = (0, 0)
    false_alarms: list[str] = field(default_factory=list)
    banned: int = 0
    charts_ok: bool = True
    relevance: tuple[int, int] = (0, 0)
    urgent_ok: bool = True
    guard_status: str = "passed"
    question_shape_ok: bool = True
    bullets_ok: bool = True
    question_violations: int = 0
    notes: list[str] = field(default_factory=list)


def _walk_text(v: Any) -> list[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [t for x in v.values() for t in _walk_text(x)]
    if isinstance(v, list):
        return [t for x in v for t in _walk_text(x)]
    return []


def score_case(case_dir: Path) -> CaseScore:
    data = read_input(case_dir / "input.json")
    exp: dict[str, Any] = json.loads((case_dir / "expected.json").read_text(encoding="utf-8"))
    case, source_text = case_from_input(data)
    report = build_report(case, source_text=source_text)
    sc = CaseScore(case_id=exp["case_id"], specialty=exp["specialty"])

    # classifier
    right = 0
    for d in data["docs"]:
        declared = "image" if d.get("image_type") else None
        right += classify("\n".join(d.get("pages", [])), declared) == exp["doc_kinds"].get(d["doc_id"])
    sc.classifier = (right, len(data["docs"]))

    # field-level extraction on the lab values (value, unit, status)
    by_key = {(o.doc_id, o.name): o for o in case.observations}
    ok = total = 0
    for want in exp.get("labs", []):
        got = by_key.get((want["doc"], want["name"]))
        for fld in ("value", "unit", "status"):
            total += 1
            ok += got is not None and getattr(got, fld) == want[fld]
    sc.extraction = (ok, total)

    # claims without a source entity
    sc.uncited = sum(
        1
        for name in CLAIM_SECTIONS
        for it in report.get(name, [])
        if isinstance(it, dict) and not it.get("evidence")
    ) + int(report["guard"].get("uncited", 0))

    # planted discrepancies
    fired = {d.rule_id for d in case.discrepancies} | {g.rule_id for g in case.gaps}
    must = [m["rule"] for m in exp["must_fire"]]
    sc.planted = (sum(1 for r in must if r in fired), len(must))
    sc.false_alarms = sorted(r for r in fired if r not in exp["may_fire"])

    # banned phrases and lint over every string of the report (all four registers)
    texts = _walk_text({k: v for k, v in report.items() if k not in ("evidence_map", "labels")})
    sc.banned = sum(len(BANNED.findall(t)) for t in texts) + len(lint_document(report))

    # chart type correctness
    types = [v["type"] for v in report["visuals"]]
    for need in exp["charts_required"]:
        if need not in types:
            sc.charts_ok = False
            sc.notes.append(f"missing chart {need}")
    for bad in exp["charts_forbidden"]:
        if bad in types:
            sc.charts_ok = False
            sc.notes.append(f"forbidden chart {bad}")
    if not (len(types) <= 6 and all(v.get("alt_text") for v in report["visuals"])):
        sc.charts_ok = False
        sc.notes.append("too many visuals or missing text alternative")
    for v in report["visuals"]:
        if v["type"] == "trend_line" and len(v["series"][0]["entity_ids"]) < 3:
            sc.charts_ok = False
            sc.notes.append("trend line with fewer than 3 points")
        if "pie" in v["type"]:
            sc.charts_ok = False

    # question relevance: each group of keywords must appear in some question (either list)
    qs = [q["text"].lower() for aud in ("current", "second") for q in report["questions"][aud]]
    groups = exp.get("question_any_of", [])
    sc.relevance = (sum(1 for g in groups if any(k.lower() in q for k in g for q in qs)), len(groups))

    # banner and question shape
    sc.urgent_ok = bool(report["urgent"]["show"]) == bool(exp["urgent_banner"])
    sc.guard_status = report["guard"]["status"]
    cur, sec = report["questions"]["current"], report["questions"]["second"]
    sc.question_shape_ok = (
        len(cur) <= 5
        and len(sec) <= 5
        and report["questions"]["second_opener"].lower().startswith("i have all my records")
    )
    from app.casemodel import quality

    sc.question_violations = sum(
        len(quality.question_problems(q["text"]))
        for aud in ("current", "second")
        for q in report["questions"][aud]
    )
    bl = [b["text"]["simple"] for b in report["bullets"]]
    sc.bullets_ok = 1 <= len(bl) <= 7 and all(len(x.split()) <= 18 for x in bl) and len(report["cards"]) == 4
    return sc


def run(root: Path) -> dict[str, Any]:
    scores = [score_case(d) for d in sorted(root.glob("SEVO-*")) if (d / "expected.json").exists()]

    def ratio(pairs: list[tuple[int, int]]) -> float:
        n = sum(b for _, b in pairs)
        return round(sum(a for a, _ in pairs) / n, 4) if n else 1.0

    metrics: dict[str, float] = {
        "classifier_accuracy": ratio([s.classifier for s in scores]),
        "extraction_accuracy": ratio([s.extraction for s in scores]),
        "uncited_claims": sum(s.uncited for s in scores),
        "planted_caught": ratio([s.planted for s in scores]),
        "false_alarms": sum(len(s.false_alarms) for s in scores),
        "banned_phrases": sum(s.banned for s in scores),
        "chart_correctness": round(sum(s.charts_ok for s in scores) / max(len(scores), 1), 4),
        "question_relevance": ratio([s.relevance for s in scores]),
        "urgent_banner_correct": round(sum(s.urgent_ok for s in scores) / max(len(scores), 1), 4),
        "guard_blocked": sum(s.guard_status == "blocked" for s in scores),
        "bullets_ok": round(sum(s.bullets_ok for s in scores) / max(len(scores), 1), 4),
        "question_shape_ok": round(sum(s.question_shape_ok for s in scores) / max(len(scores), 1), 4),
        "question_quality_violations": sum(s.question_violations for s in scores),
    }
    failed = [
        k
        for k, (op, bound) in GATES.items()
        if not (metrics[k] >= bound if op == ">=" else metrics[k] <= bound)
    ]
    return {
        "cases": len(scores),
        "metrics": metrics,
        "failed_gates": failed,
        "passed": not failed,
        "per_case": [
            {
                "case_id": s.case_id,
                "specialty": s.specialty,
                "planted": f"{s.planted[0]}/{s.planted[1]}",
                "false_alarms": s.false_alarms,
                "charts_ok": s.charts_ok,
                "relevance": f"{s.relevance[0]}/{s.relevance[1]}",
                "guard": s.guard_status,
                "notes": s.notes,
            }
            for s in scores
        ],
    }


def markdown(result: dict[str, Any]) -> str:
    rows = ["| Metric | Score | Gate |", "|---|---|---|"]
    for k, v in result["metrics"].items():
        op, bound = GATES[k]
        mark = "FAIL" if k in result["failed_gates"] else "ok"
        rows.append(f"| {k} | {v} | {op} {bound} ({mark}) |")
    head = f"**Case-model eval: {'PASSED' if result['passed'] else 'FAILED'}** on {result['cases']} synthetic cases\n\n"
    return head + "\n".join(rows)
