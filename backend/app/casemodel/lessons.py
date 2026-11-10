"""registry/lessons.yaml: short rules learned from reported mistakes, injected into the specialist and Interim Doctor
prompts, each linked to its regression case (the standing rule: regression case and lesson first, then the fix)."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.yamlfast import safe_load

LESSONS_FILE = Path(__file__).resolve().parents[3] / "registry" / "lessons.yaml"
Role = Literal["specialist", "interim_doctor"]
MAX_BLOCK_CHARS = 4000


class LessonsError(Exception):
    """lessons_invalid. The message is a fixed code."""


class Lesson(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^L\d{3}$")
    case: str  # the regression case that proves it
    applies_to: list[Role] = Field(default_factory=list)
    rule: str = Field(min_length=10, max_length=600)
    enforced_by: str


@lru_cache(maxsize=1)
def load_lessons(path: Path = LESSONS_FILE) -> tuple[Lesson, ...]:
    try:
        raw = safe_load(path.read_text(encoding="utf-8"))
        items = tuple(Lesson.model_validate(x) for x in raw["lessons"])
    except (OSError, yaml.YAMLError, ValidationError, KeyError, TypeError) as exc:
        raise LessonsError("lessons_invalid") from exc
    if len({i.id for i in items}) != len(items):
        raise LessonsError("lessons_invalid")
    return items


def prompt_block(role: Role) -> str:
    """The lessons for one role as one block of plain lines, or "" when there are none. Added after the role's own
    prompt: it never replaces it."""
    lines = [f"- {l.rule}" for l in load_lessons() if role in l.applies_to]  # noqa: E741
    if not lines:
        return ""
    block = "LESSONS FROM EARLIER MISTAKES (follow every one):\n" + "\n".join(lines)
    return re.sub(r"[ \t]+", " ", block)[:MAX_BLOCK_CHARS]
