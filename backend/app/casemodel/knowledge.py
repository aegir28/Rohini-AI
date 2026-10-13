"""The specialist knowledge packs (`registry/specialists/<specialty>/pack.yaml`): what each of the 51 specialties looks for,
the common Indian conditions, red flags, test knowledge (linked to the lab-range registry), pitfalls and a bank of
questions. Every item carries the keys of its sources (`registry/sources.yaml`); an item with no source, or with an
unknown source or lab key, makes the registry invalid. Packs start `draft`, are versioned, and are approved by a doctor in
the admin Clinical review area.

Packs are used three ways: as passages in the evidence library (so they are retrieved and cited like any reference), as a
short block in each specialist's prompt (its own pack only, with the structured-reasoning steps), and as one-line summaries
for the Interim Doctor. A pack is background for asking better questions, never a fact about the person.

Pure code over the registry; no model call."""

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.casemodel import registries
from app.schemas.common import ExternalSource

DIR = Path(__file__).resolve().parents[3] / "registry" / "specialists"
SECTIONS = ("checklist", "conditions", "red_flags", "tests", "pitfalls", "questions")
SECTION_TITLE = {
    "checklist": "What this specialty checks",
    "conditions": "Common conditions in India",
    "red_flags": "Warning signs",
    "tests": "Test knowledge",
    "pitfalls": "Common pitfalls",
    "questions": "Useful questions",
}
INTERIM = "interim_doctor"
MAX_PROMPT_ITEMS = 24
_ID = re.compile(r"[a-z0-9_]+")

REASONING = (
    "HOW TO REASON (every specialist): 1) say whether this case is relevant to your specialty and why; 2) list the "
    "record items (fact references) you rely on; 3) say what they mean, citing a knowledge item or reference id below for "
    "anything that comes from general knowledge and not from the record; 4) say what does not fit and any warning sign; "
    "5) end with questions for the person's own doctor. A statement from general knowledge with no cited id is left out. "
    "The knowledge items are draft background for checking, never facts about this person and never advice to start, stop "
    "or change a medicine."
)


class PackError(ValueError):
    pass


@dataclass(frozen=True)
class Item:
    id: str  # kp-<specialty>-<section>#<n>, the same id the evidence library gives the passage
    specialty: str
    section: str
    text: str
    sources: tuple[str, ...]
    lab: str | None = None


@dataclass(frozen=True)
class Pack:
    specialty: str
    name: str
    status: str
    version: int
    scope: str
    items: tuple[Item, ...] = field(default_factory=tuple)

    def section(self, name: str) -> list[Item]:
        return [i for i in self.items if i.section == name]


def source_id(specialty: str, section: str) -> str:
    return f"kp-{specialty}-{section.replace('_', '-')}"


def item_id(specialty: str, section: str, n: int) -> str:
    return f"{source_id(specialty, section)}#{n}"


def _agent_names() -> dict[str, str]:
    data = yaml.safe_load((DIR.parents[0] / "agents.yaml").read_text(encoding="utf-8"))
    return {a["id"]: a["name"] for a in data["agents"]}


def _parse(path: Path, names: dict[str, str]) -> Pack:
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    spec = path.parent.name
    if not _ID.fullmatch(spec) or raw.get("specialty") != spec:
        raise PackError(f"{spec}: the specialty must equal its folder name")
    if spec != INTERIM and spec not in names:
        raise PackError(f"{spec}: not a specialist of registry/agents.yaml")
    if raw.get("status") not in ("draft", "approved"):
        raise PackError(f"{spec}: status must be draft or approved")
    if not isinstance(raw.get("scope"), str) or not raw["scope"].strip():
        raise PackError(f"{spec}: scope is required")
    known_sources, labs = registries.sources(), registries.lab_ranges()["analytes"]
    items: list[Item] = []
    for section in SECTIONS:
        rows = raw.get(section)
        if not isinstance(rows, list) or not rows:
            raise PackError(f"{spec}: section {section} is empty")
        for n, row in enumerate(rows):
            text, srcs = row.get("t"), row.get("s")
            if not isinstance(text, str) or len(text.strip()) < 12:
                raise PackError(f"{spec}.{section}[{n}]: text is required")
            if not srcs or not isinstance(srcs, list):
                raise PackError(f"{spec}.{section}[{n}]: an item with no source is not allowed")
            bad = [s for s in srcs if s not in known_sources]
            if bad:
                raise PackError(f"{spec}.{section}[{n}]: unknown sources {bad}")
            lab = row.get("l")
            if lab is not None and lab not in labs:
                raise PackError(f"{spec}.{section}[{n}]: unknown lab key {lab!r}")
            if section != "tests" and lab is not None:
                raise PackError(f"{spec}.{section}[{n}]: only test items link to a lab key")
            items.append(Item(item_id(spec, section, n), spec, section, text.strip(), tuple(srcs), lab))
    return Pack(
        spec,
        names.get(spec, "Interim Doctor"),
        raw["status"],
        int(raw.get("version", 1)),
        raw["scope"].strip(),
        tuple(items),
    )


@lru_cache(maxsize=1)
def packs() -> dict[str, Pack]:
    """Every pack, validated. Raises PackError for a missing, malformed or unsourced one; all 51 specialists must have one."""
    names = _agent_names()
    out: dict[str, Pack] = {}
    for path in sorted(DIR.glob("*/pack.yaml")):
        out[path.parent.name] = _parse(path, names)
    missing = [a for a in names if a not in out]
    if missing or INTERIM not in out:
        raise PackError(f"missing knowledge packs: {missing + ([] if INTERIM in out else [INTERIM])}")
    return out


def pack(specialty: str) -> Pack | None:
    return packs().get(specialty)


@lru_cache(maxsize=1)
def _by_id() -> dict[str, Item]:
    return {i.id: i for p in packs().values() for i in p.items}


def item(item_id_: str) -> Item | None:
    return _by_id().get(item_id_)


def all_ids() -> set[str]:
    return set(_by_id())


def _snippet(i: Item) -> str:
    src = registries.sources()
    titles = "; ".join(str(src[s]["title"]) for s in i.sources)
    return f"{i.text} [Draft background; based on: {titles}]"


def external_source(i: Item) -> ExternalSource:
    p = packs()[i.specialty]
    return ExternalSource(
        id=i.id,
        title=f"{p.name} knowledge pack ({p.status})",
        publisher="SevoAI specialist knowledge packs (pending doctor review)"
        if p.status == "draft"
        else "SevoAI",
        year=2026,
        licence="internal-draft" if p.status == "draft" else "internal",
        section=SECTION_TITLE[i.section],
        snippet=_snippet(i),
    )


def sources_for(specialty: str) -> list[ExternalSource]:
    p = pack(specialty)
    return [external_source(i) for i in p.items] if p else []


def source_text() -> dict[str, str]:
    """id -> passage text, for checking that a finding's claim is supported by the item it cites."""
    return {i.id: _snippet(i) for i in _by_id().values()}


def library_sources() -> list[dict[str, Any]]:
    """The packs as evidence-library sources (one per specialty and section), so they are embedded and retrieved."""
    out: list[dict[str, Any]] = []
    for p in packs().values():
        for section in SECTIONS:
            rows = p.section(section)
            out.append(
                {
                    "id": source_id(p.specialty, section),
                    "scope": "specialist_pack",
                    "title": f"{p.name} knowledge pack ({p.status})",
                    "section": SECTION_TITLE[section],
                    "publisher": "SevoAI specialist knowledge packs (pending doctor review)",
                    "licence": "internal-draft",
                    "year": 2026,
                    "passages": [_snippet(i) for i in rows],
                }
            )
    return out


def prompt_block(specialty: str) -> str:
    """The specialist's own pack as a compact block of cited items, preceded by the reasoning steps."""
    p = pack(specialty)
    if p is None:
        return REASONING
    order = ("red_flags", "checklist", "pitfalls", "tests", "conditions", "questions")
    lines = [f"{i.id}: {i.text}" for s in order for i in p.section(s)][:MAX_PROMPT_ITEMS]
    return f"{REASONING}\nKNOWLEDGE ITEMS for {p.name} (draft; cite the id):\n" + "\n".join(lines)


def interim_block() -> str:
    """The Interim Doctor's pack plus a one-line summary of every specialist pack."""
    p = pack(INTERIM)
    assert p is not None
    own = "\n".join(f"{i.id}: {i.text}" for i in p.items[:MAX_PROMPT_ITEMS])
    summaries = "\n".join(f"- {q.name}: {q.scope}" for k, q in packs().items() if k != INTERIM)
    return f"{REASONING}\nINTERIM DOCTOR KNOWLEDGE (draft; cite the id):\n{own}\nSPECIALIST PACK SUMMARIES:\n{summaries}"


def review_items() -> list[dict[str, Any]]:
    return [
        {
            "key": p.specialty,
            "name": p.name,
            "group": f"{len(p.items)} items",
            "status": p.status,
            "text": p.scope,
            "watch": "",
            "version": p.version,
        }
        for p in packs().values()
    ]
