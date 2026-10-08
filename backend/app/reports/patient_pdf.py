"""The patient report as a PDF, built only from stored, verified, structured results.

Nothing here reads a document or runs a model: it renders the report the person already sees (the 12
sections of the patient journey), their questions with the status they set, the second-opinion
comparison when there is one, and for every statement the documents and pages it came from (resolved through
the same trace the evidence drawer uses). The product statement, the prototype notice and the disclaimer are
always included."""

from collections.abc import Callable, Mapping

from app.orchestration.own_description import OWN_DESCRIPTION_TITLE, is_own_description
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

# The twelve sections of report.v2, with the headings the app shows.
HEADINGS: dict[int, str] = {
    1: "Your case summary",
    2: "What your records actually show",
    3: "Your medicines: what the records say",
    4: "Tests already in your records",
    5: "What is missing, and why it matters",
    6: "Your symptoms and your current treatment",
    7: "What the specialist reviews found",
    8: "Important issues to talk about with a doctor",
    9: "Questions for your current doctor",
    10: "Questions for a second-opinion doctor",
    11: "Where this report comes from",
    12: "What cannot be determined, and safety",
}
_PRIORITY_LABEL = {"high": "HIGH", "medium": "MEDIUM", "low": "LOW"}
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
    title = OWN_DESCRIPTION_TITLE if is_own_description(ref.doc_id) else titles.get(ref.doc_id, "a document")
    return f"{title}, page {ref.page}"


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
    # An uploaded image with no name of its own is called by its image id ("Image IMG-001").
    docs = results.context.documents if results.context is not None else []
    titles = {**{d.doc_id: f"Image {d.image_id}" for d in docs if d.image_id}, **titles}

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
        reasons = report.review_reasons or []
        if any(not r.startswith("quality_") for r in reasons) or not reasons:
            pdf.paragraph(
                "This report is marked for review: some of its wording is harder to read than we aim for. "
                "Please go through it with a person before you rely on it.",
                bold=True,
            )
        if any(r.startswith("quality_") for r in reasons):
            pdf.paragraph(
                "This report is marked for review: an automatic quality check found something a person "
                "should look at. Please go through it with a person before you rely on it.",
                bold=True,
            )

    by_number = {s.number: s for s in report.sections}

    def item_sources(item_id: str | None) -> None:
        src = sources(item_id)
        if src:
            pdf.paragraph(src, size=8.5, indent=18.0)

    def write_questions(audience: str) -> None:
        """The questions, with the status and note the person set (their edits are kept apart)."""
        asked = [q for q in results.questions if q.audience == audience]
        if not asked:
            pdf.paragraph("No questions were generated for this section.")
        for q in sorted(asked, key=lambda x: x.priority):
            status, note = results.states.get(q.id, (q.status, q.note))
            pdf.bullet(q.text if status == "not_asked" else f"{q.text} ({_STATUS.get(status, status)})")
            if note:
                pdf.paragraph(f"Your note: {note}", size=8.5, indent=18.0)

    def field_line(label: str, value: str | None) -> None:
        if value:
            pdf.paragraph(f"{label}: {value}", size=10, indent=18.0)

    for number in range(1, 13):
        section = by_number.get(number)
        if section is None:
            continue
        pdf.heading(HEADINGS[number], 2)
        if number in (9, 10):
            write_questions("current_doctor" if number == 9 else "second_opinion_doctor")
        elif number == 3:
            for item in section.items:
                meta = item.meta or {}
                if item.kind == "template":
                    pdf.paragraph(item.text)
                    continue
                pdf.paragraph(item.text.rstrip("."), bold=True)
                field_line("Dose", meta.get("dose"))
                field_line("How often", meta.get("frequency"))
                field_line("How long", meta.get("duration"))
                field_line("Documented reason", meta.get("reason"))
                field_line("Related results", meta.get("related_results"))
                field_line("Missing", meta.get("missing"))
                field_line("Points raised by the reviews", meta.get("points_raised"))
                field_line("Note", meta.get("note"))
                if meta.get("quote"):
                    pdf.paragraph(f'Your record says: "{meta["quote"]}"', size=9, indent=18.0)
                item_sources(item.id)
        elif number == 4:
            for item in section.items:
                meta = item.meta or {}
                if item.kind == "template":
                    pdf.paragraph(item.text)
                    continue
                pdf.paragraph(item.text.rstrip("."), bold=True)
                field_line("Why it is done", meta.get("why"))
                field_line("How it relates to your treatment", meta.get("relation"))
                field_line("Date", meta.get("date"))
                field_line("Marked in the document", meta.get("marked"))
                item_sources(item.id)
        elif number == 5:
            for item in section.items:
                meta = item.meta or {}
                if item.kind == "template":
                    pdf.paragraph(item.text)
                    continue
                pdf.paragraph(item.text.rstrip("."), bold=True)
                field_line("Why it matters", meta.get("why"))
                field_line("What it could affect", meta.get("decision"))
                field_line("Ask your doctor", meta.get("question"))
                field_line("Raised by", meta.get("raised_by"))
        elif number == 7:
            for item in section.items:
                meta = item.meta or {}
                pdf.bullet(item.text)
                if meta.get("by"):
                    pdf.paragraph(f"Raised by: {meta['by']}", size=9, indent=18.0)
                names = meta.get("names", "")
                if names and names.count(",") < 8:  # a long roll-call of "no concern" adds nothing to read
                    pdf.paragraph(f"These perspectives: {names}", size=9, indent=18.0)
                item_sources(item.id)
        elif number == 8:
            for level in ("high", "medium", "low"):
                chosen = [i for i in section.items if (i.meta or {}).get("priority") == level]
                if not chosen:
                    continue
                pdf.paragraph(_PRIORITY_LABEL[level], bold=True)
                for item in chosen:
                    pdf.bullet(item.text)
                    why = (item.meta or {}).get("why")
                    if why:
                        pdf.paragraph(why, size=9, indent=18.0)
            for item in (i for i in section.items if not (i.meta or {}).get("priority")):
                pdf.bullet(item.text)
        elif number == 11:
            for item in section.items:
                text = item.text
                meta = item.meta or {}
                doc = meta.get("doc_id")
                if doc and doc in titles:
                    pages = str(meta.get("pages", ""))
                    text = f"{titles[doc]} ({'pages' if ',' in pages else 'page'} {pages})."
                pdf.bullet(text)
        else:
            for item in section.items:
                pdf.bullet(item.text)
                item_sources(item.id)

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
