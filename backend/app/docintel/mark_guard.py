"""Marks on a prescription are OBSERVATIONS, never medication facts.

A tick, cross, circle, underline or strike-through seen on a page may be shown to the person and
reviewed. It must never change, add, remove or override a medicine, dose, frequency, duration or
instruction, and it is never evidence that a medicine was taken, skipped or stopped. The only thing a
mark can become is a neutral note for the doctor.

This module is the single place marks leave the evidence layer toward anything the person reads:
  * `MarkNote` has no medicine, dose, frequency or duration field, so a note cannot carry one;
  * `notes_for` writes only fixed, adherence-free wording;
  * `assert_inert` refuses a note that would claim what the patient did or that a medicine changed;
  * `evidence_review.facts_from_reviews` only ever turns reviews of PRINTED LINES into facts.
"""

import re
from typing import Literal

from app.docintel.evidence_stage import EvidenceBundle
from app.schemas.common import Id, WireModel

# Wording that would claim what the patient did (or that the prescription changed); never allowed in a note.
ADHERENCE_WORDS = re.compile(
    r"\b(took|taken|taking|stopp?ed|skipp?ed|missed|discontinu\w*|adher\w*|complian\w*|consumed|cancel+ed|"
    r"started|changed|increased|decreased)\b",
    re.I,
)
NOTE_TEXT = "A line on your prescription appears marked. Ask your doctor whether it still applies."
# Only these marks, when they sit on a printed line, deserve a note; the rest are shown without one.
NOTE_TYPES = frozenset({"strike_through", "cross", "circle", "handwritten_correction"})


class MarkNote(WireModel):
    """A neutral reminder to ask the doctor; it has no medicine, dose, frequency or duration field."""

    kind: Literal["ask_doctor_about_marked_line"] = "ask_doctor_about_marked_line"
    annotation_id: Id
    page: int
    text: str


def notes_for(bundle: EvidenceBundle) -> list[MarkNote]:
    """At most one neutral note per marked printed line (no medicine name, no adherence wording)."""
    if bundle.evidence is None:
        return []
    notes: list[MarkNote] = []
    seen_rows: set[str] = set()
    for page in bundle.evidence.pages:
        for a in page.annotations:
            if (
                a.annotation_type not in NOTE_TYPES
                or a.association_state != "assigned"
                or not a.medication_row_id
            ):
                continue
            if a.medication_row_id in seen_rows:
                continue
            seen_rows.add(a.medication_row_id)
            notes.append(MarkNote(annotation_id=a.id, page=a.page, text=NOTE_TEXT))
    return notes


def assert_inert(notes: list[MarkNote]) -> None:
    """Raise if a note says what the patient did or that a medicine changed. Cheap enough to run on
    every response."""
    for n in notes:
        if ADHERENCE_WORDS.search(n.text):
            raise ValueError("a mark note must not claim adherence or a change")
