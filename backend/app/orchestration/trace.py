"""trace.v1: from any patient-visible statement down to the page it rests on, and the gate that enforces it.

Chain:  report statement -> synthesis item -> claim (verification) -> specialist finding -> fact -> document,
page and a bounded quote. Questions, timeline events, cross-review rows and comparison rows resolve the same way.

Deterministic and read-only: built from stored artifacts, nothing is invented and nothing is a model. The gate
(`enforce`) removes from the patient report every non-template statement whose chain does not end in a verified fact
(or, for a non-factual statement, does not resolve cleanly). Uncertainty and conflict are carried on the nodes.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.docintel.contracts import MAX_SNIPPET_CHARS
from app.docintel.normalize import NormalizedFact
from app.orchestration import report as report_module
from app.orchestration.contracts import CaseContext
from app.orchestration.journey_models import JourneyAnalysis
from app.orchestration.wire import make
from app.schemas.common import ExternalSource, SourceRef
from app.schemas.comparison import Comparison
from app.schemas.cross_review import CrossReviewData, MatrixPerspective
from app.schemas.evidence import Claim
from app.schemas.questions import Question
from app.schemas.report import PatientReport
from app.schemas.specialist_report import SpecialistReport
from app.schemas.synthesis import Synthesis
from app.schemas.trace import TRACE_SCHEMA_VERSION, Trace, TraceNode

MAX_DEPTH = 6


@dataclass(frozen=True, slots=True)
class TraceSources:
    contexts: Sequence[CaseContext]  # one per run that contributes facts (the baseline, and a second opinion)
    reports: Sequence[SpecialistReport] = ()
    claims: Sequence[Claim] = ()
    cross: CrossReviewData | None = None
    synthesis: Synthesis | None = None
    questions: Sequence[Question] = ()
    comparison: Comparison | None = None
    journey: JourneyAnalysis | None = None
    # Every reference a specialist or a claim may cite (retrieved passages and the specialists' knowledge packs). A cited
    # id that is in none of these still does not resolve, so an invented source is untraceable exactly as before.
    references: Sequence[ExternalSource] = ()


_ALIAS_PREFIXES = ("ev_", "med_", "test_", "fact_")


def _bare(identifier: str) -> str:
    """A fact id, with any alias a report line uses for it (evidence, medicine, test, fact) removed."""
    for prefix in _ALIAS_PREFIXES:
        if identifier.startswith(prefix):
            return identifier.removeprefix(prefix)
    return identifier


class Tracer:
    def __init__(self, sources: TraceSources) -> None:
        s = sources
        self.facts = {f.fact_id: f for c in s.contexts for f in c.facts}
        self.events = {
            e.id: e for c in s.contexts for e in [*c.timeline_detail.events, *c.timeline_detail.undated]
        }
        self.findings = {
            f"persp_{r.specialist}_{f.id}": (r, f)
            for r in s.reports
            for f in [*r.findings, *r.considerations]
        }
        self.reports = {r.id: r for r in s.reports}
        self.by_specialist = {r.specialist: r for r in s.reports}
        # Specialist-local parts of a report, under the globally unique ids the reviewer cites them by.
        self.uncertainties = {
            f"unc_{r.specialist}_{u.id}": (r, u) for r in s.reports for u in r.uncertainties
        }
        self.missing = {f"miss_{r.specialist}_{m.id}": (r, m) for r in s.reports for m in r.missing_info}
        self.claims = {c.id: c for c in s.claims}
        self.synthesis = {i.id: i for i in s.synthesis.items} if s.synthesis else {}
        self.rows = {r.id: r for r in s.cross.rows} if s.cross else {}
        self.questions = {q.id: q for q in s.questions}
        self.comparison = {r.id: r for r in s.comparison.rows} if s.comparison else {}
        self.journey = {n.id: n for n in s.journey.nodes} if s.journey else {}
        self.references = {r.id: r for r in s.references}

    # ── resolution ──
    def resolve(
        self,
        item_id: str,
        depth: int = 0,
        seen: frozenset[str] = frozenset(),
        dangling: list[str] | None = None,
    ) -> TraceNode | None:
        if depth > MAX_DEPTH or item_id in seen:
            return None
        trail = seen | {item_id}

        def kids(ids: Sequence[str]) -> list[TraceNode]:
            out: list[TraceNode] = []
            for x in ids:
                node = self.resolve(x, depth + 1, trail, dangling)
                if node is None:
                    if dangling is not None:
                        dangling.append(x)
                else:
                    out.append(node)
            return out

        if item_id in self.journey:
            n = self.journey[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="synthesis",
                text=n.text,
                kind=n.kind,
                flag=n.flag,
                label="Built from your records and the reviews",
                children=kids(n.derived_from),
            )
        if item_id in self.findings:
            r, f = self.findings[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="specialist",
                text=f.statement,
                kind=f.kind,
                label=f"{r.name} perspective",
                children=kids([*f.fact_refs, *(f.source_ids or [])]),
            )
        if item_id in self.uncertainties:
            r, u = self.uncertainties[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="specialist",
                text=u.text,
                kind="interpretation",
                flag="uncertain",
                label=f"{r.name} perspective",
                children=[],
            )
        if item_id in self.missing:
            r, m = self.missing[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="specialist",
                text=f"{m.item}. {m.why_it_matters}".strip(),
                kind="interpretation",
                flag="missing",
                label=f"{r.name} perspective",
                children=[],
            )
        if item_id in self.synthesis:
            i = self.synthesis[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="synthesis",
                text=i.text,
                kind=i.kind,
                flag=i.flag,
                label="AI review summary item",
                children=kids(i.derived_from),
            )
        if item_id in self.claims:
            c = self.claims[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="verification",
                text=c.text,
                kind=c.kind,
                status=c.status,
                label="Claim removed before the report" if c.removed else "Claim check",
                children=[*kids(c.patient_fact_ids), *kids(c.external_source_ids)],
            )
        if item_id in self.events:
            e = self.events[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="timeline",
                text=e.title,
                kind="patient_fact",
                flag="disagreement" if e.conflicts else ("uncertain" if e.uncertain else None),
                label="Timeline event",
                children=kids(e.fact_ids),
            )
        if item_id.startswith("gap_") and f"tl_{item_id[4:]}" in self.events:
            e = self.events[f"tl_{item_id[4:]}"]
            return make(
                TraceNode,
                id=item_id,
                level="timeline",
                text=f"{e.title} has no readable date, so it is not placed on the timeline.",
                kind="interpretation",
                flag="missing",
                label="Timeline check",
                children=kids(e.fact_ids),
            )
        if item_id in self.reports:
            r = self.reports[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="specialist",
                text=f"{r.name} perspective (v{r.version}). {r.confidence.reason}",
                kind="interpretation",
                flag="uncertain" if r.status != "complete" else None,
                label=r.name,
                children=[],
            )
        if item_id in self.rows:
            row = self.rows[item_id]
            nodes: list[TraceNode] = []
            for x in row.item_ids:
                found = self.resolve(x, depth + 1, trail, None)
                if found is not None:
                    nodes.append(found)
                    continue
                local = self._local(row.perspectives, x, depth + 1, trail, dangling)
                if local:
                    nodes.extend(local)
                elif dangling is not None:
                    dangling.append(x)
            return make(
                TraceNode,
                id=item_id,
                level="matrix",
                text=f"{row.topic}. {row.summary}",
                kind="interpretation",
                flag="disagreement"
                if row.relationship in ("disagreement", "medication_conflict")
                else ("missing" if row.relationship == "missing_info" else None),
                label="Cross-review",
                children=nodes,
            )
        if item_id in self.questions:
            q = self.questions[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="question",
                text=q.text,
                kind="interpretation",
                label="Question",
                children=kids(q.linked_item_ids),
            )
        if item_id in self.comparison:
            c2 = self.comparison[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="comparison",
                text=f"{c2.topic}. A: {c2.opinion_a} B: {c2.opinion_b}",
                kind="interpretation",
                flag="uncertain"
                if c2.relationship == "unresolved"
                else ("disagreement" if c2.relationship == "differs" else None),
                label="Comparison",
                children=kids([*c2.evidence_a, *c2.evidence_b, *c2.item_ids]),
            )
        if item_id in self.references:
            ref = self.references[item_id]
            return make(
                TraceNode,
                id=item_id,
                level="evidence_source",
                text=ref.title,
                kind="external_evidence",
                label="Reference evidence",
                external_source=ref,
                children=[],
            )
        # A report line about a medicine is the fact itself under another id.
        fact = self.facts.get(_bare(item_id))
        if fact is not None:
            return self._fact_node(item_id, fact)
        return None

    def _local(
        self,
        perspectives: Sequence[MatrixPerspective],
        local_id: str,
        depth: int,
        trail: frozenset[str],
        dangling: list[str] | None,
    ) -> list[TraceNode]:
        """A bare id a cross-review row cites (a finding, a contradiction, a missing item, a medicine concern) is
        local to each perspective on the row; it resolves to that perspective's own part, one node per perspective."""
        out: list[TraceNode] = []
        for p in perspectives:
            r = self.by_specialist.get(p.specialist)
            if r is None:
                continue
            label = f"{r.name} perspective"
            finding = next((f for f in [*r.findings, *r.considerations] if f.id == local_id), None)
            if finding is not None:
                node = self.resolve(f"persp_{r.specialist}_{finding.id}", depth, trail, dangling)
                if node is not None:
                    out.append(node)
                continue
            con = next((c for c in r.contradictions if c.id == local_id), None)
            if con is not None:
                kids: list[TraceNode] = []
                for x in con.between:
                    child = self.resolve(x, depth + 1, trail, None) or next(
                        iter(self._local(perspectives, x, depth + 1, trail, None)), None
                    )
                    if child is not None:
                        kids.append(child)
                out.append(
                    make(
                        TraceNode,
                        id=f"con_{r.specialist}_{con.id}",
                        level="specialist",
                        text=con.description,
                        kind="interpretation",
                        flag="disagreement",
                        label=label,
                        children=kids,
                    )
                )
                continue
            gap = next((m for m in r.missing_info if m.id == local_id), None)
            if gap is not None:
                out.append(self.resolve(f"miss_{r.specialist}_{gap.id}", depth, trail, dangling))  # type: ignore[arg-type]
                continue
            concern = next(
                (
                    c
                    for c in ((r.extensions or {}).get("medication_review") or {}).get("concerns", [])
                    if isinstance(c, dict) and c.get("id") == local_id
                ),
                None,
            )
            if concern is not None:
                kids = [
                    n
                    for n in (self.resolve(x, depth + 1, trail, None) for x in concern.get("fact_refs", []))
                    if n
                ]
                out.append(
                    make(
                        TraceNode,
                        id=f"med_{r.specialist}_{local_id}",
                        level="specialist",
                        text=str(concern.get("statement", "")) or "A medicine concern",
                        kind="interpretation",
                        label=label,
                        children=kids,
                    )
                )
        return out

    @staticmethod
    def _fact_node(item_id: str, fact: NormalizedFact) -> TraceNode:
        return make(
            TraceNode,
            id=item_id,
            level="fact",
            text=fact.label,
            kind="patient_fact",
            flag="disagreement" if fact.conflicts else ("uncertain" if fact.uncertainty else None),
            label="Fact from your records",
            source=make(
                SourceRef, doc_id=fact.doc_id, page=fact.page, section=fact.section, snippet=fact.snippet
            ),
            children=[],
        )

    def trace(self, item_id: str) -> Trace | None:
        node = self.resolve(item_id)
        if node is None:
            return None
        return Trace(schema_version=TRACE_SCHEMA_VERSION, item_id=item_id, root=node)  # type: ignore[arg-type]

    # ── the gate ──
    def problem(self, item_id: str, kind: str) -> str | None:
        """None when the statement is traceable; otherwise a fixed reason code (never text)."""
        dangling: list[str] = []
        node = self.resolve(item_id, dangling=dangling)
        if node is None:
            return "untraceable_unknown_id"
        if dangling:
            return "untraceable_dangling_reference"
        facts: list[TraceNode] = []
        sources = 0

        def walk(n: TraceNode) -> None:
            nonlocal sources
            if n.level == "fact":
                facts.append(n)
            if n.level == "evidence_source":
                sources += 1
            for child in n.children:
                walk(child)

        walk(node)
        for f in facts:
            known = self.facts.get(_bare(f.id))
            quote = f.source.snippet if f.source else ""
            if known is None or not known.verified or not quote or len(quote) > MAX_SNIPPET_CHARS:
                return "untraceable_fact_unverified"
        if kind == "patient_fact" and not facts:
            return "untraceable_no_fact"
        if kind == "external_evidence" and not sources:
            return "untraceable_no_source"
        return None


def fact_ids(trace: Trace | None) -> set[str]:
    """The fact ids a trace ends in (any alias prefix removed)."""
    if trace is None:
        return set()
    out: set[str] = set()

    def walk(node: TraceNode) -> None:
        if node.level == "fact":
            out.add(_bare(node.id))
        for child in node.children:
            walk(child)

    walk(trace.root)
    return out


def enforce(report: PatientReport, tracer: Tracer) -> tuple[PatientReport, dict[str, int]]:
    """The report without any non-template statement that cannot be traced, and how many were removed per reason.
    A section left empty gets its fixed honest note, never a hole."""
    removed: dict[str, int] = {}
    sections = []
    for section in report.sections:
        kept = []
        for item in section.items:
            if item.kind == "template":
                kept.append(item)
                continue
            reason = "untraceable_no_id" if not item.id else tracer.problem(item.id, item.kind)
            if reason is None:
                kept.append(item)
            else:
                removed[reason] = removed.get(reason, 0) + 1
        if not kept and section.number in report_module.EMPTY_NOTES:
            kept = [report_module.empty_note(section.number)]
        sections.append(section.model_copy(update={"items": kept}))
    return report.model_copy(update={"sections": sections}), removed
