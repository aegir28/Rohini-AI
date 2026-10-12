"""Turns the pipeline's own artifacts (verified facts, page text, image evidence) into the case model's inputs.

Only facts whose trail to a page was verified are used. A fact the person wrote about themselves keeps that origin
(`is_own`). An image keeps its observations as observations: they become `ai_observed` entities, never facts."""

import re
from collections.abc import Mapping, Sequence

from app.casemodel.build import FactIn, SourceDoc
from app.casemodel.classify import classify
from app.docintel.contracts import DocumentText
from app.docintel.normalize import LabDetail, MedicationDetail, NormalizedFact
from app.orchestration.image_evidence import ImageEvidence
from app.orchestration.own_description import OWN_DESCRIPTION_ID, is_own_description

_CONF = {"high": 0.9, "moderate": 0.7, "low": 0.4}
_IMAGE_TYPES = {"xray", "ct", "mri", "ultrasound", "wound", "skin"}
_DECLARED: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"lab|blood|pathology_report|urine", re.I), "lab"),
    (re.compile(r"prescription|rx", re.I), "prescription"),
    (re.compile(r"discharge", re.I), "discharge"),
    (re.compile(r"imaging|radiolog|x-?ray|scan|ultrasound|mri|ct", re.I), "imaging_report"),
    (re.compile(r"note|consult|clinic|summary|letter", re.I), "note"),
)


def _declared_kind(doc_type: str | None) -> str | None:
    for pattern, kind in _DECLARED:
        if doc_type and pattern.search(doc_type):
            return kind
    return None


def _mark_lines(img: ImageEvidence) -> list[str]:
    """What the image has printed on it, as the short lines the document reader understands. No name is ever here:
    only initials, the date, the number of views and the side marker."""
    m = img.marks
    if m is None:
        return []
    lines = []
    if m.name_initials:
        lines.append(f"Name: {m.name_initials}")
    if m.date_text:
        lines.append(f"Date: {m.date_text}")
    if m.views_visible:
        lines.append(f"{m.views_visible} views")
    if m.side_marker in ("right", "left"):
        lines.append(f"{m.side_marker.capitalize()} side marker")
    return lines


def _split_packet(pages: Sequence[str]) -> list[tuple[str, list[int]]] | None:
    """Group the pages of a multi-page file by kind when they are plainly different documents; else None.

    Consecutive pages of the same kind stay together. A page that matches no kind joins the document before it."""
    if len(pages) < 2:
        return None
    kinds = [classify(p) for p in pages]
    if len({k for k in kinds if k != "other"}) < 2:
        return None
    groups: list[tuple[str, list[int]]] = []
    for i, k in enumerate(kinds):
        if groups and (k == "other" or groups[-1][0] == k):
            groups[-1][1].append(i)
        else:
            groups.append((k if k != "other" else "note", [i]))
    return groups


def _precision(p: str) -> str:
    return p if p in ("day", "month", "year") else ("approx" if p == "range" else "unknown")


def sources(
    facts: Sequence[NormalizedFact],
    texts: Mapping[str, DocumentText],
    doc_types: Mapping[str, str],
    images: Sequence[ImageEvidence],
) -> tuple[list[SourceDoc], list[FactIn], str]:
    """(documents, facts, the person's own words). Documents with no readable text and no image are left out."""
    by_doc = {i.doc_id: i for i in images if i.status == "ok"}
    docs: list[SourceDoc] = []
    remap: dict[tuple[str, int], tuple[str, int]] = {}
    own_text = ""
    for doc_id, text in texts.items():
        pages = [p.text for p in sorted(text.pages, key=lambda p: p.page) if p.has_text_layer]
        if is_own_description(doc_id):
            own_text = "\n".join(pages)
            continue
        img = by_doc.get(doc_id)
        if img is not None and img.image_type in _IMAGE_TYPES:
            docs.append(
                SourceDoc(
                    doc_id=doc_id,
                    kind="image",
                    pages=[*pages, "\n".join(_mark_lines(img))],
                    image_type=img.image_type,
                    label=img.image_id,
                    observations=[(o.text, _CONF.get(o.confidence, 0.4)) for o in img.observations],
                )
            )
            continue
        body = "\n".join(pages)
        if img is not None and img.image_type == "prescription_photo":
            # A photographed prescription is a prescription whatever the upload said it was (never radiology).
            docs.append(SourceDoc(doc_id=doc_id, kind="prescription", pages=pages))
            continue
        parts = _split_packet(pages)
        if parts is not None:
            # One file that holds several different documents (a note, a report, a lab sheet ...): each group of
            # pages is read as its own document, and a fact follows its page to the new document.
            for n, (kind, numbers) in enumerate(parts, start=1):
                sub = f"{doc_id}~{n}"
                docs.append(SourceDoc(doc_id=sub, kind=kind, pages=[pages[i] for i in numbers]))
                for pos, i in enumerate(numbers, start=1):
                    remap[(doc_id, i + 1)] = (sub, pos)
            continue
        docs.append(
            SourceDoc(doc_id=doc_id, kind=classify(body, _declared_kind(doc_types.get(doc_id))), pages=pages)
        )
    # An image with no stored text page still takes part, through what the vision stage observed
    seen = {d.doc_id for d in docs}
    for doc_id, img in by_doc.items():
        if doc_id not in seen and img.image_type in _IMAGE_TYPES:
            docs.append(
                SourceDoc(
                    doc_id=doc_id,
                    kind="image",
                    pages=["\n".join(_mark_lines(img))],
                    image_type=img.image_type,
                    label=img.image_id,
                    observations=[(o.text, _CONF.get(o.confidence, 0.4)) for o in img.observations],
                )
            )
    out: list[FactIn] = []
    for f in facts:
        if not f.verified:
            continue
        value, unit, label = f.value, f.unit, f.label
        start = end = None
        d = f.detail
        if isinstance(d, MedicationDetail):
            label, value, unit = d.name, d.dose or f.value, d.unit or f.unit
            start = d.start.start if d.start else None
            end = d.stop.start if d.stop else None
        elif isinstance(d, LabDetail):
            label, value, unit = d.test, d.value or f.value, d.unit or f.unit
        doc_id, page = remap.get((f.doc_id, f.page), (f.doc_id, f.page))
        out.append(
            FactIn(
                fact_id=f.fact_id,
                doc_id=doc_id,
                page=page,
                quote=f.snippet,
                category=f.category,
                label=label,
                value=value,
                unit=unit,
                date_iso=f.date.start,
                date_text=f.date.text,
                date_precision=_precision(f.date.precision),
                certainty=f.certainty,
                confidence=_CONF.get(f.extraction.confidence, 0.4),
                is_own=f.doc_id == OWN_DESCRIPTION_ID,
                start_iso=start,
                end_iso=end,
            )
        )
    return docs, out, own_text
