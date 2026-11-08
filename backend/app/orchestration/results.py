"""Reading a finished run's results: the stored artifacts, parsed back into their versioned contracts, and the
projections the person's screens use.

Nothing here computes anything clinical. It loads what the pipeline stored (under the owner's RLS, see `reader.py`),
validates it against the same models that wrote it, and reshapes it to the wire contracts the frontend already has.
An artifact that no longer validates is treated as not available (and logged by code only), never served raw.
"""

import logging
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, cast

from pydantic import ValidationError

from app.casemodel import knowledge
from app.docintel.timeline import TimelineEvent as EvidenceEvent
from app.orchestration import claimcheck
from app.orchestration.contracts import (
    CaseContext,
    ClaimCheckArtifact,
    ReferenceEvidenceArtifact,
    RoutingArtifact,
    SpecialistArtifact,
    SynthesisArtifact,
    VerificationArtifact,
)
from app.orchestration.journey_models import JourneyAnalysis
from app.orchestration.trace import TraceSources
from app.orchestration.wire import make
from app.schemas.common import ExternalSource
from app.schemas.comparison import Comparison
from app.schemas.cross_review import CrossReviewData
from app.schemas.evidence import Claim, EvidenceData
from app.schemas.perspectives import PerspectivesData
from app.schemas.questions import Question
from app.schemas.report import PatientReport
from app.schemas.routing import RoutingPlan
from app.schemas.specialist_report import SpecialistReport
from app.schemas.synthesis import Synthesis
from app.schemas.timeline import TimelineData, TimelineEvent, TimelineGap

logger = logging.getLogger("advisorai.results")

# The artifact kinds each read needs, so a request loads only what it must.
KINDS_FOR = {
    "timeline": {"case_context"},
    "perspectives": {"routing_plan", "specialist"},
    "evidence": {"verification", "claim_check"},
    "cross-review": {"cross_review"},
    "synthesis": {"synthesis"},
    "questions": {"questions"},
    "report": {"report", "journey"},
    "case-report": {"case_report"},
    "comparison": {"comparison"},
    "trace": {
        "case_context",
        "specialist",
        "verification",
        "claim_check",
        "cross_review",
        "synthesis",
        "questions",
        "comparison",
        "journey",
        "reference_evidence",
        "specialist_references",
    },
}


@dataclass(slots=True)
class RunResults:
    run_id: uuid.UUID
    case_id: uuid.UUID
    definition: str
    context: CaseContext | None = None
    routing: RoutingPlan | None = None
    reports: list[SpecialistReport] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)
    claim_check: ClaimCheckArtifact | None = None
    cross: CrossReviewData | None = None
    synthesis: Synthesis | None = None
    questions: list[Question] = field(default_factory=list)
    report: PatientReport | None = None
    journey: JourneyAnalysis | None = None
    comparison: Comparison | None = None
    references: list[ExternalSource] = field(default_factory=list)  # retrieved passages a finding may cite
    case_report: dict[str, Any] | None = None  # case_report.v3: plain JSON, checked by the safety guard
    # question id -> (status, note): the person's own edits, kept apart from the AI artifacts.
    states: dict[str, tuple[str, str | None]] = field(default_factory=dict)


def parse_results(
    run_id: uuid.UUID,
    case_id: uuid.UUID,
    definition: str,
    rows: Sequence[tuple[str, str, str, Mapping[str, object]]],
) -> RunResults:
    """Rows are (kind, key, status, payload). Anything that does not validate is left out."""
    out = RunResults(run_id, case_id, definition)
    for kind, _key, status, payload in sorted(rows, key=lambda r: (r[0], r[1])):
        try:
            match kind:
                case "case_context":
                    out.context = CaseContext.model_validate(payload)
                case "routing_plan":
                    out.routing = RoutingArtifact.model_validate(payload).plan
                case "specialist" if status == "ok":
                    art = SpecialistArtifact.model_validate(payload)
                    if art.report is not None:
                        out.reports.append(art.report)
                case "verification":
                    claims = VerificationArtifact.model_validate(payload).claims
                    out.claims = claimcheck.apply(claims, out.claim_check) if out.claim_check else claims
                case "claim_check":  # sorts before "verification", so it is known when the claims are read
                    out.claim_check = ClaimCheckArtifact.model_validate(payload)
                case "cross_review":
                    out.cross = CrossReviewData.model_validate(payload)
                case "synthesis":
                    out.synthesis = SynthesisArtifact.model_validate(payload).synthesis
                case "questions":
                    out.questions = [
                        Question.model_validate(q) for q in cast(list[object], payload.get("questions", []))
                    ]
                case "report":
                    out.report = PatientReport.model_validate(payload)
                case "journey":
                    out.journey = JourneyAnalysis.model_validate(payload)
                case "comparison":
                    out.comparison = Comparison.model_validate(payload)
                case "reference_evidence" | "specialist_references":
                    out.references += ReferenceEvidenceArtifact.model_validate(payload).sources
                case "case_report":
                    out.case_report = dict(payload)
        except ValidationError:
            logger.warning("result artifact not readable", extra={"kind": kind, "code": "artifact_invalid"})
    return out


# ── projections ─────────────────────────────────────────────────────────────────────────────────────
def with_states(
    questions: Sequence[Question], states: Mapping[str, tuple[str, str | None]]
) -> list[Question]:
    """The AI's questions with the person's own status and note laid over them (the artifact is not changed)."""
    merged = []
    for q in questions:
        state = states.get(q.id)
        if state is None:
            merged.append(q)
            continue
        status, note = state
        merged.append(q.model_copy(update={"status": status, "note": note}))
    return merged


def _event_precision(e: EvidenceEvent) -> str:
    d = e.date
    if d.uncertain or d.precision in ("year", "range"):
        return "approx"
    return "month" if d.precision == "month" else "day"


def timeline_data(ctx: CaseContext) -> TimelineData:
    """The evidence layer's timeline as the person's timeline. A month, a year, a range or an approximate date is
    never presented as an exact day; a finding with no readable date is a gap, never placed on the line."""
    detail = ctx.timeline_detail
    quotes = {f.fact_id: f.snippet for f in ctx.facts}
    conflicts = {c.id: c for c in ctx.conflicts}
    events: list[TimelineEvent] = []
    for e in detail.events:
        fact_id = e.fact_ids[0]
        note = ""
        if e.date.precision == "range":
            note = f"From {e.date.start} to {e.date.end}. "
        elif _event_precision(e) == "approx":
            note = f"Date as written in your records: {e.date.text}. "
        first = next((conflicts[c] for c in e.conflicts if c in conflicts), None)
        events.append(
            make(
                TimelineEvent,
                id=e.id,
                date=e.date.start,
                precision=_event_precision(e),
                title=e.title,
                detail=note + quotes.get(fact_id, e.title),
                fact_id=fact_id,
                conflict=first.description if first else None,
            )
        )
    if not detail.events and not detail.undated:  # a context stored before the evidence layer existed
        events = [
            TimelineEvent(
                id=t.id,
                date=t.date,
                precision="day",
                title=t.title,
                detail=t.title,
                fact_id=t.fact_id,
            )
            for t in ctx.timeline
        ]
    gaps: list[TimelineGap] = []
    checks = [
        "Dates are shown as your records give them. Approximate, month-only and range dates are marked."
    ]
    if detail.undated:
        if events:
            gaps = [
                TimelineGap(
                    id=f"gap_{e.fact_ids[0]}",
                    after_event_id=events[-1].id,
                    text=f"{e.title} has no readable date, so it is not placed on the timeline.",
                )
                for e in detail.undated
            ]
        else:
            checks.append(
                f"{len(detail.undated)} finding(s) have no readable date and are not placed on a timeline."
            )
    if ctx.conflicts:
        checks.append(
            f"{len(ctx.conflicts)} difference(s) between your records were found and kept side by side."
        )
    return TimelineData(events=events, gaps=gaps, checks=checks)


def perspectives_data(results: RunResults) -> PerspectivesData | None:
    if results.routing is None:
        return None
    return PerspectivesData(routing=results.routing, reports=results.reports)


def evidence_data(results: RunResults) -> EvidenceData | None:
    """The claims the reviewer checked, including the ones removed (people see what was filtered out). There is no
    external reference corpus yet, so no external source is ever listed."""
    if not results.claims and results.synthesis is None and results.context is None:
        return None
    return EvidenceData(claims=results.claims, sources=[])


def _references(results: RunResults) -> list[ExternalSource]:
    """The references a finding of this run may cite: the retrieved passages, then each reporting specialist's pack."""
    found: dict[str, ExternalSource] = {s.id: s for s in results.references}
    for r in results.reports:
        for s in knowledge.sources_for(r.specialist):
            found.setdefault(s.id, s)
    return list(found.values())


def trace_sources(primary: RunResults, second: RunResults | None = None) -> TraceSources:
    if second is not None:
        return TraceSources(
            contexts=[c for c in (second.context, primary.context) if c is not None],
            reports=primary.reports,
            claims=primary.claims,
            cross=primary.cross,
            synthesis=primary.synthesis,
            questions=primary.questions,
            comparison=second.comparison,
            journey=primary.journey,
            references=_references(primary),
        )
    return TraceSources(
        contexts=[primary.context] if primary.context else [],
        reports=primary.reports,
        claims=primary.claims,
        cross=primary.cross,
        synthesis=primary.synthesis,
        questions=primary.questions,
        journey=primary.journey,
        references=_references(primary),
    )
