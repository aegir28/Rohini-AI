"""The Interim Doctor's two passes.

PASS A (`interim_assessment`) is the independent assessment. It is built from the case context ONLY (the person's
description, the extracted documents, their evidence index) and runs BEFORE any specialist: nothing a specialist says
can be in its input, and the stage graph orders it ahead of the specialist fan-out.

PASS B (`interim_comparison`) runs after the specialist reviews have been verified and synthesised. It receives the
recorded independent assessment, the synthesis items and the execution record of EVERY enabled specialist
(completed, unavailable, failed or never run), and states for each synthesis item whether the evidence supports it,
whether it agrees with the independent assessment, and where it disagrees. Neither side wins by count.

Nothing here invents a finding: a model answer that cites an id the case does not contain loses the citation, and an
unreadable or empty case produces a stated limitation, not content.
"""

import json
from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Literal

from pydantic import Field

from app.orchestration.contracts import ModelOutput, SpecialistArtifact
from app.schemas.common import Id, NonEmpty, WireModel

ASSESSMENT_SCHEMA = "interim_assessment.v1"
COMPARISON_SCHEMA = "interim_comparison.v1"

Support = Literal["supported", "possible", "weak"]
Urgency = Literal["routine", "soon", "urgent_review"]
InfoKind = Literal["missing", "contradictory", "unclear", "unreliable"]
Stance = Literal[
    "agrees", "partially_agrees", "disagrees", "unsupported_by_evidence", "insufficient_information"
]
Independence = Literal["independent_evidence", "same_source", "unclear"]
ExecStatus = Literal["completed", "unavailable", "failed", "not_run"]


class AssessmentFinding(WireModel):
    id: Id
    text: NonEmpty
    kind: Literal["record_fact", "interpretation", "limitation"]
    fact_refs: list[Id] = Field(default_factory=list)


class Differential(WireModel):
    text: NonEmpty
    support: Support
    fact_refs: list[Id] = Field(default_factory=list)


class WarningSign(WireModel):
    text: NonEmpty
    urgency: Urgency
    fact_refs: list[Id] = Field(default_factory=list)


class InfoProblem(WireModel):
    kind: InfoKind
    text: NonEmpty
    fact_refs: list[Id] = Field(default_factory=list)


class SuggestedTest(ModelOutput):
    name: NonEmpty
    reason: NonEmpty
    fact_refs: list[Id] = Field(default_factory=list)


class PossibleCondition(ModelOutput):
    name: NonEmpty
    why: NonEmpty
    confirm: str | None = None


class AssessmentModelOutput(ModelOutput):
    """The ten things the independent assessment must contain (see the module docstring), and three decisions the
    whole case is read for: who to see first, which tests are worth raising, what does not bear on this case."""

    presenting_problem: NonEmpty
    evidence_interpretation: NonEmpty
    findings: list[AssessmentFinding]
    differentials: list[Differential]
    alternative_explanations: list[NonEmpty]
    warning_signs: list[WarningSign]
    information_problems: list[InfoProblem]
    can_conclude: list[NonEmpty]
    cannot_conclude: list[NonEmpty]
    key_questions: list[NonEmpty]
    # Decided from the WHOLE case, never from one keyword. All optional: an older artifact has none of them.
    see_first: str | None = None  # "general physician", "orthopaedic doctor" ...
    see_first_reason: str | None = None
    suggested_tests: list[SuggestedTest] = Field(default_factory=list)
    not_relevant: list[NonEmpty] = Field(
        default_factory=list
    )  # topics, doctors or records that do not bear here
    # The kind of case (analysis_profiles.yaml) and the conditions doctors usually consider (max 4, never a diagnosis).
    case_types: list[str] = Field(default_factory=list, max_length=3)
    possible_conditions: list[PossibleCondition] = Field(default_factory=list, max_length=4)


class InterimAssessmentArtifact(WireModel):
    schema_version: Literal["interim_assessment.v1"]
    status: Literal["ok", "unavailable"]
    reason_code: str | None = None
    # Always True: this artifact is written from the case context alone, before any specialist result exists.
    built_without_specialist_output: bool = True
    assessment: AssessmentModelOutput | None = None
    # Citations removed because the case has no such fact, and findings demoted from "record fact" to
    # "interpretation" because they kept no valid citation.
    citations_removed: int = 0
    findings_demoted: int = 0


class ExecutionRecord(WireModel):
    specialist: Id
    name: NonEmpty
    status: ExecStatus
    reason_code: str | None = None
    finding_count: int = 0


class ItemStance(WireModel):
    item_id: Id
    stance: Stance
    reasoning: NonEmpty
    fact_refs: list[Id] = Field(default_factory=list)
    independence: Independence = "unclear"


class AssessmentRevision(WireModel):
    text: NonEmpty
    reason: NonEmpty


class Unresolved(WireModel):
    text: NonEmpty
    what_would_resolve: NonEmpty


class ComparisonModelOutput(ModelOutput):
    stances: list[ItemStance]
    revisions: list[AssessmentRevision]
    unresolved: list[Unresolved]


class InterimComparisonArtifact(WireModel):
    schema_version: Literal["interim_comparison.v1"]
    status: Literal["ok", "unavailable"]
    reason_code: str | None = None
    # The execution record of EVERY enabled specialist, as passed to the Interim Doctor.
    execution: list[ExecutionRecord]
    comparison: ComparisonModelOutput | None = None
    stances_dropped: int = 0
    # Synthesis items whose chunk of the reconciliation could not be answered (so they have no stance). 0 = complete.
    items_unreconciled: int = 0


# ── Pass A ──────────────────────────────────────────────────────────────────────────────────────────
def validate_assessment(
    out: AssessmentModelOutput, fact_ids: Collection[str]
) -> tuple[AssessmentModelOutput, int, int]:
    """Keep only citations the case really contains. A "record fact" that keeps no citation is an
    interpretation (never a claim about the record without a source). Returns (cleaned, removed, demoted)."""
    known = set(fact_ids)
    removed = demoted = 0

    def keep(refs: list[str]) -> list[str]:
        nonlocal removed
        good = [r for r in dict.fromkeys(refs) if r in known]
        removed += len(refs) - len(good)
        return good

    findings: list[AssessmentFinding] = []
    for f in out.findings:
        refs = keep(f.fact_refs)
        kind = f.kind
        if kind == "record_fact" and not refs:
            kind, demoted = "interpretation", demoted + 1
        findings.append(f.model_copy(update={"fact_refs": refs, "kind": kind}))
    cleaned = out.model_copy(
        update={
            "findings": findings,
            "differentials": [
                d.model_copy(update={"fact_refs": keep(d.fact_refs)}) for d in out.differentials
            ],
            "warning_signs": [
                w.model_copy(update={"fact_refs": keep(w.fact_refs)}) for w in out.warning_signs
            ],
            "information_problems": [
                p.model_copy(update={"fact_refs": keep(p.fact_refs)}) for p in out.information_problems
            ],
        }
    )
    return cleaned, removed, demoted


def unavailable_assessment(reason: str) -> InterimAssessmentArtifact:
    return InterimAssessmentArtifact(
        schema_version="interim_assessment.v1", status="unavailable", reason_code=reason
    )


# ── Pass B ──────────────────────────────────────────────────────────────────────────────────────────
def execution_records(
    enabled: Sequence[tuple[str, str]], artifacts: Iterable[SpecialistArtifact]
) -> list[ExecutionRecord]:
    """One record per enabled specialist, in registry order. A specialist with no stored artifact is `not_run`;
    one that did not produce a usable report keeps its reason. Nothing is marked completed unless it has a report."""
    by_id = {a.agent_id: a for a in artifacts}
    out: list[ExecutionRecord] = []
    for sid, name in enabled:
        art = by_id.get(sid)
        if art is None:
            out.append(ExecutionRecord(specialist=sid, name=name, status="not_run", reason_code="no_result"))
        elif art.status == "ok" and art.report is not None:
            out.append(
                ExecutionRecord(
                    specialist=sid,
                    name=name,
                    status="completed",
                    finding_count=len(art.report.findings),
                )
            )
        elif art.status == "skipped":
            out.append(
                ExecutionRecord(specialist=sid, name=name, status="not_run", reason_code=art.reason_code)
            )
        else:
            out.append(
                ExecutionRecord(
                    specialist=sid,
                    name=name,
                    status="failed" if art.status == "failed" else "unavailable",
                    reason_code=art.reason_code or "no_usable_report",
                )
            )
    return out


def validate_comparison(
    out: ComparisonModelOutput, item_ids: Collection[str], fact_ids: Collection[str]
) -> tuple[ComparisonModelOutput, int]:
    """Stances may only be about real synthesis items, once each, with real citations."""
    items, facts = set(item_ids), set(fact_ids)
    seen: set[str] = set()
    kept: list[ItemStance] = []
    dropped = 0
    for s in out.stances:
        if s.item_id not in items or s.item_id in seen:
            dropped += 1
            continue
        seen.add(s.item_id)
        kept.append(s.model_copy(update={"fact_refs": [r for r in dict.fromkeys(s.fact_refs) if r in facts]}))
    return out.model_copy(update={"stances": kept}), dropped


def comparison_body(
    assessment: InterimAssessmentArtifact,
    items: Sequence[Mapping[str, object]],
    execution: Sequence[ExecutionRecord],
) -> str:
    """The Pass B input: the recorded independent assessment, EVERY specialist's execution record, and the
    synthesis items. Compact JSON; the assessment is clearly labelled as the Interim Doctor's own."""
    return json.dumps(
        {
            "your_independent_assessment": (
                assessment.assessment.model_dump(mode="json")
                if assessment.assessment is not None
                else {"unavailable": assessment.reason_code}
            ),
            "specialist_execution": [e.model_dump(mode="json", exclude_none=True) for e in execution],
            "synthesis_items": list(items),
        },
        ensure_ascii=False,
    )


def merge_comparisons(parts: Sequence[ComparisonModelOutput]) -> ComparisonModelOutput:
    """Join the answers for the chunks of one reconciliation: stances concatenated, revisions and unresolved points
    de-duplicated by their wording (the same point raised in two chunks is one point)."""

    def key(text: str) -> str:
        return " ".join(text.lower().split())

    revisions: dict[str, AssessmentRevision] = {}
    unresolved: dict[str, Unresolved] = {}
    for part in parts:
        for r in part.revisions:
            revisions.setdefault(key(r.text), r)
        for u in part.unresolved:
            unresolved.setdefault(key(u.text), u)
    return ComparisonModelOutput(
        stances=[s for part in parts for s in part.stances],
        revisions=list(revisions.values()),
        unresolved=list(unresolved.values()),
    )


def chunked[T](items: Sequence[T], size: int) -> list[list[T]]:
    return [list(items[i : i + size]) for i in range(0, len(items), size)] or [[]]


def balanced_chunks[T](items: Sequence[T], max_size: int, target_size: int, parallel: int) -> list[list[T]]:
    """The items in order, split into evenly sized chunks for calls that run at the same time.

    A chunk never has more than `max_size` items (the output budget of one call). A small case that would fit in one
    call is still split into up to `parallel` chunks of about `target_size` items, because the time of a call grows with
    what it has to write: three calls of 3-4 stances finish sooner than one call of 10. Every item is in exactly one
    chunk and the order is kept; an empty list is one empty chunk (as `chunked` returns)."""
    n = len(items)
    if n == 0:
        return [[]]
    count = max(-(-n // max_size), min(parallel, -(-n // target_size)))
    count = max(1, min(count, n))
    base, extra = divmod(n, count)
    out: list[list[T]] = []
    start = 0
    for index in range(count):
        size = base + (1 if index < extra else 0)
        out.append(list(items[start : start + size]))
        start += size
    return out


def failed_specialists(execution: Iterable[ExecutionRecord]) -> list[ExecutionRecord]:
    return [e for e in execution if e.status != "completed"]


class StepTrace(WireModel):
    """Time and tokens of one pipeline step, kept in the case trace (artifact kind `step_trace`, key = step).
    Numbers and fixed codes only: no patient or medical content."""

    schema_version: Literal["step_trace.v1"] = "step_trace.v1"
    step: NonEmpty
    status: Literal["ok", "partial", "unavailable"] = "ok"
    reason_code: str | None = None
    budget_seconds: int = 0
    duration_ms: int = 0
    calls: int = 0
    calls_failed: int = 0
    calls_timed_out: int = 0
    tokens_in: int = 0
    cached_in: int = 0
    tokens_out: int = 0
