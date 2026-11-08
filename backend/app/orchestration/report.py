"""The patient report (report.v2): twelve sections that follow the patient's journey, assembled deterministically.

Nothing is invented here. Every non-template item is a journey node (which carries the ids it rests on) or a question
that is linked to nodes; section text for anything unavailable is a fixed honest note. The journey was built from the
verified case, the specialist artifacts and the synthesis (`journey.py`); model-written text was linted when it
entered the synthesis, and the final report is linted again as a whole (`lint_document`) and its reading level is
measured, so an unsafe or too-hard report is caught before anyone sees it.

  1 Case summary                          7 Specialist review
  2 What the records actually show        8 Important issues to discuss (high / medium / low)
  3 Current medication review             9 Questions for your current doctor
  4 Tests already performed              10 Questions for a second-opinion doctor
  5 Missing information / tests          11 Evidence and sources
  6 Symptoms and current treatment       12 Uncertainty and safety
"""

import re
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime

from app.orchestration.contracts import RunSummary
from app.orchestration.journey_models import JourneyAnalysis, JourneyNode
from app.orchestration.wire import make
from app.safety.output_lint import lint_document
from app.safety.readability import grade_level
from app.schemas.questions import Question
from app.schemas.report import (
    REPORT_SCHEMA_VERSION,
    PatientReport,
    ReportItem,
    ReportSection,
    ReportSectionType,
)

DISCLAIMER = (
    "This report helps you prepare for a conversation with a doctor. It was made by AI from the information you "
    "shared. It is not a diagnosis and not medical advice, and it is not a doctor's opinion. Do not start, "
    "stop or change any medicine because of this report. Talk to a doctor who knows you."
)
_EMPTY: dict[int, str] = {
    1: "There was not enough in your records or your description to write a summary.",
    2: "No other findings were found in your uploaded records.",
    3: "No medicine details were available in your records or your description, so whether a medicine is safe or helping cannot be assessed yet.",
    4: "No test results were found in your records.",
    5: "No missing information was identified.",
    6: "Your records and your description do not mention symptoms or a treatment plan to compare.",
    7: "No perspective completed, so there is nothing to show here.",
    8: "No important issues to discuss were found from the information available.",
    9: "No questions for your current doctor were generated.",
    10: "No questions for a second-opinion doctor were generated.",
    11: "No sources were available for this report.",
}
# The same sections when the person added no record or image: nothing was uploaded, so nothing was "found".
_EMPTY_TEXT_ONLY: dict[int, str] = {
    2: "No records or images were added, so there are no other findings to show.",
    4: "No records were added, so there are no test results to show.",
}
_TYPES: dict[int, ReportSectionType] = {
    1: "bullets",
    2: "bullets",
    3: "medicines",
    4: "tests",
    5: "missing",
    6: "bullets",
    7: "specialists",
    8: "priorities",
    9: "questions",
    10: "questions",
    11: "references",
    12: "disclaimer",
}
CANNOT_DETERMINE = (
    "Rohini AI can only work from the records and the description you gave. Where they are silent, this report says "
    "so and does not fill the gap. It cannot say whether a medicine or a dose is right for you."
)
BACKGROUND_NOTE = (
    "The short explanations of what a test is for come from Rohini AI's general background list. They are not "
    "findings about you."
)
_PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}
MAX_ISSUES_SHOWN = 14


def _note(text: str, flag: str | None = None) -> ReportItem:
    extra = {"flag": flag} if flag else {}
    return make(ReportItem, text=text, kind="template", evidence_ids=[], **extra)


# Public names for the gate in trace.py (a section it empties gets the same honest note as one built empty).
def empty_note(number: int) -> ReportItem:
    return _note(_EMPTY[number])


def _item(node: JourneyNode) -> ReportItem:
    meta = dict(node.meta)
    if node.priority:
        meta["priority"] = node.priority
    extra: dict[str, object] = {}
    if node.flag:
        extra["flag"] = node.flag
    return make(
        ReportItem,
        id=node.id,
        text=node.text,
        kind=node.kind,
        evidence_ids=list(node.derived_from) or [node.id],
        meta=meta or None,
        **extra,
    )


def _not_checked_note(names: Sequence[str], *, medicines: bool) -> str:
    text = (
        "These parts of the review could not be completed, so they were NOT checked and are not included: "
        + ", ".join(names)
        + "."
    )
    if medicines:
        text += " Your medicines were not reviewed for safety."
    return (
        text
        + " This report does not cover them. Please ask your doctor or pharmacist about anything they would have looked at."
    )


def assemble_report(
    *,
    report_id: str,
    case_id: str,
    run_id: str,
    journey: JourneyAnalysis,
    questions: list[Question],
    summary: RunSummary,
    now: datetime | None = None,
) -> PatientReport:
    buckets: dict[int, list[ReportItem]] = {n: [] for n in range(1, 13)}
    for node in journey.nodes:
        buckets[node.section].append(_item(node))
    # Priorities read high -> low, and the list stays short enough to act on.
    buckets[8].sort(key=lambda i: _PRIORITY_RANK.get((i.meta or {}).get("priority", "medium"), 1))
    buckets[8] = buckets[8][:MAX_ISSUES_SHOWN]
    for q in questions:
        n = 9 if q.audience == "current_doctor" else 10
        buckets[n].append(
            make(
                ReportItem,
                id=q.id,
                text=q.text,
                kind="interpretation",
                evidence_ids=list(q.linked_item_ids),
                meta={"priority": str(q.priority), "category": q.category},
            )
        )
    # A perspective that could not be completed is never hidden.
    unavailable_outcomes = [o for o in journey.outcomes if o.outcome == "unable_to_complete"]
    unable = [o.name for o in unavailable_outcomes]
    if unable:
        # Said where the perspectives are listed AND where the report states its limits, in plain words: the part was
        # NOT checked, so the report must never read as if it had been.
        note = _not_checked_note(
            unable, medicines=any(o.specialist == "medication_safety" for o in unavailable_outcomes)
        )
        buckets[7].append(_note(note, flag="uncertain"))
        buckets[12].append(_note(note, flag="uncertain"))
    buckets[11].append(_note(BACKGROUND_NOTE))
    if summary.unreadable_documents:
        buckets[12].append(
            _note(
                f"{summary.unreadable_documents} of your documents could not be read (they are images "
                "without readable text), so nothing from them is included.",
                flag="missing",
            )
        )
    # Records and images are optional: with none added, the report rests on the person's own words and says so.
    only_description = (
        not any((i.meta or {}).get("doc_id") not in (None, "own_description") for i in buckets[11])
        and not summary.unreadable_documents
    )
    if summary.facts_not_verified:
        n = summary.facts_not_verified
        detail = "detail" if n == 1 else "details"
        caution = (
            f"{n} {detail} read from your documents could not be matched word for word to the page, so "
            f"{'it was' if n == 1 else 'they were'} left out of this report. A test, medicine or date shown as "
            "not found may still be in your documents. Please check the originals."
        )
        buckets[12].append(_note(caution, flag="missing"))
        buckets[5].insert(0, _note(caution, flag="missing"))
    if summary.missing_info_branch:
        buckets[12].append(
            _note(
                "This report rests only on what you wrote. No records or images were added, so it is limited."
                if only_description
                else "Few details could be read from your records, so this report is limited.",
                "missing",
            )
        )
    buckets[12] = [_note(CANNOT_DETERMINE), *buckets[12], _note(DISCLAIMER)]

    sections: list[ReportSection] = []
    for n in range(1, 13):
        items = buckets[n]
        if not items and n in _EMPTY:
            items = [_note(_EMPTY_TEXT_ONLY.get(n, _EMPTY[n]) if only_description else _EMPTY[n])]
        sections.append(
            make(
                ReportSection,
                number=n,
                type=_TYPES[n],
                items=items,
                question_audience="current_doctor"
                if n == 9
                else "second_opinion_doctor"
                if n == 10
                else None,
            )
        )
    stamp = (now or datetime.now(UTC)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return PatientReport(
        schema_version=REPORT_SCHEMA_VERSION,  # type: ignore[arg-type]
        id=report_id,
        case_id=case_id,
        run_id=run_id,
        generated_at=stamp,
        sections=sections,
    )


def report_safety(report: PatientReport) -> list[str]:
    """Violation codes (never text) found when the whole report is linted."""
    return sorted({v.rule for _, v in lint_document(report.model_dump(mode="json"))})


# What a card shows besides its main sentence: all of it is read by the person, so all of it is graded.
_SHOWN_META = (
    "reason",
    "missing",
    "related_results",
    "points_raised",
    "note",
    "why",
    "relation",
    "decision",
    "question",
)


# Statements copied from a document (an imaging finding, a procedure or recommendation the record names) keep the
# record's wording, so, like the names of medicines and tests, they are not graded for how hard they are to read.
_QUOTED_ROLES = frozenset({"imaging_report", "key_finding", "record_statement"})


def _sentence_of(text: str) -> str:
    return text if text.rstrip().endswith((".", "!", "?")) else text + "."


def _terms(report: PatientReport) -> re.Pattern[str] | None:
    """The names of the medicines and tests in this person's own records. They are copied from the record and cannot
    be reworded, so they do not count towards how hard the wording is to read (the limits themselves are unchanged)."""
    names = {
        v.strip()
        for s in report.sections
        for i in s.items
        for key in ("medicine", "test")
        if (v := (i.meta or {}).get(key))
    }
    names = {n for n in names if len(n) > 2}
    if not names:
        return None
    ordered = sorted(names, key=len, reverse=True)
    return re.compile("|".join(re.escape(n) for n in ordered), re.I)


def _prose(items: Iterable[ReportItem], terms: re.Pattern[str] | None = None) -> str:
    """The sentences of a section. A bare term ("Metformin", "HbA1c") is a label in a list, not prose: with no
    sentence end it would be scored as one endless sentence, so only items of at least five words count. The
    explanatory fields of a card (why it matters, what is missing) are prose too."""
    parts: list[str] = []
    for i in items:
        if i.kind == "template":
            continue
        if (i.meta or {}).get("role") in _QUOTED_ROLES:
            continue  # a finding quoted from the person's own report: it cannot be reworded, like a medicine name
        if len(i.text.split()) >= 5:
            parts.append(_sentence_of(i.text))
        for key in _SHOWN_META:
            value = (i.meta or {}).get(key)
            if value and len(value.split()) >= 5:
                parts.append(_sentence_of(value))
    text = " ".join(parts)
    return terms.sub("it", text) if terms else text


# The patient's questions for a clinician (9, 10) are written to be read aloud to a clinician and are long on purpose:
# they connect what happened, the symptoms, the finding and the decision wanted. They are not graded for reading level
# (section 12 is the disclaimer). Everything else is.
READING_EXEMPT = frozenset({9, 10, 12})


def reading_findings(report: PatientReport, max_grade: float, max_section_grade: float) -> list[str]:
    """Codes for every readability requirement the report misses (empty = it meets them)."""
    out: list[str] = []
    if report_grade(report) > max_grade:
        out.append("reading_level_above_target")
    for section in report.sections:
        if section.number in READING_EXEMPT:
            continue
        if grade_level(_prose(section.items, _terms(report))) > max_section_grade:
            out.append(f"section_{section.number}_above_limit")
    return out


def reading_diagnostics(report: PatientReport) -> dict[str, float]:
    """Numbers only, for logs: the whole report's grade and each section's (`s<N>`, 19 is the disclaimer and is not
    graded). No text. Used to see WHICH requirement `reading_findings` tripped and by how much."""
    out: dict[str, float] = {"overall": report_grade(report)}
    for section in report.sections:
        if section.number not in READING_EXEMPT:
            out[f"s{section.number}"] = grade_level(_prose(section.items, _terms(report)))
    return out


NEEDS_REVIEW_NOTE = (
    "This report has been marked for review: some of its wording is harder to read than we aim for. "
    "A person should check it with you before you rely on it."
)


QUALITY_REVIEW_NOTE = (
    "This report has been marked for review: an automatic quality check found something a person should look at. "
    "A person should check it with you before you rely on it."
)


def mark_review_status(report: PatientReport, reasons: list[str]) -> PatientReport:
    """`ready` when there is no reason; otherwise `needs_review` with the reasons and a plain note in the
    disclaimer section. The medical content is not touched."""
    if not reasons:
        return report.model_copy(update={"review_status": "ready", "review_reasons": None})
    notes = []
    if any(not r.startswith("quality_") for r in reasons):
        notes.append(_note(NEEDS_REVIEW_NOTE))
    if any(r.startswith("quality_") for r in reasons):
        notes.append(_note(QUALITY_REVIEW_NOTE))
    sections = [
        s.model_copy(update={"items": [*s.items, *notes]}) if s.number == 12 else s for s in report.sections
    ]
    return report.model_copy(
        update={"sections": sections, "review_status": "needs_review", "review_reasons": reasons}
    )


def report_grade(report: PatientReport) -> float:
    return grade_level(
        _prose(
            (i for s in report.sections if s.number not in READING_EXEMPT for i in s.items), _terms(report)
        )
    )


EMPTY_NOTES = _EMPTY
