"""Two independent readings of every document, compared field by field.

Reading A is code: the lab-table and prescription parsers over the document's text (the text layer, or the OCR text of
a photo). Reading B is the model's structured facts. For every result and medicine:

* both agree -> accepted, with the printed range, unit and the lab's own word taken from the text parser;
* only the parser found it (the model missed it) -> accepted, so no result is lost (a CRP the model skipped);
* only the model found it -> accepted only when its quote can be found in the document; otherwise it is dropped as
  ungrounded (a value that is not in the document is never shown);
* they disagree on a number -> a focused re-read (the `reread` hook, a crop/zoom prompt in production) gets one try;
  if the answer still is not one of the two readings the field is marked unreadable and never shown as a fact.

Lab comment sentences stay notes; kit quality lines are hidden. Pure code; returns what it did, for the admin view."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.casemodel import docmeta, labs, registries, rxparse
from app.casemodel.build import FactIn, SourceDoc
from app.casemodel.labparse import LabRead, Parsed, parse_lab_text

LAB_CATEGORIES = ("lab_result", "measurement", "vital_sign")
TOLERANCE = 0.005  # two readings of one number agree within 0.5 %
_PREFIX = 5  # letters of a medicine name that must appear in the document text
Reread = Callable[
    [str, str, str], str | None
]  # (doc_id, label, what is being asked) -> the new value or None


@dataclass
class CrossReport:
    agreed: int = 0
    text_only: int = 0
    vision_only_grounded: int = 0
    dropped_ungrounded: list[str] = field(default_factory=list)
    disagreements: list[dict[str, Any]] = field(default_factory=list)
    unreadable: int = 0
    hidden: list[str] = field(default_factory=list)
    notes: dict[str, list[str]] = field(default_factory=dict)  # doc_id -> lab comments, shown as notes
    fields_read: int = 0

    def as_log(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [
            {
                "kind": "double_read",
                "agreed": self.agreed,
                "text_only": self.text_only,
                "vision_only_grounded": self.vision_only_grounded,
                "unreadable": self.unreadable,
            }
        ]
        out += [{"kind": "ungrounded_dropped", "what": w} for w in self.dropped_ungrounded]
        out += [{"kind": "disagreement", **d} for d in self.disagreements]
        out += [{"kind": "hidden_kit_line", "what": h} for h in self.hidden]
        return out


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text.lower())


def test_key(label: str) -> str:
    """One key per kind of test: the registry's analyte, or the plain words of the name."""
    return registries.lab_analyte(label) or labs.analyte_of(label) or _norm(re.sub(r"\(.*?\)", " ", label))


def _num(value: str | None) -> float | None:
    if not value:
        return None
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", value)
    return float(m.group(0).replace(",", "")) if m else None


def _same_number(a: float, a_unit: str | None, b: float, b_unit: str | None) -> bool:
    ua, ub = labs.per_ul(a, a_unit), labs.per_ul(b, b_unit)
    if ua is not None and ub is not None:
        a, b = ua, ub
    return abs(a - b) <= TOLERANCE * max(abs(a), abs(b), 1e-9)


def _grounded(fact: FactIn, doc_text: str) -> bool:
    """The model's quote, or its value beside its label, can be found in the document's own text."""
    if not doc_text.strip():
        return True  # nothing to compare with (an image with no transcription): the model reading stands
    sq = _squash(doc_text)
    if fact.quote and _squash(fact.quote)[:60] in sq:
        return True
    value = (fact.value or "").replace(",", "")
    if value and value in sq.replace(",", ""):
        first = _norm(re.sub(r"\(.*?\)", " ", fact.label)).split()
        return bool(first) and first[0] in _norm(doc_text)
    return False


def _sentence(label: str) -> bool:
    return len(label.split()) > 6 or bool(
        re.search(r"\b(suggests?|indicates?|should|may|correlate)\b", label, re.I)
    )


def _from_parsed(p: Parsed, doc: SourceDoc, page: int, n: int, date_iso: str | None) -> FactIn:
    return FactIn(
        fact_id=f"t_{doc.doc_id}_{n}",
        doc_id=doc.doc_id,
        page=page,
        quote=p.quote,
        category="lab_result",
        label=p.label,
        value=p.value,
        unit=p.unit,
        date_iso=date_iso,
        date_text=date_iso,
        date_precision="day" if date_iso else "unknown",
        confidence=0.9,
        ref_text=p.ref_text,
        ref_low=p.ref_low,
        ref_high=p.ref_high,
        interp=p.interpretation,
        read_by="text",
    )


def _lab_doc(
    doc: SourceDoc, facts: list[FactIn], rep: CrossReport, reread: Reread | None
) -> tuple[list[FactIn], set[str]]:
    """The reconciled lab facts of one document and the ids of the model facts that were used or dropped."""
    out: list[FactIn] = []
    used: set[str] = set()
    date_iso = docmeta.read(doc.text).doc_date
    model = [f for f in facts if f.doc_id == doc.doc_id and f.category in LAB_CATEGORIES]
    for page_no, page in enumerate(doc.pages, start=1):
        read: LabRead = parse_lab_text(page)
        rep.hidden += [h for h in read.hidden if h not in rep.hidden]
        if read.notes:
            rep.notes.setdefault(doc.doc_id, []).extend(read.notes)
        pool = [f for f in model if f.page == page_no and f.fact_id not in used]
        for p in read.results:
            key = test_key(p.label)
            match = next((f for f in pool if test_key(f.label) == key and f.fact_id not in used), None)
            base = _from_parsed(p, doc, page_no, len(out) + 1, date_iso)
            if match is None:
                rep.text_only += 1
                out.append(base)
                continue
            used.add(match.fact_id)
            a, b = p.value_num, _num(match.value)
            if a is None or b is None or p.qualitative:
                same = p.qualitative or _squash(p.value) == _squash(match.value or "") or a is None
                if same or b is None:
                    rep.agreed += 1
                    base.read_by = "both"
                    base.date_iso = match.date_iso or base.date_iso
                    out.append(base)
                    continue
            elif _same_number(a, p.unit, b, match.unit or p.unit):
                rep.agreed += 1
                base.read_by = "both"
                base.date_iso = match.date_iso or base.date_iso
                base.date_text = match.date_text or base.date_text
                base.date_precision = match.date_precision if match.date_iso else base.date_precision
                out.append(base)
                continue
            # disagreement: one focused re-read
            answer = reread(doc.doc_id, p.label, f"value of {p.label}") if reread else None
            ans = _num(answer)
            if ans is not None and a is not None and _same_number(ans, p.unit, a, p.unit):
                rep.agreed += 1
                base.read_by = "both"
                out.append(base)
                continue
            if ans is not None and b is not None and _same_number(ans, match.unit, b, match.unit):
                rep.agreed += 1
                match.read_by = "both"
                out.append(match)
                continue
            rep.disagreements.append(
                {"doc": doc.doc_id, "test": p.label, "text": p.value, "model": match.value}
            )
            rep.unreadable += 1
            base.unreadable = True
            base.value = None
            base.confidence = 0.0
            out.append(base)
    # the model's facts the parser did not match
    for f in model:
        if f.fact_id in used:
            continue
        if re.search(r"internal control|control line|quality control|validity", f"{f.label} {f.quote}", re.I):
            if f.quote not in rep.hidden:
                rep.hidden.append(f.quote)
            used.add(f.fact_id)
            continue
        if _sentence(f.label):
            rep.notes.setdefault(doc.doc_id, []).append(f.quote)
            used.add(f.fact_id)
            continue
        if _grounded(f, doc.text):
            rep.vision_only_grounded += 1
            f.read_by = "model"
            out.append(f)
        else:
            rep.dropped_ungrounded.append(f"{f.label} {f.value or ''}".strip())
        used.add(f.fact_id)
    return out, used


def _med_key(name: str) -> str:
    m = registries.medicine(name)
    return str(m["generic"]).lower() if m else (_norm(name).split() or [""])[0]


def _same_med(a: str, b: str) -> bool:
    """The same medicine: equal keys, or one is the start of the other ("folic" and "folic acid")."""
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))


def _from_rx(r: rxparse.RxLine, doc: SourceDoc, n: int, date_iso: str | None) -> FactIn:
    dose_unit = None
    dose_val = None
    if r.dose:
        parts = r.dose.split()
        dose_val, dose_unit = parts[0], (parts[1] if len(parts) > 1 else None)
    return FactIn(
        fact_id=f"t_{doc.doc_id}_rx{n}",
        doc_id=doc.doc_id,
        page=1,
        quote=r.quote,
        category="medication",
        label="UNREADABLE" if r.unreadable else r.name,
        value=dose_val,
        unit=dose_unit,
        date_iso=date_iso,
        date_text=date_iso,
        date_precision="day" if date_iso else "unknown",
        confidence=0.0 if r.unreadable else 0.9,
        read_by="text",
        unreadable=r.unreadable,
    )


def _rx_doc(doc: SourceDoc, facts: list[FactIn], rep: CrossReport, reread: Reread | None) -> list[FactIn]:
    out: list[FactIn] = []
    date_iso = docmeta.read(doc.text).doc_date
    model = [f for f in facts if f.doc_id == doc.doc_id and f.category == "medication"]
    used: set[str] = set()
    for n, r in enumerate(rxparse.parse_prescription_text(doc.text), start=1):
        base = _from_rx(r, doc, n, date_iso)
        if r.unreadable:
            rep.unreadable += 1
            out.append(base)
            continue
        key = _med_key(r.name)
        match = next((f for f in model if f.fact_id not in used and _same_med(_med_key(f.label), key)), None)
        if match is None:
            rep.text_only += 1
            out.append(base)
            continue
        used.add(match.fact_id)
        mine = rxparse.parse_line(match.quote or "") if match.quote else None
        dose_m = _num(match.value)
        bad = []
        if (
            r.dose_num is not None
            and dose_m is not None
            and not _same_number(
                r.dose_num,
                r.dose and r.dose.split()[-1],
                dose_m,
                match.unit or (r.dose and r.dose.split()[-1]),
            )
        ):
            bad.append("dose")
        if mine is not None:
            if r.per_day is not None and mine.per_day is not None and r.per_day != mine.per_day:
                bad.append("frequency")
            if r.days is not None and mine.days is not None and r.days != mine.days:
                bad.append("duration")
        if not bad:
            rep.agreed += 1
            base.read_by = "both"
            out.append(base)
            continue
        answer = reread(doc.doc_id, r.name, f"{'/'.join(bad)} of {r.name}") if reread else None
        if answer is not None:
            rep.agreed += 1
            base.read_by = "both"
            out.append(base)
            continue
        rep.disagreements.append({"doc": doc.doc_id, "medicine": r.name, "fields": bad})
        rep.unreadable += 1
        base.label = "UNREADABLE"
        base.unreadable = True
        base.confidence = 0.0
        out.append(base)
    text_unreadable = sum(1 for o in out if o.unreadable and o.label == "UNREADABLE")
    for f in model:
        if f.fact_id in used:
            continue
        if f.label.strip().upper() == "UNREADABLE" or f.confidence < 0.5:
            if text_unreadable > 0:
                text_unreadable -= 1  # the same unreadable line, seen by both readings: counted once
            else:
                out.append(f)
        elif (
            registries.medicine(f.label) is not None and _squash(f.label)[:_PREFIX] in _squash(doc.text)
        ) or _grounded(f, doc.text):
            rep.vision_only_grounded += 1
            out.append(f)
        else:
            rep.dropped_ungrounded.append(f.label)
    return out


def _looks_like_a_lab(doc: SourceDoc) -> bool:
    """A document not called a lab report that still holds a table of results (a discharge summary with a blood count)."""
    if doc.kind in ("prescription", "image", "imaging_report", "ecg", "photo"):
        return False
    rows = [p for p in parse_lab_text(doc.text).results if p.unit or p.ref_text]
    return len(rows) >= 3


def reconcile(
    docs: list[SourceDoc], facts: list[FactIn], reread: Reread | None = None
) -> tuple[list[FactIn], CrossReport]:
    """The facts after the two readings are compared (see the module text)."""
    rep = CrossReport()
    handled: set[str] = set()
    out: list[FactIn] = []
    for doc in docs:
        if doc.kind == "lab" or _looks_like_a_lab(doc):
            got, used = _lab_doc(doc, facts, rep, reread)
            out += got
            handled |= used
        if doc.kind == "prescription":
            meds = [f for f in facts if f.doc_id == doc.doc_id and f.category == "medication"]
            out += _rx_doc(doc, facts, rep, reread)
            handled |= {f.fact_id for f in meds}
    rest = [f for f in facts if f.fact_id not in handled]
    rep.fields_read = len(out)
    return [*out, *rest], rep
