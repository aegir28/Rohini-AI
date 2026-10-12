"""Stage 4, plain code: the case model from the documents' text and the verified facts.

Nothing is invented. A value the text does not state stays None; an unreadable one is the literal "UNREADABLE"; a fact
read by a model from an image is `ai_observed`, the person's own words are `user_reported`, and only what a document
states is `explicit`. Every entity keeps its document, page, quote and confidence."""

import re
from dataclasses import dataclass, field

from app.casemodel import checklist, docmeta
from app.casemodel.entities import (
    UNREADABLE,
    AuthenticityFlag,
    CaseModel,
    Condition,
    Document,
    Event,
    ImagingStudy,
    MedicationStatement,
    Observation,
    Procedure,
    Symptom,
)

_SIGNABLE = {"lab", "imaging_report", "prescription", "discharge", "note"}
_CONF = {"high": 0.9, "moderate": 0.7, "medium": 0.7, "low": 0.4}
_EVENT_INJURY = re.compile(
    r"accident|injur|fall\b|fell\b|crash|collision|trauma|assault|burn|bite|sprain", re.I
)
_EVENT_ONSET = re.compile(r"onset|started|began|since|first noticed|diagnosed", re.I)
_APPROX = re.compile(r"\b(approx\w*|about|around|roughly|estimated|nearly|almost|~)\b", re.I)
_RANGE = re.compile(
    r"(?:ref(?:erence)?\.?(?:\s*range)?|normal|range)?\s*[:(\[]?\s*(?P<lo>\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(?P<hi>\d+(?:\.\d+)?)",
    re.I,
)
_NUM = re.compile(r"-?\d+(?:\.\d+)?")
_GLUCOSE = re.compile(r"glucose|sugar|\bfbs\b|\brbs\b|\bppbs\b", re.I)
_GLUCOSE_CONTEXT = re.compile(
    r"fasting|random|post-?prandial|post meal|\bpp\b|before (?:food|meal)|ogtt", re.I
)
_CONCERN = re.compile(
    r"\b(want|worried|concern(?:ed)?|understand|whether|wonder|afraid|anxious|need to know)\b", re.I
)
_MODALITY_BY_TYPE = {
    "xray": "X-ray",
    "ct": "CT",
    "mri": "MRI",
    "ultrasound": "ultrasound",
    "ecg": "ECG",
    "wound": "photo",
    "skin": "photo",
}


@dataclass
class SourceDoc:
    """One uploaded document or image, as text. For an image, `pages` holds any text read from it (a transcription)
    and `observations` what a model said it appears to show."""

    doc_id: str
    kind: str  # lab | imaging_report | image | prescription | discharge | note | ecg | photo | other
    pages: list[str]
    image_type: str | None = None
    label: str | None = None  # IMG-001
    observations: list[tuple[str, float]] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.pages)


@dataclass
class FactIn:
    fact_id: str
    doc_id: str
    page: int
    quote: str
    category: str  # the NormalizedFact category
    label: str
    value: str | None = None
    unit: str | None = None
    date_iso: str | None = None
    date_text: str | None = None
    date_precision: str = "unknown"
    certainty: str = "documented"
    confidence: float = 0.8
    is_own: bool = False
    start_iso: str | None = None  # medicine start, when the record states it
    end_iso: str | None = None


class _Ids:
    def __init__(self) -> None:
        self.n: dict[str, int] = {}

    def __call__(self, prefix: str) -> str:
        self.n[prefix] = self.n.get(prefix, 0) + 1
        return f"{prefix}_{self.n[prefix]:02d}"


def _num(value: str | None) -> float | None:
    if not value:
        return None
    m = _NUM.search(value.replace(",", ""))
    return float(m.group(0)) if m else None


def _printed_range(
    page_text: str, quote: str, value: float | None
) -> tuple[str | None, float | None, float | None]:
    """The reference range the document prints on the line that holds the result (never a textbook range)."""
    line = next((ln for ln in page_text.splitlines() if quote[:25] and quote[:25] in ln), None)
    if line is None:
        return None, None, None
    for m in _RANGE.finditer(line):
        lo, hi = float(m.group("lo")), float(m.group("hi"))
        if lo < hi and not (value is not None and lo == value and hi == value):
            return m.group(0).strip(" :([").strip(), lo, hi
    return None, None, None


def _status(value: float | None, lo: float | None, hi: float | None) -> str:
    if value is None or lo is None or hi is None:
        return "no_range"
    return "low" if value < lo else "high" if value > hi else "normal"


def build_case(case_id: str, docs: list[SourceDoc], facts: list[FactIn], own_text: str = "") -> CaseModel:
    ids = _Ids()
    case = CaseModel(case_id=case_id)
    metas: dict[str, docmeta.DocMeta] = {}
    kinds = {d.doc_id: d.kind for d in docs}
    has_rx = any(d.kind == "prescription" for d in docs)

    for d in docs:
        meta = docmeta.read(d.text)
        metas[d.doc_id] = meta
        signable = d.kind in _SIGNABLE
        case.documents.append(
            Document(
                id=d.doc_id,
                source="explicit",
                doc_id=d.doc_id,
                page=1,
                quote=meta.doc_date_quote
                or (d.text.strip().splitlines()[0][:120] if d.text.strip() else None),
                confidence=0.9 if meta.doc_date else 0.5,
                extractor="docmeta_v1",
                doc_type=(d.label and "image") or d.kind,
                title=d.label,
                doc_date=meta.doc_date,
                doc_date_text=meta.doc_date_text,
                patient_name=meta.patient_name,
                clinician=meta.clinician,
                laterality=meta.laterality,
                modality=meta.modality or _MODALITY_BY_TYPE.get(d.image_type or ""),
                views=meta.views,
                views_count=meta.views_count,
                has_signature_or_stamp=meta.has_signature_or_stamp if signable else None,
            )
        )
        for quote in list(dict.fromkeys(meta.synthetic_quotes))[:1]:  # one label flag per document is enough
            lowered = quote.lower()
            flag = (
                "sample_watermark"
                if re.search(r"sample|specimen|demo", lowered)
                and not re.search(r"fictional|synthetic", lowered)
                else "synthetic_label"
            )
            case.authenticity.append(
                AuthenticityFlag(
                    id=ids("auth"),
                    source="explicit",
                    doc_id=d.doc_id,
                    page=1,
                    quote=quote,
                    confidence=0.95,
                    extractor="authenticity_v1",
                    flag=flag,  # type: ignore[arg-type]
                    text=f'The document carries the text "{quote}".',
                )
            )
        if signable and not meta.has_signature_or_stamp and d.text.strip():
            case.authenticity.append(
                AuthenticityFlag(
                    id=ids("auth"),
                    source="derived",
                    doc_id=d.doc_id,
                    page=1,
                    quote=None,
                    confidence=0.6,
                    extractor="authenticity_v1",
                    flag="missing_signature",
                    text="No signature, stamp, seal or registration number was found on this document.",
                )
            )

    page_text: dict[tuple[str, int], str] = {
        (d.doc_id, i): t for d in docs for i, t in enumerate(d.pages, start=1)
    }

    for f in facts:
        src = "user_reported" if f.is_own else "explicit"
        common = {
            "doc_id": f.doc_id,
            "page": f.page,
            "quote": f.quote,
            "confidence": f.confidence,
        }
        cat = f.category
        if cat in ("lab_result", "measurement", "vital_sign"):
            value_num = _num(f.value)
            text = page_text.get((f.doc_id, f.page), "")
            rng, lo, hi = _printed_range(text, f.quote, value_num)
            status = _status(value_num, lo, hi)
            doc_text = next((d.text for d in docs if d.doc_id == f.doc_id), "")
            if _GLUCOSE.search(f.label) and not _GLUCOSE_CONTEXT.search(f"{f.label} {f.quote} {doc_text}"):
                status = "not_classifiable"
            case.observations.append(
                Observation(
                    id=ids("obs"),
                    source=src,  # type: ignore[arg-type]
                    extractor="facts_v1",
                    name=f.label,
                    value=f.value,
                    value_num=value_num,
                    unit=f.unit,
                    reference_range=rng,
                    range_low=lo,
                    range_high=hi,
                    status=status,  # type: ignore[arg-type]
                    date=f.date_iso,
                    date_precision="day" if f.date_precision == "day" else "unknown",
                    category={"lab_result": "lab", "vital_sign": "vital"}.get(cat, "measurement"),  # type: ignore[arg-type]
                    note="Fasting status not stated: this value cannot be classified."
                    if status == "not_classifiable"
                    else None,
                    **common,
                )
            )
        elif cat in ("diagnosis", "condition"):
            case.conditions.append(
                Condition(
                    id=ids("cond"),
                    source="user_reported" if f.is_own else "explicit",
                    extractor="facts_v1",
                    name=f.label,
                    laterality=sorted(
                        {m.group(1).lower() for m in re.finditer(r"\b(right|left)\b", f.label, re.I)}
                    ),
                    certainty="suspected"
                    if f.certainty == "suspected"
                    else ("reported" if f.is_own else "documented"),
                    **common,
                )
            )
        elif cat == "medication":
            doc_kind = kinds.get(f.doc_id, "other")
            unreadable = f.label.strip().upper() == UNREADABLE
            case.medications.append(
                MedicationStatement(
                    id=ids("med"),
                    source=src,  # type: ignore[arg-type]
                    extractor="facts_v1",
                    name=UNREADABLE if unreadable else f.label,
                    dose=" ".join(p for p in (f.value, f.unit) if p) or None,
                    read_confidence=0.0 if unreadable else f.confidence,
                    has_prescription=has_rx and doc_kind == "prescription",
                    start_date=f.start_iso,
                    end_date=f.end_iso,
                    **common,
                )
            )
        elif cat in ("procedure", "surgery"):
            case.procedures.append(
                Procedure(
                    id=ids("proc"),
                    source=src,
                    extractor="facts_v1",
                    name=f.label,
                    date=f.date_iso,
                    **common,  # type: ignore[arg-type]
                )
            )
        elif cat == "symptom":
            case.symptoms.append(
                Symptom(
                    id=ids("sym"),
                    source=src,  # type: ignore[arg-type]
                    extractor="facts_v1",
                    name=f.label,
                    onset=f.date_iso or f.date_text,
                    ongoing=True
                    if re.search(
                        r"\b(still|ongoing|continu\w+|persist\w+|not gone)\b", f"{f.label} {f.quote}", re.I
                    )
                    else None,
                    **common,
                )
            )
        elif cat in ("history", "encounter", "recommendation", "treatment_history", "hospitalization"):
            _event_from_fact(case, ids, f, src)

    # An injury date the document itself calls an estimate beats a bare "about two weeks ago".
    for d in docs:
        for iso, raw in metas[d.doc_id].estimated_dates:
            ev = next((e for e in case.events if e.event_type == "injury" and e.doc_id == d.doc_id), None)
            if ev is not None:
                ev.date, ev.date_precision, ev.tolerance_days, ev.quote = (
                    iso,
                    "approx",
                    3,
                    f"estimated date: {raw}",
                )
            else:
                case.events.append(
                    Event(
                        id=ids("evt"),
                        source="explicit",
                        doc_id=d.doc_id,
                        page=1,
                        quote=f"estimated date: {raw}",
                        confidence=0.7,
                        extractor="docmeta_v1",
                        event_type="injury",
                        label="Injury",
                        date=iso,
                        date_precision="approx",
                        tolerance_days=3,
                    )
                )

    # One injury, one event: an undated mention of the same injury (the person's own "about two weeks ago") is dropped
    # when a dated one exists; the dated event keeps its quote.
    if any(e.event_type == "injury" and e.date for e in case.events):
        case.events = [e for e in case.events if not (e.event_type == "injury" and not e.date)]

    for d in docs:
        meta = metas[d.doc_id]
        if d.kind == "imaging_report" or d.image_type in checklist._BY_TYPE:
            case.imaging.append(_imaging(d, meta, facts, ids, docs))

    case.patient_concerns = [
        s.strip() for s in re.split(r"(?<=[.!?])\s+", own_text) if s.strip() and _CONCERN.search(s)
    ][:6]
    return case


def _event_from_fact(case: CaseModel, ids: _Ids, f: FactIn, src: str) -> None:
    text = f"{f.label} {f.quote} {f.value or ''}"
    common = {
        "doc_id": f.doc_id,
        "page": f.page,
        "quote": f.quote,
        "confidence": f.confidence,
        "extractor": "facts_v1",
    }
    approx = bool(_APPROX.search(text)) or f.date_precision != "day"
    if f.category == "history" and _EVENT_INJURY.search(text):
        case.events.append(
            Event(
                id=ids("evt"),
                source=src,  # type: ignore[arg-type]
                event_type="injury",
                label=f.label,
                date=f.date_iso,
                date_precision="approx" if approx else "day",
                tolerance_days=3 if approx else 0,
                **common,
            )
        )
    elif f.category == "encounter":
        case.events.append(
            Event(
                id=ids("evt"),
                source=src,
                event_type="encounter",
                label=f.label,
                date=f.date_iso,  # type: ignore[arg-type]
                date_precision="day" if f.date_iso else "unknown",
                **common,
            )
        )
    elif f.category in ("treatment_history", "recommendation"):
        case.events.append(
            Event(
                id=ids("evt"),
                source=src,
                event_type="treatment",
                label=f.label,
                date=f.date_iso,  # type: ignore[arg-type]
                date_precision="day" if f.date_iso else "unknown",
                **common,
            )
        )
    elif f.category == "history" and _EVENT_ONSET.search(text):
        case.events.append(
            Event(
                id=ids("evt"),
                source=src,
                event_type="onset",
                label=f.label,
                date=f.date_iso,  # type: ignore[arg-type]
                date_precision="approx" if approx else "day",
                tolerance_days=3 if approx else 0,
                **common,
            )
        )


def _imaging(
    d: SourceDoc, meta: docmeta.DocMeta, facts: list[FactIn], ids: _Ids, docs: list[SourceDoc]
) -> ImagingStudy:
    is_image = d.kind == "image" or d.image_type is not None
    modality = meta.modality or _MODALITY_BY_TYPE.get(d.image_type or "", "imaging")
    parts = docmeta.laterality_of_parts(d.text + " " + " ".join(t for t, _ in d.observations))
    body = next(iter(parts), None)
    findings = (
        [t for t, _ in d.observations]
        if is_image
        else [f.quote for f in facts if f.doc_id == d.doc_id and f.category == "imaging_finding"]
    )
    report_text = " ".join(x.text for x in docs if x.kind == "imaging_report" and x.doc_id != d.doc_id)
    items = checklist.fill(d.image_type or "", d.observations, report_text, view=None) if is_image else []
    views_count = meta.views_count
    if is_image and views_count is None:
        m = re.search(r"\b(one|two|three|four|\d)\b[^.]{0,20}\bviews?\b", " ".join(findings), re.I)
        if m:
            w = m.group(1).lower()
            views_count = int(w) if w.isdigit() else {"one": 1, "two": 2, "three": 3, "four": 4}[w]
    return ImagingStudy(
        id=ids("img"),
        source="ai_observed" if is_image else "explicit",
        doc_id=d.doc_id,
        page=1,
        quote=(findings[0] if findings else meta.views_quote),
        confidence=0.6 if is_image else 0.9,
        extractor="imaging_v1",
        modality=modality,
        body_part=body,
        laterality=sorted(parts.get(body, set())) if body else meta.laterality,
        views=meta.views,
        views_count=views_count,
        study_date=meta.doc_date,
        is_image=is_image,
        findings=findings,
        checklist=items,
    )
