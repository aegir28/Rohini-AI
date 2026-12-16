"""Orchestration policy: from `registry/orchestration.yaml`, validated, and handed to n8n at run start."""

from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DEFAULT_FILE = Path(__file__).resolve().parents[3] / "registry" / "orchestration.yaml"


class PolicyError(Exception):
    """orchestration_policy_invalid. The message is a fixed code."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Limits(_Strict):
    max_active_agents: Annotated[int, Field(ge=1, le=50)]
    max_parallel_agents: Annotated[int, Field(ge=1, le=51)]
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
    plan: Literal["routed", "all_enabled"] = "all_enabled"
    # How many times one specialist may be asked AGAIN when its answer fails validation (same specialist, same
    # context, same allowed ids, plus a correction note). 0 disables it. The validator is never relaxed.
    max_validation_retries: Annotated[int, Field(ge=0, le=2)] = 1
    # --- one specialist work item: its time and its transient-failure retries ---------------------------------------
    # The time n8n waits for ONE specialist item (its HTTP timeout). None = each agent's own `timeout_s`. The backend
    # stops itself `item_deadline_margin_seconds` earlier, so it always answers before n8n gives up and a result
    # can never arrive after the item was written off.
    item_timeout_seconds: Annotated[int, Field(ge=30, le=900)] | None = None
    item_deadline_margin_seconds: Annotated[int, Field(ge=5, le=120)] = 20
    # A specialist that needs longer than the rest (for example Medication Safety: a large strict answer and a
    # validation re-ask) gets its own item time here, by agent id. Every other specialist keeps `item_timeout_seconds`.
    item_timeout_overrides: dict[str, Annotated[int, Field(ge=30, le=900)]] = Field(default_factory=dict)
    # A transient provider failure (rate limit, unavailable, timeout) is not a result: the same specialist is tried
    # again, after a growing pause, up to this many more times and only while time is left for a whole attempt.
    max_transient_retries: Annotated[int, Field(ge=0, le=3)] = 2
    transient_backoff_seconds: Annotated[int, Field(ge=1, le=120)] = 15
    min_attempt_window_seconds: Annotated[int, Field(ge=5, le=300)] = 45
    # A specialist the case's own signals point to ("relevant") that still fails after its item retries is not written
    # off: the collect stage tries it again in the background, up to this many more rounds, each after a pause and only
    # while `background_retry_seconds` last. A failure of a specialist nothing points to is recorded and skipped.
    background_retry_rounds: Annotated[int, Field(ge=0, le=6)] = 3
    background_retry_pause_seconds: Annotated[int, Field(ge=0, le=120)] = 20
    background_retry_seconds: Annotated[int, Field(ge=0, le=1800)] = 420
    # How long the collect stage waits for items still running in this process before it declares them not run.
    collect_grace_seconds: Annotated[int, Field(ge=0, le=300)] = 60
    # The whole specialist fan-out gets this long; items that start after it are recorded `unavailable`
    # (stage_time_budget_exceeded) without a model call, so the run still ends inside n8n's execution limit.
    # 0 = no budget.
    stage_time_budget_seconds: Annotated[int, Field(ge=0, le=3300)] = 0

    @model_validator(mode="after")
    def _an_item_has_room_for_an_attempt(self) -> Self:
        if self.item_timeout_seconds is not None and (
            self.item_timeout_seconds - self.item_deadline_margin_seconds < self.min_attempt_window_seconds
        ):
            raise ValueError("item_timeout_seconds leaves no room for one attempt after the deadline margin")
        for agent_id, seconds in self.item_timeout_overrides.items():
            if seconds - self.item_deadline_margin_seconds < self.min_attempt_window_seconds:
                raise ValueError(f"item_timeout_overrides[{agent_id}] leaves no room for one attempt")
        return self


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
    # Time budgets INSIDE a stage (0 = none). A stage that makes several model calls stops launching new ones when its
    # budget is used up and finishes with what it has (the deterministic fallback), so it ends before its stage timeout:
    # the stage's `timeout_seconds` in registry/workflows.yaml must be larger than the budget (checked by a test).
    interim_review_seconds: Annotated[int, Field(ge=0, le=900)] = 0
    # The Interim Doctor's two model steps: a call still running when its budget ends is cut off (asyncio timeout) and
    # the step finishes with its fallback (assessment: stated as unavailable; comparison: those items unreconciled).
    interim_assessment_seconds: Annotated[int, Field(ge=0, le=900)] = 0
    interim_comparison_seconds: Annotated[int, Field(ge=0, le=900)] = 0
    report_simplify_seconds: Annotated[int, Field(ge=0, le=900)] = 0
    # The same for reading uploaded images (concurrently, inside `document_text`): an image still unread when the
    # budget ends is recorded as not analysed (a fixed code) and the rest of the case goes on without it.
    image_analysis_seconds: Annotated[int, Field(ge=0, le=900)] = 0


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


def with_overrides(
    policy: OrchestrationPolicy,
    *,
    item_timeout: int | None = None,
    stage_budget: int | None = None,
    interim_review: int | None = None,
    report_simplify: int | None = None,
) -> OrchestrationPolicy:
    """The policy with the deployment's time budgets (environment) applied over registry/orchestration.yaml."""
    spec: dict[str, int] = {}
    if item_timeout is not None:
        spec["item_timeout_seconds"] = item_timeout
    if stage_budget is not None:
        spec["stage_time_budget_seconds"] = stage_budget
    timeouts: dict[str, int] = {}
    if interim_review is not None:
        timeouts["interim_review_seconds"] = interim_review
    if report_simplify is not None:
        timeouts["report_simplify_seconds"] = report_simplify
    try:
        return policy.model_copy(
            update={
                "specialists": Specialists.model_validate({**policy.specialists.model_dump(), **spec}),
                "timeouts": Timeouts.model_validate({**policy.timeouts.model_dump(), **timeouts}),
            }
        )
    except ValidationError as exc:
        raise PolicyError("orchestration_policy_invalid") from exc
