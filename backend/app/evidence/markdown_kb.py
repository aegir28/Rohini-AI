"""The medical knowledge base (`knowledge/medical/*.md`) as citable reference sources.

Each `### ID · Name` block of files 01-09 is one source (`id = kb.<id>`); each bullet, paragraph or
table row is one passage, so a retrieved passage is a short, self-contained statement that can
be cited as `kb.inf-dengue#3`. Everything is DRAFT background: it never states a fact about a
person (those come only from the Fact Ledger) and never advises a person to start, stop or
change a medicine. The module only reads files; embedding and retrieval are the evidence layer's job.
"""

import re
from pathlib import Path
from typing import Any

import yaml

KB_DIR = Path(__file__).resolve().parents[3] / "knowledge" / "medical"
SOURCES_PATH = Path(__file__).resolve().parents[3] / "registry" / "sources.yaml"
CONTENT_FILES = (
    "01",
    "02",
    "03",
    "04",
    "05",
    "06",
    "07",
    "08",
    "09",
)  # 10 and 11 are about evaluation and sources
MAX_PASSAGE_CHARS = 900
_ENTRY = re.compile(r"^### ([A-Z0-9][A-Z0-9-]*) · (.+?)\s*$")
_EVIDENCE = re.compile(r"\*\*Evidence:?\*\*:?\s*(.*)$", re.I)
_KEYS = re.compile(r"\[([^\]]*)\]")
_FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def known_source_keys() -> set[str]:
    return set((yaml.safe_load(SOURCES_PATH.read_text(encoding="utf-8")) or {}).get("sources", {}))


def kb_version(directory: Path = KB_DIR) -> str:
    text = (directory / "README.md").read_text(encoding="utf-8")
    m = _FRONT.match(text)
    return str((yaml.safe_load(m.group(1)) if m else {}).get("version", "0"))


def entry_scope(entry_id: str) -> str:
    """`INF-TB-PULM` -> `kb_inf`: the prefix names the area (see registry/kb_scopes.yaml)."""
    return "kb_" + entry_id.split("-")[0].lower()


def source_id(entry_id: str) -> str:
    return "kb." + entry_id.lower()


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("**", "").replace("*", "")).strip()


def parse_file(path: Path) -> list[dict[str, Any]]:
    """The entries of one file as plain dicts: id, name, keys (cited source keys), passages, file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    heading = next((ln[2:].strip() for ln in lines if ln.startswith("# ")), path.stem)
    entries: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    bullet: list[str] = []

    def flush_bullet() -> None:
        nonlocal bullet
        if cur is not None and bullet:
            text = _clean(" ".join(bullet))
            if text:
                cur["passages"].append(text)
        bullet = []

    for n, ln in enumerate(lines):
        m = _ENTRY.match(ln)
        if m:
            flush_bullet()
            cur = {"id": m.group(1), "name": _clean(m.group(2)), "keys": [], "passages": [], "file": heading}
            entries.append(cur)
            continue
        if cur is None:
            continue
        if ln.startswith("## ") or ln.startswith("# "):
            flush_bullet()
            cur = None
            continue
        ev = _EVIDENCE.search(ln)
        if ev:
            for group in _KEYS.findall(ev.group(1)):
                cur["keys"] += [k.strip() for k in group.split(",") if k.strip()]
            ln = ln[: ev.start()].rstrip()  # whatever came before it on the line is still a statement
            if not ln.strip() or ln.strip() == "-":
                flush_bullet()
                continue
        if ln.startswith("|"):
            flush_bullet()
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue
            nxt = lines[n + 1] if n + 1 < len(lines) else ""
            is_header = bool(nxt.startswith("|") and re.fullmatch(r"[|\s:-]+", nxt))
            if not is_header:
                cur["passages"].append(_clean(" — ".join(c for c in cells if c)))
            continue
        if ln.startswith("- "):
            flush_bullet()
            bullet = [ln[2:]]
        elif ln.strip() and bullet and ln.startswith("  "):
            bullet.append(ln.strip())  # a wrapped bullet line
        elif ln.strip() and not ln.startswith(">"):
            flush_bullet()
            bullet = [ln]
        else:
            flush_bullet()
    flush_bullet()
    return entries


def parse_all(directory: Path = KB_DIR) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for prefix in CONTENT_FILES:
        for f in sorted(directory.glob(f"{prefix}-*.md")):
            out += parse_file(f)
    return out


def library_sources(directory: Path = KB_DIR) -> list[dict[str, Any]]:
    """The entries as evidence-library sources (dicts for `LibrarySource`); [] if the folder is absent."""
    if not directory.is_dir():
        return []
    version = kb_version(directory)
    out: list[dict[str, Any]] = []
    for e in parse_all(directory):
        passages = [f"{e['name']}: {p}"[:MAX_PASSAGE_CHARS] for p in e["passages"]]
        if not passages:
            continue
        keys = ", ".join(dict.fromkeys(e["keys"])) or "general"
        out.append(
            {
                "id": source_id(e["id"]),
                "scope": entry_scope(e["id"]),
                "title": f"{e['id']} · {e['name']} (draft)"[:300],
                "section": str(e["file"])[:200],
                "publisher": f"SevoAI medical KB v{version} (draft, pending doctor review); sources: {keys}"[
                    :200
                ],
                "licence": "sevoai-authored-summary",
                "year": 2026,
                "passages": passages,
            }
        )
    return out
