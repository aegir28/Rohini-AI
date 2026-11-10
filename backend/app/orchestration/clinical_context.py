"""General clinical background for explaining results and gaps (registry/clinical_context.yaml).

It is background, never a finding: it says what a test is for and which tests doctors usually review alongside a
medicine. It is NOT used to state why a person takes a medicine (only the person's records may say that) and not to
diagnose. Matching is deterministic and conservative: a name matches an alias only as a whole word or phrase.
"""

import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.core.yamlfast import safe_load

REGISTRY_PATH = Path(__file__).resolve().parents[3] / "registry" / "clinical_context.yaml"


class TestInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    __test__ = False  # not a pytest class

    name: str
    short: str
    aliases: list[str]
    role: str
    why_for_treatment: str
    plural: bool = False
    reviewed_with: list[str] = Field(default_factory=list)
    symptoms: list[str] = Field(default_factory=list)


class MedicineGroup(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    label: str
    names: list[str]


class ClinicalContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: int
    symptom_groups: dict[str, list[str]]
    tests: dict[str, TestInfo]
    medicine_groups: dict[str, MedicineGroup]
    monitoring: dict[str, list[str]]


@lru_cache(maxsize=1)
def load(path: Path = REGISTRY_PATH) -> ClinicalContext:
    ctx = ClinicalContext.model_validate(safe_load(path.read_text(encoding="utf-8")))
    for key, tests in ctx.monitoring.items():
        unknown = [t for t in tests if t not in ctx.tests]
        if unknown or not (
            key in ctx.medicine_groups or any(key in g.names for g in ctx.medicine_groups.values())
        ):
            raise ValueError(f"clinical_context: bad monitoring entry {key}")
    return ctx


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _has_phrase(haystack: str, phrase: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(_norm(phrase))}(?![a-z0-9])", haystack) is not None


def match_test(name: str, ctx: ClinicalContext | None = None) -> str | None:
    """The registry id of the test a name refers to (its longest matching alias wins), else None."""
    ctx = ctx or load()
    hay = _norm(name)
    best: tuple[int, str] | None = None
    for tid, info in ctx.tests.items():
        for alias in [*info.aliases, info.name]:
            if _has_phrase(hay, alias) and (best is None or len(_norm(alias)) > best[0]):
                best = (len(_norm(alias)), tid)
    return None if best is None else best[1]


def medicine_groups_of(name: str, ctx: ClinicalContext | None = None) -> list[str]:
    ctx = ctx or load()
    hay = _norm(name)
    return [gid for gid, g in ctx.medicine_groups.items() if any(_has_phrase(hay, n) for n in g.names)]


def monitoring_for(name: str, ctx: ClinicalContext | None = None) -> list[str]:
    """Test ids doctors usually review alongside this medicine (its group's and its own), in a stable order."""
    ctx = ctx or load()
    out: list[str] = []
    hay = _norm(name)
    keys = [*medicine_groups_of(name, ctx), *[k for k in ctx.monitoring if k not in ctx.medicine_groups]]
    for key in keys:
        if key in ctx.medicine_groups or _has_phrase(hay, key):
            for t in ctx.monitoring.get(key, []):
                if t not in out:
                    out.append(t)
    return out


def symptom_groups_of(text: str, ctx: ClinicalContext | None = None) -> list[str]:
    ctx = ctx or load()
    hay = _norm(text)
    return [g for g, words in ctx.symptom_groups.items() if any(_has_phrase(hay, w) for w in words)]
