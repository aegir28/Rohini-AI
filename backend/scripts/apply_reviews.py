"""Writes the doctors' decisions (admin Clinical review) back into the registry files, so they are versioned and reviewed.

    ADVISORAI_EVAL_DATABASE_URL=postgresql+asyncpg://...  backend/.venv/bin/python backend/scripts/apply_reviews.py [--dry-run]

An item the doctor approved becomes `status: approved` (and `reviewed_on`); one put back becomes `draft`. Commit the diff."""

import argparse
import asyncio
import os
import re
import sys
from datetime import date
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[2] / "registry"
FILES = {
    "medicines": "medicines.yaml",
    "lab_ranges": "lab_ranges.yaml",
    "red_flags": "red_flags.yaml",
    "case_types": "case_types.yaml",
}


def set_pack_status(path: Path, status: str) -> bool:
    """A knowledge pack carries one top-level `status:`; approving it also records the date and bumps nothing else."""
    text_ = path.read_text(encoding="utf-8")
    today = date.today().isoformat()
    new = re.sub(
        r"(?m)^status: (?:draft|approved)(?:\nreviewed_on: [0-9-]+)?$",
        f"status: {status}" + (f"\nreviewed_on: {today}" if status == "approved" else ""),
        text_,
        count=1,
    )
    if new == text_:
        return False
    path.write_text(new, encoding="utf-8")
    return True


def set_status(path: Path, key: str, status: str) -> bool:
    """Flip `status:` on the entry `key` without reformatting the file (the files are hand-reviewed)."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    today = date.today().isoformat()
    for i, line in enumerate(lines):
        # flow style: `  key: {..., status: draft}`   block style: `  key:` ... `    status: draft`
        if re.match(rf"^  {re.escape(key)}:", line):
            if "status:" in line:
                lines[i] = re.sub(
                    r"status: (?:draft|approved)(?:, reviewed_on: [0-9-]+)?",
                    f"status: {status}" + (f", reviewed_on: {today}" if status == "approved" else ""),
                    line,
                )
                path.write_text("".join(lines), encoding="utf-8")
                return True
            for j in range(i + 1, min(i + 40, len(lines))):
                if re.match(r"^    status: ", lines[j]):
                    lines[j] = f"    status: {status}\n"
                    path.write_text("".join(lines), encoding="utf-8")
                    return True
                if re.match(r"^  \S", lines[j]):
                    break
    return False


async def fetch(url: str) -> list[dict[str, str]]:
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "select registry, item, status from jsonb_to_recordset(public.admin_list_registry_reviews(null)) as t(registry text, item text, status text)"
                )
            )
        ).all()
    await engine.dispose()
    return [{"registry": r[0], "item": r[1], "status": r[2]} for r in rows]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    url = os.environ.get("ADVISORAI_EVAL_DATABASE_URL")
    if not url:
        print("ADVISORAI_EVAL_DATABASE_URL is not set")
        return 1
    changed = 0
    for r in asyncio.run(fetch(url)):
        pack = r["registry"] == "specialist_packs"
        path = ROOT / "specialists" / r["item"] / "pack.yaml" if pack else ROOT / FILES.get(r["registry"], "")
        if not path.is_file():
            continue
        if args.dry_run:
            print("would set", r["registry"], r["item"], r["status"])
            continue
        changed += set_pack_status(path, r["status"]) if pack else set_status(path, r["item"], r["status"])
    print(f"{changed} item(s) updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
