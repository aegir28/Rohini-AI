"""Orchestration policy: from `registry/orchestration.yaml`, validated, and handed to n8n at run start."""

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

DEFAULT_FILE = Path(__file__).resolve().parents[3] / "registry" / "orchestration.yaml"


class PolicyError(Exception):
    """orchestration_policy_invalid. The message is a fixed code."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Limits(_Strict):
    max_active_agents: Annotated[int, Field(ge=1, le=50)]
    max_parallel_agents: Annotated[int, Field(ge=1, le=20)]
    min_specialists_for_cross_review: Annotated[int, Field(ge=1, le=10)]
    max_documents: Annotated[int, Field(ge=1, le=100)]


class Specialists(_Strict):
    """Which specialists may be consulted at all, whatever the router proposes."""

    # structural | benchmarked | clinically_reviewed (see AgentSpec.capability_status). Raise it to exclude
    # specialists that have not reached that level; nothing in code names a specialty.
    minimum_capability_status: Literal["structural", "benchmarked", "clinically_reviewed"] = "structural"
    # `all_enabled`: every enabled specialist that meets the minimum capability is planned for every case (the router
    # still explains which ones the case's signals point to, but it never removes one). `routed`: only the
    # router's selection runs. Either way the work items run through the same bounded fan-out.
    plan: Literal["routed", "all_enabled"] = "routed"
    # How many times one specialist may be asked AGAIN when its answer fails validation (same specialist, same
    # context, same allowed ids, plus a correction note). 0 disables it. The validator is never relaxed.
    max_validation_retries: Annotated[int, Field(ge=0, le=2)] = 1


class Escalation(_Strict):
    tier: Literal[2, 3]
    if_disagreements_at_least: Annotated[int, Field(ge=1)]


class Conditions(_Strict):
    extra_verification_if_contradicted_at_least: Annotated[int, Field(ge=1)]
    missing_info_branch_if_evidence_items_below: Annotated[int, Field(ge=0)]
    verification_model_enabled: bool
    review_escalation: Escalation


class Retry(_Strict):
    stage_retries: Annotated[int, Field(ge=0, le=3)]
    backoff_seconds: Annotated[int, Field(ge=0, le=120)]


class Timeouts(_Strict):
    stage_seconds: Annotated[int, Field(ge=10, le=900)]
    agent_seconds: Annotated[int, Field(ge=10, le=600)]


class Reading(_Strict):
    """The readability requirement of the patient report (Flesch-Kincaid grade of its prose)."""

    max_grade: Annotated[float, Field(ge=4, le=12)]
    # No single section may be harder than this, even when the whole report averages under `max_grade`.
    max_section_grade: Annotated[float, Field(ge=4, le=14)]
    # What a report that cannot meet it becomes: `needs_review` (shipped, plainly marked, run `partial`) or
    # `fail` (the report stage fails safely; the unmodified draft is kept as an artifact, never served as final).
    when_unmet: Literal["needs_review", "fail"]


class OrchestrationPolicy(_Strict):
    version: Literal[1]
    reading: Reading
    limits: Limits
    specialists: Specialists = Specialists()
    conditions: Conditions
    retry: Retry
    timeouts: Timeouts

    @classmethod
    def from_file(cls, path: Path = DEFAULT_FILE) -> "OrchestrationPolicy":
        try:
            return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        except (OSError, yaml.YAMLError, ValidationError, TypeError) as exc:
            raise PolicyError("orchestration_policy_invalid") from exc
