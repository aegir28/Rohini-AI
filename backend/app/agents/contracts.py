"""What a specialty agent is, what it receives and what it must return.

* Input: `SpecialtyInput` = the de-identified structured case (`case.v1`, which by contract carries no
  identity) plus why this agent was chosen, plus optional evidence it may cite.
* Output: the existing `specialist_report.v1` (`SpecialistReport`): findings, uncertainties, missing
  information, contradictions, confidence, limitations, evidence references. Reusing it keeps the UI, the
  trace and the contract tests on one definition.
* Metadata: `AgentSpec`, loaded from `registry/agents.yaml`.
"""

from typing import Annotated, Literal, Protocol

from pydantic import Field, StringConstraints

from app.ai.types import CallContext
from app.schemas.case import CaseV1
from app.schemas.common import ExternalSource, Id, NonEmpty, Rank, SpecialistId, WireModel
from app.schemas.routing import RoutingSelection
from app.schemas.specialist_report import SpecialistReport

SPECIALTY_INPUT_SCHEMA_VERSION = "specialty_input.v1"


class SpecialtyInput(WireModel):
    schema_version: Literal["specialty_input.v1"]
    run_id: Id
    case: CaseV1
    # Why this specialist was selected (from the router): the agent may state it but must not redefine it.
    routing: RoutingSelection
    # Curated external references it is allowed to cite. Empty means "no external evidence available".
    sources: list[ExternalSource]


AgentKind = Literal["specialty", "subspecialty", "capability"]
PromptMode = Literal["shared", "file"]
Extension = Literal["none", "medication_review"]
TriggerPriority = Literal["mandatory", "optional"]
# What this specialist can honestly claim. `structural`: it is registered, has a prompt, routes and runs
# through
# the generic pipeline with the offline provider, and its output passes the shared contract. It does NOT
# mean any
# medical-knowledge benchmark was passed or a clinician reviewed it. `benchmarked`: scored on the specialty's
# synthetic benchmark. `clinically_reviewed`: a qualified clinician reviewed prompt, signals and benchmark.
CapabilityStatus = Literal["structural", "benchmarked", "clinically_reviewed"]
# The case sections a specialist reads. Names a part of `case.v1` (a context requirement, not a medical
# claim).
CaseSection = Literal[
    "demographics",
    "symptoms",
    "diagnoses",
    "history",
    "allergies",
    "medications",
    "labs",
    "imaging",
    "ecg",
    "pathology",
    "procedures",
    "surgeries",
    "treatment_history",
    "recommendations",
    "proposed",
]
SpecialtyGroup = Literal[
    "core_general",
    "medication",
    "cardiovascular",
    "neurology",
    "musculoskeletal",
    "cancer",
    "gastrointestinal_liver",
    "endocrine_metabolic",
    "kidney_urinary",
    "respiratory",
    "womens_health",
    "children",
    "imaging",
    "lab_tissue",
    "ent_eye",
    "skin",
    "mental_health",
    "infectious_immune",
    "older_adults",
    "pain_procedural",
    "rehabilitation_supportive",
    "dental_oral",
]
CatalogName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,47}$")]


class Trigger(WireModel):
    """Configuration, not code: "select this agent when this case signal is present"."""

    signal: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,47}$")]
    priority: TriggerPriority
    # Fixed text. It must never contain case content; the router adds only counts of what matched.
    reason: NonEmpty
    # Further signals that must ALL be present for this trigger to fire (for example a sub-specialty that
    # needs
    # both a domain signal and a "procedure proposed" signal). Empty = the one signal is enough.
    all_of: list[Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,47}$")]] = Field(
        default_factory=list
    )


class AgentSpec(WireModel):
    id: SpecialistId
    name: NonEmpty
    version: NonEmpty
    tier: Rank
    prompt_version: Annotated[int, Field(ge=1)]
    timeout_s: Annotated[int, Field(ge=5, le=600)]
    enabled: bool
    # ── registry v2: what makes a specialist data, not code ───────────────────────────────────────
    # specialty = a medical area; subspecialty = narrower, has a `parent`; capability = a cross-cutting review
    # (for example medication safety) that is not a medical specialty.
    kind: AgentKind = "specialty"
    parent: SpecialistId | None = None
    # One neutral sentence on what this perspective looks at; inserted into the shared specialist prompt.
    focus: str = ""
    # `shared`: the shared specialist base prompt + `focus` (a new specialist needs no prompt file).
    # `file`: a dedicated prompt file prompts/<id>/v<prompt_version>.md (refused while it is a placeholder).
    prompt_mode: PromptMode = "file"
    # A structured addition to the specialist report, validated by its own contract (medication_review.v1).
    extension: Extension = "none"
    max_output_tokens: Annotated[int, Field(ge=256, le=8192)] = 2048
    # Agent-specific spend ceiling per call, in micro-USD. 0 = no extra ceiling beyond the run budget.
    max_call_cost_micro_usd: Annotated[int, Field(ge=0)] = 0
    # Capability PERMISSIONS: names from registry/tools.yaml this agent may use. A permission is not an
    # implementation: no tool runs yet (the catalog says so), and an agent is never granted a tool it needs
    # not.
    tools: list[CatalogName] = Field(default_factory=list)
    # ── registry v2.1: the specialist ecosystem (Phase 3C) ─────────────────────────────────────────
    group: SpecialtyGroup | None = None
    # One or two neutral sentences for people reading the registry (not shown to a patient, not a clinical
    # claim).
    description: str = ""
    # Evidence scopes (registry/evidence_scopes.yaml) this agent may draw external references from. A scope
    # with no
    # corpus connected means "no external evidence yet"; an agent then cites only the patient's own record.
    evidence_scopes: list[CatalogName] = Field(default_factory=list)
    # The parts of the case this perspective most needs; inserted into its prompt and checked against
    # `case.v1`.
    context_requirements: list[CaseSection] = Field(default_factory=list)
    # Specialty-specific limits, added to the shared safety rules in this agent's prompt. Never a replacement.
    safety_rules: list[NonEmpty] = Field(default_factory=list)
    capability_status: CapabilityStatus = "structural"
    # Ids of synthetic cases in evals/specialist_routing/cases.yaml that exercise this agent's ROUTING. This
    # proves routing coverage only; it says nothing about medical quality and must never imply `benchmarked`
    # or any clinical validation (that is what `capability_status` is for).
    routing_cases: list[CatalogName] = Field(default_factory=list)
    triggers: list[Trigger] = Field(default_factory=list)
    # Output contract identifiers, so a registry entry says exactly what it promises to return.
    input_schema: Literal["specialty_input.v1"] = "specialty_input.v1"
    output_schema: Literal["specialist_report.v1"] = "specialist_report.v1"


class SpecialtyAgent(Protocol):
    """Implemented per specialty by whoever writes the agent. `run` returns a report that has passed (or will
    be
    passed through) `validate_specialist_report`; it must never return anything but a `SpecialistReport`."""

    spec: AgentSpec

    async def run(self, payload: SpecialtyInput, context: CallContext) -> SpecialistReport: ...
