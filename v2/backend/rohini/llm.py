"""Typed model-call helper: prompt registry + output schemas + metering. Steps call models only through this."""
from __future__ import annotations

from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import prompts
from .gateway import GatewayError, GatewayRequest, GatewayResponse, ModelGateway, strictify
from .settings import RunConfig


class Out(BaseModel):
    model_config = ConfigDict(extra="ignore")


# ---- output models (one per task)
class FactOut(Out):
    kind: str = "finding"
    name: str = ""
    value: str | None = None
    unit: str | None = None
    ref_range: str | None = None
    date: str | None = None
    exact_text: str = ""


class ReadPageOut(Out):
    transcript: str = ""
    facts: list[FactOut] = Field(default_factory=list)
    unclear: bool = False


class SecondItemOut(Out):
    key: str = ""
    found: bool = False
    value: str | None = None
    exact_text: str | None = None


class SecondReadOut(Out):
    items: list[SecondItemOut] = Field(default_factory=list)


class QuestionChoiceOut(Out):
    id: str
    label: str


class InterviewerQ(Out):
    gap_id: str = ""
    text: str = ""
    why: str = ""
    type: Literal["single", "multi", "text"] = "single"
    choices: list[QuestionChoiceOut] = Field(default_factory=list)


class InterviewerOut(Out):
    questions: list[InterviewerQ] = Field(default_factory=list)


class ConcernOut(Out):
    text: str = ""
    fact_ids: list[str] = Field(default_factory=list)


class HypothesisOut(Out):
    label: str = ""
    evidence_for: list[str] = Field(default_factory=list)
    evidence_against: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)


class InterimOut(Out):
    hypotheses: list[HypothesisOut] = Field(default_factory=list)
    concerns: list[ConcernOut] = Field(default_factory=list)


class PlanItemOut(Out):
    domain_id: str = ""
    reason: str = ""


class PlannerOut(Out):
    selected: list[PlanItemOut] = Field(default_factory=list)


class ScreenItemOut(Out):
    domain_id: str = ""
    outcome: Literal["concern", "no_signal", "cannot_tell"] = "cannot_tell"
    fact_ids: list[str] = Field(default_factory=list)
    note: str = ""


class ScreenOut(Out):
    results: list[ScreenItemOut] = Field(default_factory=list)


class DeepOut(Out):
    outcome: Literal["concern", "no_signal", "cannot_tell"] = "cannot_tell"
    concerns: list[ConcernOut] = Field(default_factory=list)
    hypotheses: list[HypothesisOut] = Field(default_factory=list)
    note: str = ""


class ChallengeItemOut(Out):
    kind: Literal["missed", "unsafe_reassurance", "unsupported"] = "missed"
    text: str = ""
    fact_ids: list[str] = Field(default_factory=list)


class ChallengerOut(Out):
    challenges: list[ChallengeItemOut] = Field(default_factory=list)


class VerdictOut(Out):
    verdict: Literal["supported", "weak", "unsupported"] = "unsupported"
    reasons: list[str] = Field(default_factory=list)


class RepairOut(Out):
    text: str = ""


class AdjudicationItemOut(Out):
    concern_id: str = ""
    fate: Literal["included", "merged_into", "unsupported", "unresolved"] = "unresolved"
    merged_into: str | None = None
    reason: str = ""


class AdjudicatorOut(Out):
    decisions: list[AdjudicationItemOut] = Field(default_factory=list)


class ComposeItemOut(Out):
    section: Literal["attention", "connections", "changes", "conflicts_missing", "possibilities", "next_steps"] = "attention"
    text: str = ""
    detail: str | None = None
    cited_ids: list[str] = Field(default_factory=list)
    concern_ids: list[str] = Field(default_factory=list)


class ComposeQuestionOut(Out):
    text: str = ""
    why_ask: str = ""
    fact_ids: list[str] = Field(default_factory=list)
    could_change: Literal["urgency", "understanding", "tests", "treatment_discussion"] = "understanding"


class SummaryOut(Out):
    section: str = ""
    text: str = ""


class ComposeOut(Out):
    summaries: list[SummaryOut] = Field(default_factory=list)
    items: list[ComposeItemOut] = Field(default_factory=list)
    questions: list[ComposeQuestionOut] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)


class SafetyModelOut(Out):
    urgent: bool = False
    reason_code: str = ""


class ChatOut(Out):
    answer: str = ""
    source_fact_ids: list[str] = Field(default_factory=list)
    unknown: bool = False


TASK_OUT: dict[str, type[Out]] = {
    "read_page": ReadPageOut, "second_read": SecondReadOut, "interviewer": InterviewerOut,
    "interim_doctor": InterimOut, "planner": PlannerOut, "screen": ScreenOut, "deep_review": DeepOut,
    "challenger": ChallengerOut, "verify": VerdictOut, "verify_repair": RepairOut,
    "adjudicator": AdjudicatorOut, "composer": ComposeOut, "safety_check": SafetyModelOut, "chat": ChatOut,
}

T = TypeVar("T", bound=Out)


class Meter:
    """Per-step usage accumulator (no patient text)."""

    def __init__(self) -> None:
        self.steps: dict[str, dict[str, Any]] = {}

    def add(self, step: str, resp: GatewayResponse, prompt_version: str, effort: str) -> None:
        s = self.steps.setdefault(step, {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
                                         "model": None, "effort": None, "prompt_version": None, "mock": False})
        s["calls"] += 1
        s["input_tokens"] += resp.input_tokens
        s["output_tokens"] += resp.output_tokens
        s["cost_usd"] += resp.cost_usd
        s["model"] = resp.model or s["model"]
        s["effort"] = effort
        s["mock"] = s["mock"] or resp.mock
        vs = s.setdefault("_versions", [])
        if prompt_version not in vs:
            vs.append(prompt_version)
        s["prompt_version"] = "+".join(vs)

    def total_cost(self) -> float:
        return sum(s["cost_usd"] for s in self.steps.values())


class LLM:
    def __init__(self, gateway: ModelGateway, cfg: RunConfig, meter: Meter | None = None) -> None:
        self.gateway = gateway
        self.cfg = cfg
        self.meter = meter or Meter()

    @property
    def is_mock(self) -> bool:
        return self.gateway.is_mock

    async def call(self, task: str, step: str, payload: dict[str, Any], *, effort_role: str,
                   images: list[bytes] | None = None, max_out: int = 2500) -> Out:
        p = prompts.get(task)
        model_cls = TASK_OUT[task]
        effort = self.cfg.effort_for(effort_role)
        req = GatewayRequest(task=task, step=step, system=p.system, payload=payload, prompt_version=p.id,
                             images=images or [], schema=strictify(model_cls.model_json_schema()),
                             schema_name=task, effort=effort, max_output_tokens=max_out)
        resp = await self.gateway.call(req)
        self.meter.add(step, resp, p.id, effort)
        try:
            return model_cls.model_validate(resp.data or {})
        except ValidationError as e:
            raise GatewayError("model output failed schema validation") from e
