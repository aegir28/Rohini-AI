"""Shared step context."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .injection import wrap_document
from .llm import LLM
from .schemas import CaseRecord, Fact
from .settings import RunConfig
from .skillpacks import SkillPack


@dataclass
class Ctx:
    llm: LLM
    cfg: RunConfig
    record: CaseRecord
    packs: list[SkillPack] = field(default_factory=list)       # enabled packs
    all_packs: list[SkillPack] = field(default_factory=list)   # every loaded pack (medication safety lookup)
    notes: dict[str, Any] = field(default_factory=dict)        # non-patient run notes for status.json

    @property
    def language(self) -> str:
        return self.record.case.language


def live_facts(record: CaseRecord) -> list[Fact]:
    return [f for f in record.facts if f.status != "rejected" and "@v" not in f.id]


def fact_view(f: Fact) -> dict:
    return {"id": f.id, "kind": f.kind, "name": f.name, "value": f.value, "unit": f.unit, "ref_range": f.ref_range,
            "date": f.date, "status": f.status, "dose": f.extra.get("dose"), "frequency": f.extra.get("frequency")}


def source_passages(facts: list[Fact]) -> str:
    lines = []
    for f in facts:
        if f.source_refs:
            lines.append(f"[{f.id}] {f.source_refs[0].exact_text}")
    return wrap_document("facts", 0, "\n".join(lines))
