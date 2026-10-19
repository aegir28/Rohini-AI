"""What a person confirmed, corrected or rejected on the evidence shown from their own prescription.

Pure code (no database): the typed corrections, the "current" state derived from an append-only list of
events, and the one place where a reviewed PRINTED LINE may become a medication fact (marks never do; see
mark_guard.py).
"""

import re
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints, model_validator

from app.casemodel.build import FactIn
from app.docintel.evidence import AnnotationType
from app.docintel.evidence_stage import EvidenceBundle
from app.schemas.common import WireModel

CONTRACT_VERSION = "prescription-evidence.v1"
ItemKind = Literal["mark", "line"]
Action = Literal["confirm", "correct", "reject"]
ReviewStatus = Literal["unreviewed", "confirmed", "corrected", "rejected"]
_STATUS: dict[str, ReviewStatus] = {"confirm": "confirmed", "correct": "corrected", "reject": "rejected"}
# Frequencies a person may type: the usual Indian shorthand or plain words, never a free instruction.
FREQUENCY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 /+.-]{0,29}$")


class LineCorrection(WireModel):
    """The typed fields of a corrected printed line. Only these; no free text."""

    medicine_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)] | None
    ) = None
    strength: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)] | None = (
        None
    )
    frequency: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)] | None
    ) = None
    duration_days: Annotated[int, Field(ge=1, le=365)] | None = None

    @model_validator(mode="after")
    def at_least_one_valid(self) -> "LineCorrection":
        if not any((self.medicine_name, self.strength, self.frequency, self.duration_days)):
            raise ValueError("a correction needs at least one field")
        if self.frequency is not None and not FREQUENCY.fullmatch(self.frequency):
            raise ValueError("frequency must be short shorthand such as BD, TDS or 1-0-1")
        return self


class MarkCorrection(WireModel):
    """A mark may only be re-typed (what kind of mark it is); it has no medication field."""

    annotation_type: AnnotationType


@dataclass(frozen=True)
class Event:
    document_id: str
    item_kind: str
    item_id: str
    version: int
    action: str
    corrected: dict[str, Any]
    run_id: str | None = None


def latest(events: list[Event]) -> dict[tuple[str, str, str], Event]:
    """The newest event per item: the "current" review. The original extraction is never overwritten."""
    out: dict[tuple[str, str, str], Event] = {}
    for e in events:
        key = (e.document_id, e.item_kind, e.item_id)
        if key not in out or e.version > out[key].version:
            out[key] = e
    return out


def status_of(event: Event | None) -> ReviewStatus:
    return "unreviewed" if event is None else _STATUS[event.action]


def item_ids(bundle: EvidenceBundle) -> dict[str, set[str]]:
    """The ids a review may point at, per kind, from the stored evidence."""
    lines: set[str] = set()
    marks: set[str] = set()
    if bundle.evidence is not None:
        for p in bundle.evidence.pages:
            lines |= {s.id for s in p.printed_ocr}
            marks |= {a.id for a in p.annotations}
    return {"line": lines, "mark": marks}


def line_text(bundle: EvidenceBundle, item_id: str) -> str | None:
    if bundle.evidence is None:
        return None
    for p in bundle.evidence.pages:
        for s in p.printed_ocr:
            if s.id == item_id:
                return s.text
    return None


def _quote(c: LineCorrection) -> str:
    parts = [
        c.medicine_name or "",
        c.strength or "",
        c.frequency or "",
        f"x {c.duration_days} days" if c.duration_days else "",
    ]
    return "Tab " + " ".join(p for p in parts if p)


def _split_strength(strength: str | None) -> tuple[str | None, str | None]:
    if not strength:
        return None, None
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z%/]{1,10})?\s*", strength)
    return (m.group(1), m.group(2)) if m else (strength, None)


def _without_line_medicines(facts: list[FactIn], doc_id: str, line: str) -> list[FactIn]:
    """The facts minus the medication facts of this document whose medicine name appears in the line."""
    return [
        f
        for f in facts
        if not (
            f.category == "medication"
            and f.doc_id == doc_id
            and len(f.label) >= 4
            and f.label.lower() in line
        )
    ]


def apply_to_facts(
    facts: list[FactIn], events: list[Event], bundles: dict[str, EvidenceBundle]
) -> list[FactIn]:
    """The facts after the person's review of PRINTED LINES (never of marks):

    * a rejected line removes the medication facts read from that line (same document, name found in it);
    * a corrected line adds one medication fact built from the typed fields (the person's own review);
    * a confirmed line changes nothing (the extraction already says it).
    The added fact goes through the same code as any other (registry lookup, schedule parsing, course
    end date)."""
    out = list(facts)
    for (doc_id, kind, item_id), ev in latest(events).items():
        if kind != "line" or doc_id not in bundles:
            continue
        text = (line_text(bundles[doc_id], item_id) or "").lower()
        if ev.action == "reject" and text:
            out = [
                f
                for f in out
                if not (
                    f.category == "medication"
                    and f.doc_id == doc_id
                    and len(f.label) >= 4
                    and f.label.lower() in text
                )
            ]
        elif ev.action == "correct":
            c = LineCorrection.model_validate(ev.corrected)
            name = c.medicine_name or ""
            if name:
                out = [
                    f
                    for f in out
                    if not (
                        f.category == "medication"
                        and f.doc_id == doc_id
                        and len(f.label) >= 4
                        and f.label.lower() in text
                    )
                ]
                value, unit = _split_strength(c.strength)
                out.append(
                    FactIn(
                        fact_id=f"ur_{item_id}"[:64],
                        doc_id=doc_id,
                        page=1,
                        quote=_quote(c),
                        category="medication",
                        label=name,
                        value=value,
                        unit=unit,
                        certainty="documented",
                        confidence=1.0,
                        read_by="both",
                    )
                )
    return out
