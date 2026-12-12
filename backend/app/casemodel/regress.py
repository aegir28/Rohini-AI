"""The regression library: every bad output that was ever reported, kept as a case with what must appear and what
must never appear. Pure code, no model call. `evals/regressions/<ID>/regression.yaml` holds the case; its `input` is
`input.json` next to it, or another case's input. Run by `backend/scripts/run_regressions.py` and by CI on every pull
request: one failure blocks the merge.

A reported bad output becomes a case here FIRST, then it is fixed, then this proves it (the standing rule)."""

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from app.casemodel import brief
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report

ROOT = Path(__file__).resolve().parents[3] / "evals" / "regressions"
# Keys that hold ids, links or machine values, never words a person reads.
_HIDDEN = frozenset(
    {
        "ledger",
        "evidence_map",
        "labels",
        "evidence",
        "entity_ids",
        "id",
        "viz_id",
        "doc_id",
        "type",
        "kind",
        "schema_version",
        "key",
        "group",
        "colour",
        "level",
        "status",
        "days",
        "from",
        "rank",
        "profile",
        "default_sections",
        "case_types_raw",
    }
)
_SECTIONS = {
    "in_short": ("in_short",),
    "symptoms": ("symptoms",),
    "conditions": ("conditions", "conditions_note"),
    "prescription": ("prescription", "prescription_cards"),
    "tests": ("test_cards", "tests_glance", "tests_short"),
    "red_flags": ("red_flags",),
    "case_types": ("case_types",),
    "title": ("title_suggestion",),
    "bullets": ("bullets",),
    "cards": ("cards",),
    "alerts": ("alerts",),
    "understanding": ("understanding",),
    "next_steps": ("next_steps",),
    "questions": ("questions",),
    "notes": ("notes",),
    "urgent": ("urgent",),
}


@dataclass
class Result:
    case_id: str
    failures: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


def visible_text(node: Any, *, hidden: frozenset[str] = _HIDDEN) -> list[str]:
    """Every string of a report that a person can read."""
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [t for k, v in node.items() if k not in hidden for t in visible_text(v, hidden=hidden)]
    if isinstance(node, list):
        return [t for v in node for t in visible_text(v, hidden=hidden)]
    return []


def case_dirs(root: Path = ROOT, *, drafts: bool = False) -> list[Path]:
    """The regression cases. A `draft: true` case (made from a report by `feedback_to_regression.py`) is skipped until
    its fix is in and the flag is removed; `drafts=True` includes them."""
    dirs = sorted(p.parent for p in root.glob("*/regression.yaml"))
    return dirs if drafts else [d for d in dirs if not load(d).get("draft")]


def load(case_dir: Path) -> dict[str, Any]:
    spec: dict[str, Any] = yaml.safe_load((case_dir / "regression.yaml").read_text(encoding="utf-8"))
    return spec


def build(case_dir: Path, lang: str = "en") -> tuple[dict[str, Any], dict[str, Any]]:
    spec = load(case_dir)
    data = read_input(case_dir / spec.get("input", "input.json"))
    case, source = case_from_input(data)
    today = date.fromisoformat(str(spec.get("today") or data.get("today") or date.today().isoformat()))
    return spec, build_report(case, source_text=source, lang=lang, today=today)


def _text_of(report: dict[str, Any], where: str | None) -> str:
    if where in _SECTIONS:
        return "\n".join(visible_text([report.get(k) for k in _SECTIONS[where]])).lower()
    return "\n".join(visible_text(report)).lower()


def check(case_dir: Path) -> Result:
    spec, report = build(case_dir)
    res = Result(spec["id"])
    for want in spec.get("expected", []):
        text = _text_of(report, want.get("where"))
        needles = [n.lower() for n in want["any"]]
        hit = all(n in text for n in needles) if want.get("all_of") else any(n in text for n in needles)
        if not hit:
            res.failures.append(
                f"expected '{want['id']}': none of {want['any']} found in {want.get('where', 'report')}"
            )
    if spec.get("limits"):  # the short-report rules (brief.py) must hold for this case
        case, source = case_from_input(read_input(case_dir / spec.get("input", "input.json")))
        for code, section, detail in brief.violations(report, source, case):
            res.failures.append(f"limit '{code}' in {section} {detail}".strip())
    everything = "\n".join(visible_text(report))
    for bad in spec.get("forbidden", []):
        m = re.search(bad["pattern"], everything, re.I)
        if m:
            res.failures.append(f"forbidden '{bad['id']}': found \"{m.group(0)[:80]}\"")
    return res


def run_all(root: Path = ROOT, *, drafts: bool = False) -> list[Result]:
    return [check(d) for d in case_dirs(root, drafts=drafts)]
