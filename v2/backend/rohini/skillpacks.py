"""Domain skill pack loader and validator. Pack JSON files live in v2/shared/skillpacks/ (written by another
worker). Clinical content is AI-written and UNREVIEWED. A pack is 'tested' only when all four test kinds pass."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .texts import shared_dir

TEST_KINDS = ("relevant", "irrelevant", "unclear", "trap")
OUTCOMES = ("concern", "no_signal", "cannot_tell")


class PackTestCase(BaseModel):
    model_config = ConfigDict(extra="allow")
    facts: list[dict[str, Any]] = Field(default_factory=list)
    expected: Literal["concern", "no_signal", "cannot_tell"]
    note: str = ""


class PackTests(BaseModel):
    model_config = ConfigDict(extra="forbid")
    relevant: list[PackTestCase] = Field(default_factory=list)
    irrelevant: list[PackTestCase] = Field(default_factory=list)
    unclear: list[PackTestCase] = Field(default_factory=list)
    trap: list[PackTestCase] = Field(default_factory=list)


class ApprovedSource(BaseModel):
    model_config = ConfigDict(extra="allow")
    title: str
    licence: str
    url: str


class SkillPack(BaseModel):
    model_config = ConfigDict(extra="allow")
    domain_id: str
    name: str
    version: str
    status: Literal["unreviewed"] = "unreviewed"
    scope: str
    not_in_scope: list[str] | str = Field(default_factory=list)
    expected_information: list[str] = Field(default_factory=list)
    checklist: list[str] = Field(default_factory=list)
    warning_signs: list[str] = Field(default_factory=list)
    approved_sources: list[ApprovedSource] = Field(default_factory=list)
    questions_template: list[str] = Field(default_factory=list)
    tests: PackTests = Field(default_factory=PackTests)

    @field_validator("domain_id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not v or not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("domain_id must be alphanumeric with - or _")
        return v

    def test_counts(self) -> dict[str, int]:
        return {k: len(getattr(self.tests, k)) for k in TEST_KINDS}

    def has_all_test_kinds(self) -> bool:
        return all(n > 0 for n in self.test_counts().values())

    def brief(self) -> dict[str, Any]:
        """What models may see: no tests."""
        return {"domain_id": self.domain_id, "name": self.name, "scope": self.scope,
                "not_in_scope": self.not_in_scope, "expected_information": self.expected_information,
                "checklist": self.checklist, "warning_signs": self.warning_signs}


def default_dir() -> Path:
    return Path(os.environ.get("ROHINI_SKILLPACKS_DIR") or (shared_dir() / "skillpacks"))


def load_pack(path: str | Path) -> SkillPack:
    return SkillPack.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def validate_dir(directory: str | Path | None = None) -> dict[str, Any]:
    """Return {'ok': [domain_id...], 'errors': {filename: message}, 'duplicates': [...], 'missing_test_kinds': {...}}."""
    d = Path(directory) if directory else default_dir()
    ok, errors, seen, dups, missing = [], {}, {}, [], {}
    if not d.is_dir():
        return {"ok": [], "errors": {}, "duplicates": [], "missing_test_kinds": {}, "directory_missing": True}
    for p in sorted(x for x in d.glob("*.json") if x.name != "index.json"):
        try:
            pack = load_pack(p)
        except (ValidationError, json.JSONDecodeError, ValueError) as e:
            errors[p.name] = str(e).splitlines()[0][:200]
            continue
        if pack.domain_id != p.stem:
            errors[p.name] = f"domain_id {pack.domain_id!r} does not match file name"
            continue
        if pack.domain_id in seen:
            dups.append(pack.domain_id)
        seen[pack.domain_id] = p.name
        ok.append(pack.domain_id)
        if not pack.has_all_test_kinds():
            missing[pack.domain_id] = [k for k, n in pack.test_counts().items() if n == 0]
    return {"ok": ok, "errors": errors, "duplicates": dups, "missing_test_kinds": missing}


def load_all(directory: str | Path | None = None) -> list[SkillPack]:
    """Valid packs only, sorted by domain_id. Invalid files are skipped (validate_dir reports them)."""
    d = Path(directory) if directory else default_dir()
    packs = []
    if d.is_dir():
        for p in sorted(x for x in d.glob("*.json") if x.name != "index.json"):
            try:
                pack = load_pack(p)
            except (ValidationError, json.JSONDecodeError, ValueError):
                continue
            if pack.domain_id == p.stem:
                packs.append(pack)
    return packs


def select_packs(all_packs: list[SkillPack], enabled: list[str]) -> list[SkillPack]:
    """enabled: explicit ids, or ['*'] for every loaded pack."""
    if "*" in enabled:
        return list(all_packs)
    want = set(enabled)
    return [p for p in all_packs if p.domain_id in want]


def medication_pack(packs: list[SkillPack]) -> SkillPack | None:
    for p in packs:
        if "medication" in p.domain_id.lower() and "safety" in p.domain_id.lower():
            return p
    for p in packs:
        if "medication" in p.domain_id.lower() or "medication" in p.name.lower():
            return p
    return None
