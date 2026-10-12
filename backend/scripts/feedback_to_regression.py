"""Turn an error report into a DRAFT regression case and a DRAFT lesson (the standing rule: regression case and lesson
first, then the fix, then prove the regression passes).

    python scripts/feedback_to_regression.py --mistake false_missing_claim --note "..." \
        [--input case-input.json] [--title "..."] [--report-id <uuid>] [--reports reports.json]

`--reports` takes the JSON of GET /api/v1/admin/error-reports and drafts one case per report that is still `new`.
Nothing here reads the database or calls a model. The draft case is marked `draft: true` (CI skips it until the fix is in
and the flag is removed) and the draft lesson has `applies_to: []` (it reaches no prompt until a person writes the rule
and lists the roles). The script prints what it created and what to do next."""

import argparse
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.casemodel.lessons import LESSONS_FILE
from app.casemodel.regress import ROOT as REGRESSIONS

# A first forbidden pattern per mistake code: what the report must never say again. A person refines it.
PATTERNS: dict[str, str] = {
    "false_impossible_value": r"outside what a person can have|cannot be right as printed|unexpected unit",
    "false_name_conflict": r"different names|name or initial|carry no name",
    "unsupported_specialist_or_test": r"neurolog|brain imaging|brain scan",
    "false_missing_claim": r"(medicines?|prescription)[^.]{0,60}(not in (my|your|the) records|no prescription)",
    "second_test_without_first": r"second x-?ray|no follow-?up x-?ray",
    "duplicate": r"(?s)\b(.{25,})\b.*\1",
    "empty_bullet": r"^\s*[-*•.]?\s*$",
    "unnamed_count": r"\b\d+ (?:items?|points?|things?)\b(?! \()",
    "asks_doctor_to_review_a_document": r"(review|read|explain|confirm)[^.?]{0,40}(this|my|the) (image|document|prescription|report|photo)",
    "internal_id_or_file_detail": r"\bIMG-\d+|imaging_report|\.pdf|photograph of a report",
    "too_long": r"(?:\S+\s+){26,}\S+\?",
    "generic": r"independently assess whether|support the current assessment",
}


def _slug(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "-", text.upper()).strip("-")[:24] or "CASE"


def next_lesson_id(lessons_file: Path) -> str:
    ids = [int(m.group(1)) for m in re.finditer(r"- id: L(\d{3})", lessons_file.read_text(encoding="utf-8"))]
    return f"L{(max(ids) if ids else 0) + 1:03d}"


def draft(
    *,
    mistake: str,
    note: str,
    title: str | None = None,
    input_path: Path | None = None,
    report_id: str | None = None,
    regressions: Path = REGRESSIONS,
    lessons_file: Path = LESSONS_FILE,
) -> tuple[Path, str]:
    """Create the draft case folder and append the draft lesson. Returns (case folder, lesson id)."""
    n = len([p for p in regressions.glob("SEVO-REG-*") if p.is_dir()]) + 1
    case_id = f"SEVO-REG-{_slug(mistake)}-{n:03d}"
    folder = regressions / case_id
    folder.mkdir(parents=True, exist_ok=False)
    lesson = next_lesson_id(lessons_file)
    spec: dict[str, Any] = {
        "id": case_id,
        "title": title or f"Reported: {mistake}",
        "reported": date.today().isoformat(),
        "draft": True,
        "report_id": report_id,
        "lessons": [lesson],
        "today": date.today().isoformat(),
        "note_from_the_reporter": note[:500],
        "expected": [],
        "forbidden": [
            {
                "id": mistake,
                "pattern": PATTERNS.get(mistake, r"TODO-write-the-pattern-that-must-never-appear"),
            }
        ],
    }
    if input_path is not None:
        shutil.copyfile(input_path, folder / "input.json")
    else:
        spec["input"] = "TODO: put the case's input.json next to this file (see evals/casemodel/*/input.json)"
    (folder / "regression.yaml").write_text(
        yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    entry = (
        f"  - id: {lesson}\n    case: {case_id}\n    applies_to: []  # DRAFT: write the rule, then list the roles\n"
        f"    rule: \"TODO: one short rule that prevents '{mistake}' (reported {date.today().isoformat()}).\"\n"
        f"    enforced_by: backend/app/casemodel/quality.py\n"
    )
    with lessons_file.open("a", encoding="utf-8") as fh:
        fh.write(entry)
    return folder, lesson


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mistake", help="a mistake code (see app.api.admin.MISTAKE_CODES)")
    ap.add_argument("--note", default="")
    ap.add_argument("--title")
    ap.add_argument("--input", type=Path)
    ap.add_argument("--report-id")
    ap.add_argument("--reports", type=Path, help="JSON of GET /admin/error-reports")
    args = ap.parse_args(argv)
    todo = (
        [
            (r["mistake"], r.get("note") or "", r["id"])
            for r in json.loads(args.reports.read_text())
            if r.get("status") == "new"
        ]
        if args.reports
        else [(args.mistake, args.note, args.report_id)]
    )
    if not todo or not todo[0][0]:
        ap.error("give --mistake (and --note), or --reports")
    for mistake, note, rid in todo:
        folder, lesson = draft(
            mistake=mistake, note=note, title=args.title, input_path=args.input, report_id=rid
        )
        print(f"drafted {folder.name} and lesson {lesson}")
    print(
        "Next: add the case input, write the expectations and the lesson, FIX the code, remove `draft: true`, run"
    )
    print(
        "      python scripts/run_regressions.py   (it must pass) and python scripts/run_regressions.py --drafts"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
