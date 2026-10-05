"""The patient report as a PDF, built only from stored, verified, structured results.

Nothing here reads a document or runs a model: it renders the report the person already sees (the 19
sections in their eight calm groups), their questions with the status they set, the second-opinion
comparison when there is one, and for every statement the documents and pages it came from (resolved through
the same trace the evidence drawer uses). The product statement, the prototype notice and the disclaimer are
always included."""

from collections.abc import Callable, Mapping

from app.orchestration.results import RunResults, trace_sources
from app.orchestration.trace import Tracer
from app.reports.pdf import PdfDocument
from app.schemas.common import SourceRef
from app.schemas.trace import TraceNode

PRODUCT_STATEMENT = (
    "AdvisorAI helps you prepare for a conversation with a doctor. It is not a doctor and does not diagnose, "
    "prescribe or give treatment advice."
)
PROTOTYPE_NOTICE = "Demo / Prototype - do not upload real medical information. All data shown is fictional."

# The same grouping the app shows (frontend REPORT_GROUPS), so the PDF reads like the screen.
GROUPS: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("Your case, simplified", (1,)),
    ("What your reports show", (2, 3)),
    ("What your doctors have documented", (4, 5, 6, 7, 8)),
    ("What is uncertain", (9, 10, 11, 17)),
    ("Where information differs", (12, 13, 14)),
    ("What to ask your doctors", (15, 16)),
    ("Evidence and sources", (18,)),
    ("Safety information", (19,)),
)
_STATUS = {
    "unanswered": "not answered yet",
    "answered": "answered",
    "partially_answered": "partly answered",
    "not_asked": "not asked",
}
_RELATIONSHIP = {
    "agreement": "Both opinions agree",
    "differs": "The opinions differ",
    "new": "New information in the second opinion",
    "changed": "A changed recommendation",
    "unresolved": "Still unresolved",
}


def _walk(node: TraceNode) -> list[TraceNode]:
    return [node, *[n for c in node.children for n in _walk(c)]]


def _source_text(ref: SourceRef, titles: Mapping[str, str]) -> str:
    return f"{titles.get(ref.doc_id, 'a document')}, page {ref.page}"


def build_patient_pdf(
    results: RunResults,
    titles: Mapping[str, str],
    *,
    comparison_results: RunResults | None = None,
    case_code: str | None = None,
) -> bytes:
    """`results` must hold the report; questions and their states are read from it. `titles` maps document ids
    to the person's own document names. Raises ValueError when there is no report to print."""
    report = results.report
    if report is None:
        raise ValueError("no report to print")
    tracer = Tracer(trace_sources(results))

    def sources(item_id: str | None) -> str:
        if not item_id:
            return ""
        trace = tracer.trace(item_id)
        if trace is None:
            return ""
        found = {
            (n.source.doc_id, n.source.page): n.source for n in _walk(trace.root) if n.source is not None
        }
        refs = [_source_text(found[k], titles) for k in sorted(found)]
        return ("Sources: " + "; ".join(refs)) if refs else ""

    pdf = PdfDocument(
        title="AdvisorAI case preparation report", footer="AdvisorAI - prototype with fictional data"
    )
    pdf.heading("AdvisorAI case preparation report", 1)
    pdf.paragraph(PRODUCT_STATEMENT, bold=True)
    pdf.paragraph(PROTOTYPE_NOTICE)
    if case_code:
        pdf.paragraph(f"Case {case_code}")
    pdf.paragraph(f"Prepared from the records you uploaded. Generated {report.generated_at}.")
    if report.review_status == "needs_review":
        pdf.paragraph(
            "This report is marked for review: some of its wording is harder to read than we aim for. "
            "Please go through it with a person before you rely on it.",
            bold=True,
        )

    by_number = {s.number: s for s in report.sections}
    for title, numbers in GROUPS:
        sections = [by_number[n] for n in numbers if n in by_number and by_number[n].items]
        if not sections:
            continue
        pdf.heading(title, 2)
        for section in sections:
            for item in section.items:
                pdf.bullet(item.text)
                src = sources(item.id)
                if src:
                    pdf.paragraph(src, size=8.5, indent=18.0)

    questions = results.questions
    if questions:
        pdf.heading("Your questions", 2)
        for audience, label in (
            ("current_doctor", "For your current doctor"),
            ("second_opinion_doctor", "For a second-opinion doctor"),
        ):
            chosen = [q for q in questions if q.audience == audience]
            if not chosen:
                continue
            pdf.paragraph(label, bold=True)
            for q in sorted(chosen, key=lambda x: x.priority):
                status, note = results.states.get(q.id, (q.status, q.note))
                line = f"{q.text} ({_STATUS.get(status, status)})"
                pdf.bullet(line)
                if note:
                    pdf.paragraph(f"Your note: {note}", size=8.5, indent=18.0)

    comparison = None if comparison_results is None else comparison_results.comparison
    if comparison is not None and comparison.rows:
        pdf.heading("Comparing the two opinions", 2)
        pdf.paragraph(
            "This is a side-by-side view to help you prepare questions. "
            "It does not say which opinion is better."
        )
        for row in comparison.rows:
            pdf.paragraph(f"{row.topic} - {_RELATIONSHIP.get(row.relationship, row.relationship)}", bold=True)
            pdf.bullet(f"{comparison.opinion_a_label}: {row.opinion_a}")
            pdf.bullet(f"{comparison.opinion_b_label}: {row.opinion_b}")
        if comparison.next_questions:
            pdf.paragraph("Questions that remain", bold=True)
            for nq in comparison.next_questions:
                pdf.bullet(nq.text)

    pdf.heading("About this report", 2)
    pdf.paragraph(PRODUCT_STATEMENT)
    return pdf.render()


def sources_available(results: RunResults) -> Callable[[str], bool]:
    """For tests: whether a report item resolves to at least one document page."""
    tracer = Tracer(trace_sources(results))

    def has(item_id: str) -> bool:
        trace = tracer.trace(item_id)
        return trace is not None and any(n.source is not None for n in _walk(trace.root))

    return has
