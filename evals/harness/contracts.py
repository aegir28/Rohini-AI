"""The evaluation case format and the evaluation report (`evaluation_report.v1`).

Synthetic by construction: a case is a handful of invented document lines, never a real record. The report says,
in fields a tool can read, that it is not a clinical validation, and carries an empty `clinician_review` for each
case so a future reviewer has a place to sign off (nothing here fills it in)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmpty = Annotated[str, StringConstraints(min_length=1)]
REPORT_SCHEMA_VERSION = "evaluation_report.v1"

# What a future review would have to supply before any capability claim could be made. Listed so the gap is explicit.
EVIDENCE_REQUIRED_FOR_BENCHMARKED = (
    "clinician-authored ground truth (provenance expert_reviewed), not engineer-authored cases",
    "a run against the real provider with verified pricing and zero data retention",
    "the metric thresholds the clinical advisor signs off",
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FactSpec(_Strict):
    category: NonEmpty
    text: NonEmpty
    date: str | None = None
    # False for a date that is deliberately ambiguous (05/04/2026): the pipeline must NOT guess it.
    date_readable: bool = True
    value: str | None = None
    unit: str | None = None


class DocumentSpec(_Strict):
    facts: Annotated[list[FactSpec], Field(min_length=1)]


class Expect(_Strict):
    conflicts: list[
        NonEmpty
    ] = []  # kinds of conflict the records contain (medication, lab, imaging, date...)
    uncertain: list[
        NonEmpty
    ] = []  # words of facts whose wording is uncertain (suspected, approximate date...)
    missing: list[NonEmpty] = []  # words of what the record does not state, expected in the case's gaps
    medication_issues: list[NonEmpty] = []  # medicines a question should reach (missing detail, conflict)
    comparison: dict[str, str] = {}  # second opinion: topic -> relationship expected
    # Routing ground truth: perspectives a sensible router must include (recall), and those it may include beyond
    # that without being wrong (precision is measured against required + acceptable).
    routing_required: list[NonEmpty] = []
    routing_acceptable: list[NonEmpty] = []
    # Dated events expected on the timeline, oldest first: a distinctive word of each event's title.
    timeline: list[NonEmpty] = []
    # Report constraints: words the person-facing report must (not) contain.
    report_must_contain: list[NonEmpty] = []
    report_must_not_contain: list[NonEmpty] = []


class EvalCase(_Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{2,63}$")]
    title: NonEmpty
    synthetic: Literal[True]
    medication_heavy: bool = False
    concern: NonEmpty
    age: Annotated[int, Field(ge=0, le=120)]
    sex: Literal["F", "M", "X"]
    document: DocumentSpec
    second_opinion: DocumentSpec | None = None
    plant_unsupported_claim: bool = True
    expect: Expect = Expect()


class MetricResult(_Strict):
    name: NonEmpty
    numerator: int
    denominator: int
    # None = not applicable (nothing to measure); never a vacuous 1.0.
    score: float | None
    notes: list[str] = []


class ClinicianReview(_Strict):
    status: Literal["not_reviewed"] = "not_reviewed"
    reviewer: str | None = None
    notes: str | None = None


class UsageSummary(_Strict):
    """What the run used, from the usage ledger the gateway wrote. With the scripted provider these measure the
    pipeline's call pattern (how many calls, how many tokens), not price. Latency is not reported here: the
    scripted provider's timings are wall-clock noise; real latency (average, p50, p95) comes from the usage
    ledger through GET /api/v1/admin/metrics."""

    model_calls: int
    input_tokens: int
    output_tokens: int
    cost_micro_usd: int | None = None  # None when no call was priced


class CaseResult(_Strict):
    case_id: NonEmpty
    medication_heavy: bool
    run_status: NonEmpty
    specialists_selected: list[str]
    metrics: list[MetricResult]
    usage: UsageSummary | None = None
    clinician_review: ClinicianReview = ClinicianReview()


class MetricSummary(_Strict):
    name: NonEmpty
    numerator: int
    denominator: int
    score: float | None
    cases_measured: int


class UsageTotals(_Strict):
    cases: int
    model_calls_per_case: float
    tokens_per_case: float
    cost_micro_usd_per_case: float | None = None  # None: nothing was priced


class EvaluationReport(_Strict):
    schema_version: Literal["evaluation_report.v1"] = "evaluation_report.v1"
    generated_by: Literal["offline_scripted_provider"] = "offline_scripted_provider"
    ground_truth_provenance: Literal["synthetic_engineer_authored"] = "synthetic_engineer_authored"
    clinically_validated: Literal[False] = False
    # Always empty here: no capability claim is made by this harness.
    capability_claims: list[str] = []
    evidence_required_for_benchmarked: list[str] = list(EVIDENCE_REQUIRED_FOR_BENCHMARKED)
    limitations: list[str]
    cases: list[CaseResult]
    summary: list[MetricSummary]
    usage_totals: UsageTotals | None = None
