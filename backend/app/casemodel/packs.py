"""Rule packs: specialty knowledge as data (`registry/rulepacks/*.yaml`). See that folder's README.

A pack can never claim clinical review on its own say-so: `clinically_reviewed: true` needs `reviewed_by` and
`reviewed_on`, or the pack does not load."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.core.yamlfast import safe_load

PACK_DIR = Path(__file__).resolve().parents[3] / "registry" / "rulepacks"


class PackError(Exception):
    """rulepack_invalid. The message is a fixed code."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Specialist(_Strict):
    who: str
    why: str


class Followup(_Strict):
    id: str
    expect: Literal["second_imaging_study", "follow_up_plan", "observation_named", "imaging_named"]
    text: str
    why: str
    names: list[str] = Field(default_factory=list)
    within_days: Annotated[int, Field(ge=0)] | None = None
    min_days_since_injury: Annotated[int, Field(ge=0)] = 0


class UsualPractice(_Strict):
    topic: str
    usual: str
    question: str


class RedFlag(_Strict):
    pattern: str
    text: str


class Match(_Strict):
    any_text: list[str] = Field(default_factory=list)
    # The words above are not enough on their own (a headache is not a reason to see a neurologist): the pack only
    # applies when one of its own red-flag patterns is also present in the case.
    requires_red_flag: bool = False


class RulePack(_Strict):
    id: str
    title: str
    clinically_reviewed: bool
    reviewed_by: str | None = None
    reviewed_on: str | None = None
    match: Match
    specialists: list[Specialist]
    followups: list[Followup] = Field(default_factory=list)
    usual_practice: list[UsualPractice] = Field(default_factory=list)
    bring: list[str] = Field(default_factory=list)
    red_flags: list[RedFlag] = Field(default_factory=list)

    @model_validator(mode="after")
    def _review_needs_a_name(self) -> "RulePack":
        if self.clinically_reviewed and not (self.reviewed_by and self.reviewed_on):
            raise ValueError("a pack is only reviewed with a named reviewer and a date")
        for flag in self.red_flags:
            re.compile(flag.pattern)
        return self

    def matches(self, text: str) -> bool:
        low = text.lower()
        if not any(k.lower() in low for k in self.match.any_text):
            return False
        return not self.match.requires_red_flag or any(
            re.search(f.pattern, low, re.I) for f in self.red_flags
        )


@lru_cache(maxsize=1)
def load_packs(directory: Path = PACK_DIR) -> tuple[RulePack, ...]:
    packs: list[RulePack] = []
    for path in sorted(directory.glob("*.yaml")):
        try:
            packs.append(RulePack.model_validate(safe_load(path.read_text(encoding="utf-8"))))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise PackError("rulepack_invalid") from exc
    ids = [p.id for p in packs]
    if len(ids) != len(set(ids)) or "generic" not in ids:
        raise PackError("rulepack_invalid")
    return tuple(packs)


def select(case_text: str, packs: tuple[RulePack, ...] | None = None) -> list[RulePack]:
    """Every pack the case matches, in file order, plus the generic one last. Never empty."""
    packs = packs or load_packs()
    chosen = [p for p in packs if p.id != "generic" and p.matches(case_text)]
    return [*chosen, next(p for p in packs if p.id == "generic")]
