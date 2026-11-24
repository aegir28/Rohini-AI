"""Turn the doctor corrections of the Confirmed Case File into DRAFT regression cases (internal reading mistakes).

    python scripts/corrections_to_regression.py --corrections corrections.json

`--corrections` takes the JSON of GET /api/v1/admin/fact-corrections (an administrator exports it by hand; nothing here
reads the database or calls a model). One draft case and one draft lesson per correction, through the same
`feedback_to_regression.draft` the error reports use: the case is `draft: true` (CI skips it), the lesson has
`applies_to: []` (it reaches no prompt), and NO registry is edited here. A person writes the expectation, fixes the
reading and removes the draft flag.

The export carries no owner, case, link or run id. The `label` is what the report showed and `correction` is what a
doctor typed; both are synthetic in this phase, and a real correction must not be pasted into a public place.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from feedback_to_regression import draft

MISTAKE = "doctor_corrected_fact"
_KINDS = {"medicine", "condition", "allergy", "result", "date"}


def note_for(item: dict[str, Any]) -> str:
    return f"A doctor corrected a {item['fact_kind']}. The report showed: {item['label']!r}. They typed: {item['correction']!r}."


def valid(item: Any) -> bool:
    return (
        isinstance(item, dict)
        and item.get("fact_kind") in _KINDS
        and bool(item.get("label"))
        and bool(item.get("correction"))
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corrections", type=Path, required=True, help="JSON of GET /admin/fact-corrections")
    args = ap.parse_args(argv)
    items = [i for i in json.loads(args.corrections.read_text(encoding="utf-8")) if valid(i)]
    if not items:
        print("nothing to draft")
        return 0
    for item in items:
        folder, lesson = draft(
            mistake=MISTAKE, note=note_for(item), title=f"Doctor correction: {item['fact_kind']}"
        )
        print(f"drafted {folder.name} and lesson {lesson}")
    print(
        "Next: add the case input, write the expectation and the lesson, fix the reading, remove `draft: true`."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
