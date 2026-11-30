"""Run configuration, feature flags and named configs (charter: optional parts default OFF)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

OPTIONAL_PARTS = [
    "interviewer_model", "interim_doctor", "planner", "screen", "deep_review", "challenger",
    "adjudicator_model", "possibilities_for_users",
]
ALWAYS_ON = ["reader", "case_builder", "safety_sentinel", "verifier", "ledger", "composer"]

DEFAULT_EFFORT = {
    "reader": "low", "interviewer": "low", "interim": "high", "planner": "medium", "screen": "medium",
    "deep_review": "high", "challenger": "high", "verifier": "medium", "adjudicator": "medium",
    "composer": "medium", "safety": "low", "chat": "medium",
}

API_STEPS = ["upload_check", "reading", "case_building", "questions", "interim_review", "domain_screen",
             "deep_review", "challenge", "verify", "ledger", "compose", "final_checks"]


class RunConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = "custom"
    interviewer_model: bool = False
    interim_doctor: bool = False
    planner: bool = False
    screen: bool = False
    deep_review: bool = False
    challenger: bool = False
    adjudicator_model: bool = False
    possibilities_for_users: bool = False
    enabled_packs: list[str] = Field(default_factory=list)  # ids, or ["*"] for every loaded pack
    deep_review_limit: int = 8
    effort: dict[str, str] = Field(default_factory=dict)
    deadline_s: float = 300.0
    step_deadline_s: float = 120.0
    budget_usd: float = 1.0
    max_concurrency: int = 4

    def effort_for(self, role: str) -> str:
        return self.effort.get(role) or DEFAULT_EFFORT.get(role, "medium")

    def flag(self, part: str) -> bool:
        return bool(getattr(self, part))

    def unknown_keys(self) -> list[str]:
        return sorted(set(self.model_extra or {}))


def _b_full() -> dict[str, Any]:
    return {"name": "B_full", "interviewer_model": True, "interim_doctor": True, "planner": True, "screen": True,
            "deep_review": True, "challenger": True, "adjudicator_model": True,
            "possibilities_for_users": False, "enabled_packs": ["*"]}


def named_config(name: str) -> RunConfig:
    if name == "baseline_A":
        return RunConfig(name="baseline_A")
    if name == "B_full":
        return RunConfig(**_b_full())
    if name == "C_all51":
        d = _b_full()
        d.update(name="C_all51", deep_review_limit=1000, planner=False, budget_usd=5.0, deadline_s=300.0)
        return RunConfig(**d)
    if name.startswith("ablate_"):
        part = name[len("ablate_"):]
        if part not in OPTIONAL_PARTS:
            raise ValueError(f"unknown part to ablate: {part}")
        d = _b_full()
        d.update(name=name)
        d[part] = False
        return RunConfig(**d)
    raise ValueError(f"unknown config name: {name}")


def load_config(name_or_path: str, overrides: dict[str, Any] | None = None) -> RunConfig:
    """A named config, or a JSON file. A JSON file may contain "base": "<named config>" to start from."""
    if os.path.isfile(name_or_path):
        data = json.loads(Path(name_or_path).read_text(encoding="utf-8"))
        base = data.pop("base", None)
        if base:
            merged = named_config(base).model_dump()
            merged.update(data)
            data = merged
        data.setdefault("name", Path(name_or_path).stem)
        cfg = RunConfig(**data)
    else:
        cfg = named_config(name_or_path)
    if overrides:
        cfg = RunConfig(**{**cfg.model_dump(), **overrides})
    return cfg


def step_plan(cfg: RunConfig) -> dict[str, str]:
    """API step name -> 'run' | 'skipped' for the optional parts. Always-on steps are always 'run'."""
    return {
        "upload_check": "run", "reading": "run", "case_building": "run", "questions": "run",
        "interim_review": "run" if cfg.interim_doctor else "skipped",
        "domain_screen": "run" if cfg.screen else "skipped",
        "deep_review": "run" if cfg.deep_review else "skipped",
        "challenge": "run" if cfg.challenger else "skipped",
        "verify": "run", "ledger": "run", "compose": "run", "final_checks": "run",
    }
