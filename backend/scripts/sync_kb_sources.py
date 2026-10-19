"""Add the source keys that the medical knowledge base cites (knowledge/medical/11-sources.md) to registry/sources.yaml.

Run after editing the knowledge base:  python scripts/sync_kb_sources.py
Only keys the knowledge base actually cites and that are not defined yet are appended, in one marked block, as
`draft` metadata (title and publisher exactly as 11-sources.md lists them; the year/edition is verified there, not here)."""

import re
import sys
from pathlib import Path

from app.evidence import markdown_kb as kb

MARK = "  # ── added from knowledge/medical/11-sources.md (keys cited by the medical knowledge base; verify editions) ──"


def table_rows() -> dict[str, tuple[str, str]]:
    rows: dict[str, tuple[str, str]] = {}
    for line in (kb.KB_DIR / "11-sources.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| Key"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        keys = [k for k in re.split(r"[,/]\s*", cells[0]) if re.fullmatch(r"[a-z0-9_]+", k.strip())]
        for k in keys:
            rows[k.strip()] = (cells[1], cells[2])
    return rows


def q(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', "'")[:240] + '"'


def main() -> int:
    known = kb.known_source_keys()
    used = {k for e in kb.parse_all() for k in e["keys"]}
    rows = table_rows()
    missing = sorted(used - known)
    unresolved = [k for k in missing if k not in rows]
    if unresolved:
        print("keys cited but not described in 11-sources.md:", ", ".join(unresolved))
        return 1
    if not missing:
        print("sources.yaml already has every key the knowledge base cites")
        return 0
    path = kb.SOURCES_PATH
    text = path.read_text(encoding="utf-8").rstrip("\n")
    lines = [MARK] if MARK not in text else []
    for k in missing:
        title, publisher = rows[k]
        lines.append(f'  {k}: {{title: {q(title)}, publisher: {q(publisher or "see 11-sources.md")}, url: ""}}')
    path.write_text(text + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"added {len(missing)} keys")
    return 0


if __name__ == "__main__":
    sys.exit(main())
