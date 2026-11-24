"""What one specialist is given: the structured case, never a raw PDF.

The case itself is always complete (nothing is filtered out of a specialist's view of the patient's record, so no
perspective can be starved of a fact it needs). What is scoped to the specialty is the *derived* material: the
timeline, the uncertainties, the contradictions and the facts to look at first. A specialty names the sections it
cares about in its registry entry (`context_requirements`); nothing here names a specialty.

Medicines and allergies are always treated as relevant: they matter to every perspective.
"""

from collections.abc import Sequence
from typing import Any, Literal

from pydantic import Field

from app.agents.contracts import AgentSpec, CaseSection
from app.docintel.normalize import FactConflict
from app.docintel.timeline import TimelineEvent
from app.evidence.index import StructuredEvidenceIndex
from app.orchestration.contracts import CaseContext, DocumentBrief, FactNote
from app.schemas.case import CaseV1, MissingInformation
from app.schemas.common import Id, WireModel

_ALWAYS: tuple[CaseSection, ...] = ("medications", "allergies")


class SpecialistContext(WireModel):
    schema_version: Literal["specialist_context.v1"] = "specialist_context.v1"
    specialist: Id
    case: CaseV1  # complete, de-identified, structured
    documents: list[DocumentBrief]  # what was uploaded and how readable it is; no document content
    priority_sections: list[CaseSection]  # the sections this specialty asked for that actually have content
    missing_sections: list[CaseSection]  # asked for but empty: reported, never filled in
    priority_fact_ids: list[Id]
    timeline: list[TimelineEvent]  # dated events for the priority facts, oldest first
    undated: list[TimelineEvent]  # priority facts with no readable date
    uncertainties: list[FactNote]
    conflicts: list[FactConflict]  # kept as found; neither side is chosen
    missing_information: list[MissingInformation]
    evidence_ids: list[Id] = Field(default_factory=list)  # every citable id (ev_<fact id>)


def section_fact_ids(case: CaseV1, section: CaseSection) -> list[str]:
    """The fact ids a case section is built from (sections without facts, such as demographics, give none)."""
    inv = case.investigations
    items: dict[str, Sequence[Any]] = {
        "symptoms": case.symptoms,
        "diagnoses": case.diagnoses,
        "history": case.history,
        "allergies": case.allergies,
        "medications": case.medications,
        "labs": inv.labs,
        "imaging": inv.imaging,
        "ecg": inv.ecg,
        "pathology": inv.pathology,
        "procedures": case.procedures,
        "surgeries": case.surgeries,
        "treatment_history": case.treatment_history,
        "recommendations": case.recommendations,
    }
    return [i.fact_ref for i in items.get(section, ())]


def _is_baseline(spec: AgentSpec) -> bool:
    """The broad baseline perspective (selected by the `always` signal) is shown every conflict in the record, not
    only those in its own sections. A disagreement in a section no selected specialist looks at (for example two
    dates for one past operation) would otherwise reach nobody once routed mode drops the specialists who do."""
    return any(t.signal == "always" for t in spec.triggers)


def build_specialist_context(ctx: CaseContext, spec: AgentSpec) -> SpecialistContext:
    wanted = list(dict.fromkeys([*spec.context_requirements, *_ALWAYS]))
    present = [s for s in wanted if section_fact_ids(ctx.case, s)]
    required_missing = [
        s for s in spec.context_requirements if s not in {"demographics", "proposed"} and s not in present
    ]
    priority = list(dict.fromkeys(i for s in present for i in section_fact_ids(ctx.case, s)))
    if not spec.context_requirements:  # a specialty that named no sections looks at everything
        priority = [f.fact_id for f in ctx.facts]
    index = StructuredEvidenceIndex(ctx.facts, ctx.conflicts)
    events = index.timeline_events(priority)
    ids = set(priority)
    return SpecialistContext(
        specialist=spec.id,
        case=ctx.case,
        documents=ctx.documents,
        priority_sections=present,
        missing_sections=required_missing,
        priority_fact_ids=priority,
        timeline=[e for e in events if e.date.known],
        undated=[e for e in events if not e.date.known],
        uncertainties=[n for n in ctx.uncertainties if n.fact_id in ids],
        conflicts=ctx.conflicts if _is_baseline(spec) else index.conflicts_for(priority),
        missing_information=[
            *ctx.case.missing_information,
            *(
                MissingInformation(
                    item=f"No {s.replace('_', ' ')} found in the record",
                    why_matters="This perspective looks at it, and nothing was documented.",
                )
                for s in required_missing
            ),
        ],
        evidence_ids=[e.id for e in ctx.evidence_index],
    )


def render_segments(sc: SpecialistContext) -> list[tuple[str, str]]:
    """(label, text) blocks for the prompt, in a fixed order. Plain lines, each pointing at fact ids."""

    def when(e: TimelineEvent) -> str:
        d = e.date
        bits = [d.text or "undated", f"[{d.precision}]"]
        if d.uncertain:
            bits.append("approximate")
        if e.conflicts:
            bits.append("conflicting records: " + ", ".join(e.conflicts))
        return " ".join(bits)

    timeline = "\n".join(
        f"{when(e)} | {e.category} | {e.title} | facts {', '.join(e.fact_ids)}" for e in sc.timeline
    )
    undated = "\n".join(
        f"undated | {e.category} | {e.title} | facts {', '.join(e.fact_ids)}" for e in sc.undated
    )
    return [
        ("TIMELINE (oldest first; dates exactly as documented)", timeline or "(no dated events)"),
        ("UNDATED EVENTS (not placed on the timeline)", undated or "(none)"),
        ("UNCERTAINTIES", "\n".join(f"{n.fact_id}: {n.text}" for n in sc.uncertainties) or "(none recorded)"),
        (
            "CONFLICTING RECORDS (both sides kept; do not choose one)",
            "\n".join(
                f"{c.id} [{c.kind}] facts {', '.join(c.fact_ids)}: {c.description}" for c in sc.conflicts
            )
            or "(none found)",
        ),
        (
            "MISSING INFORMATION",
            "\n".join(f"{m.item} ({m.why_matters})" for m in sc.missing_information) or "(none recorded)",
        ),
        (
            "PRIORITY FOR THIS PERSPECTIVE",
            f"sections: {', '.join(sc.priority_sections) or '(none)'}; facts: {', '.join(sc.priority_fact_ids) or '(none)'}",
        ),
    ]
