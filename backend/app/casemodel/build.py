"""Stage 4, plain code: the case model from the documents' text and the verified facts.

Nothing is invented. A value the text does not state stays None; an unreadable one is the literal "UNREADABLE"; a fact
read by a model from an image is `ai_observed`, the person's own words are `user_reported`, and only what a document
states is `explicit`. Every entity keeps its document, page, quote and confidence."""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.casemodel import checklist, docmeta, identity, illness, labs, ranges, registries, symptoms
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
from app.casemodel.labs import display_name
from app.docintel.normalize import own_segment

_SIGNABLE = {"lab", "imaging_report", "prescription", "discharge", "note"}
_CONF = {"high": 0.9, "moderate": 0.7, "medium": 0.7, "low": 0.4}
_EVENT_INJURY = re.compile(
    r"accident|injur|fall\b|fell\b|crash|collision|trauma|assault|burn|bite|sprain", re.I
)
_EVENT_ONSET = re.compile(
    r"onset|started|began|since|first noticed|diagnosed|seizure|stroke|heart attack|collapse|episode|\bfit\b",
    re.I,
)
_APPROX = re.compile(r"\b(approx\w*|about|around|roughly|estimated|nearly|almost|~)\b", re.I)
_NUM = re.compile(r"-?\d+(?:\.\d+)?")
_KIT_CONTROL = re.compile(
    r"internal control|control line|quality control|kit control|test validity|control band", re.I
)
_DEMOGRAPHIC = re.compile(
    r"^\s*(?:patient\s*'?s?\s*)?(?:age|sex|gender|dob|date of birth)\s*(?:/\s*(?:sex|gender))?\s*:?\s*$", re.I
)
_HAEMOLYSED = re.compile(r"h(?:ae)?mol[iy]s(?:ed|is)", re.I)
HAEMOLYSED_K_LINE = "Potassium may be falsely high (haemolysed sample); repeat the test"  # reviewed: false (draft wording, doctor review)
_GLUCOSE = re.compile(r"glucose|sugar|\bfbs\b|\brbs\b|\bppbs\b", re.I)
_GLUCOSE_CONTEXT = re.compile(
    r"fasting|random|post-?prandial|post meal|\bpp\b|before (?:food|meal)|ogtt|\bfbs\b|\bfbg\b|\brbs\b|\bppbs\b|\bppg\b",
    re.I,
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


LOW_CONFIDENCE = 0.5  # a reading below this is "unreadable": never guessed
_FREQ = re.compile(
    r"\b(?:[0-4]\s*-\s*[0-4]\s*-\s*[0-4](?:\s*-\s*[0-4])?|once daily|twice daily|thrice daily|once a day|twice a day|"
    r"three times a day|four times a day|od|bd|bid|tds|tid|qid|hs|sos|at night|at bedtime|every \d+ hours?)\b",
    re.I,
)
_DAYS = re.compile(r"\b(?:for\s+)?(\d{1,3})\s*(?:days?|d)\b|\bx\s*(\d{1,3})\s*days?\b", re.I)


@dataclass(frozen=True)
class Regimen:
    frequency: str | None = None
    duration: str | None = None
    days: int | None = None


def parse_regimen(text: str) -> Regimen:
    """How often and for how long a medicine is taken, as written ("1-0-1", "twice daily", "5 days")."""
    f = _FREQ.search(text)
    d = _DAYS.search(text)
    days = int(next(g for g in d.groups() if g)) if d else None
    if days is None:  # "x 5/7", "x 2/52", "1 week", "1 month"
        from app.casemodel import rxparse

        w = rxparse._DUR.search(text)
        days = rxparse.days_of(int(w.group("n")), w.group("unit7"), w.group("u")) if w else None
    return Regimen(
        frequency=re.sub(r"\s+", "", f.group(0)) if f and "-" in f.group(0) else (f.group(0) if f else None),
        duration=f"{days} days" if days else None,
        days=days,
    )


_BROKEN_NAME = re.compile(r"_{2,}|\?{2,}|\.{3,}|\[\s*illegible|\bunreadable\b", re.I)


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
    ref_text: str | None = None  # the printed reference range read by the text parser ("4000-11000")
    ref_low: float | None = None
    ref_high: float | None = None
    interp: str | None = None  # the lab's own word for a qualitative or index result: negative | positive
    read_by: str = "model"  # model | text | both: how many independent readings agree on this fact
    unreadable: bool = False  # the two readings disagree and a focused re-read did not settle it


class _Ids:
    def __init__(self) -> None:
        self.n: dict[str, int] = {}

    def __call__(self, prefix: str) -> str:
        self.n[prefix] = self.n.get(prefix, 0) + 1
        return f"{prefix}_{self.n[prefix]:02d}"


def _day(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(iso) if iso else None
    except ValueError:
        return None


def _num(value: str | None) -> float | None:
    if not value:
        return None
    m = _NUM.search(value.replace(",", ""))
    return float(m.group(0)) if m else None


def _current_symptom(label: str, quote: str) -> bool:
    """False when the quote names the symptom only inside an allergy or past-history list."""
    part = symptoms.current_part(quote)
    if part == quote:
        return True
    words = [w for w in re.findall(r"\w{3,}", label.lower()) if w not in ("and", "the", "with")]
    return bool(part.strip()) and any(w in part.lower() for w in words)


def build_case(
    case_id: str,
    docs: list[SourceDoc],
    facts: list[FactIn],
    own_text: str = "",
    *,
    patient_age: float | None = None,
    patient_sex: str | None = None,
    today: date | None = None,
) -> CaseModel:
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
                patient_age=meta.patient_age,
                patient_sex=meta.patient_sex,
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
                    flag=flag,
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

    lab_labels = [f.label for f in facts if f.category in ("lab_result", "measurement", "vital_sign")]
    page_text: dict[tuple[str, int], str] = {
        (d.doc_id, i): t for d in docs for i, t in enumerate(d.pages, start=1)
    }

    seen_results: set[tuple[str, str | None, float | None, str]] = set()
    demo = {d.doc_id: docmeta.demographics(d.text) for d in docs}
    demo = {k: v for k, v in demo.items() if v != (None, None)}
    if demo:
        demo["*"] = next(
            iter(demo.values())
        )  # one person per case: the first document that states age or sex
    for f in facts:
        src = "user_reported" if f.is_own else "explicit"
        common = {
            "doc_id": f.doc_id,
            "page": f.page,
            "quote": f.quote,
            "confidence": f.confidence,
            "fact_id": f.fact_id,
        }
        cat = f.category
        if cat in ("lab_result", "measurement", "vital_sign"):
            if _KIT_CONTROL.search(f"{f.label} {f.quote}") or (
                len(f.label.split()) > 6 and cat == "lab_result"
            ):
                continue  # a kit quality line or a lab comment sentence: not a test
            if _DEMOGRAPHIC.match(f.label):
                continue  # age, sex and date of birth are about the person, never a lab value
            value_num = _num(f.value)
            text = page_text.get((f.doc_id, f.page), "")
            doc_text = next((d.text for d in docs if d.doc_id == f.doc_id), "")
            printed: labs.PrintedRange | None = None
            if f.ref_text and (f.ref_low is not None or f.ref_high is not None):
                printed = labs.PrintedRange(f.ref_text, f.ref_low, f.ref_high)
            elif not f.unreadable:
                printed = labs.printed_range(text, f.quote, f.label, value_num, lab_labels)
            own_line = (
                f"{f.label} {f.quote}"  # which glucose it is comes from its own line, never from another row
            )
            context = f"{own_line} {doc_text}" if _GLUCOSE.search(f.label) else own_line
            age, sex = demo.get(f.doc_id) or demo.get("*") or (None, None)
            res = ranges.resolve(f.label, value_num, f.value, f.unit, printed, f.interp, own_line, age, sex)
            status: str = res.status
            low_read = (
                f.unreadable or f.confidence < LOW_CONFIDENCE
            )  # a reading below the threshold is never a fact
            if low_read:
                status = "no_range"
            elif _GLUCOSE.search(f.label) and not _GLUCOSE_CONTEXT.search(context):
                status = "not_classifiable"
            haemolysed_k = (
                res.critical
                and registries.lab_analyte(f.label) == "potassium"
                and bool(_HAEMOLYSED.search(f"{own_line} {doc_text}"))
            )
            twin = (display_name(f.label).lower(), f.date_iso, value_num, (f.unit or "").lower())
            if value_num is not None and twin in seen_results:
                continue  # the same test, date and value read twice (two pages, two documents): one result
            seen_results.add(twin)
            case.observations.append(
                Observation(
                    id=ids("obs"),
                    source=src,
                    extractor="facts_v1",
                    name=f.label,
                    value=UNREADABLE if low_read else f.value,
                    value_num=None if low_read else value_num,
                    unit=f.unit,
                    reference_range=res.text,
                    range_low=res.low,
                    range_high=res.high,
                    status=status,
                    range_source=res.source,
                    interpretation=res.interpretation,
                    read_by=f.read_by if f.read_by in ("text", "model", "both") else "model",
                    unreadable=low_read,
                    critical=res.critical and not low_read and not haemolysed_k,
                    date=f.date_iso,
                    date_precision="day" if f.date_precision == "day" else "unknown",
                    category={"lab_result": "lab", "vital_sign": "vital"}.get(cat, "measurement"),
                    note="Fasting status not stated: this value cannot be classified."
                    if status == "not_classifiable"
                    else HAEMOLYSED_K_LINE
                    if haemolysed_k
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
            unreadable = (
                f.label.strip().upper() == UNREADABLE
                or f.confidence < LOW_CONFIDENCE
                or bool(_BROKEN_NAME.search(f.label))
            )
            regimen = parse_regimen(own_segment(f.quote, f.label))
            if not f.start_iso and doc_kind == "prescription":
                f.start_iso = (
                    metas[f.doc_id].doc_date if f.doc_id in metas else None
                )  # a prescription starts on its date
            if regimen.days and not f.end_iso and f.start_iso:
                f.end_iso = (date.fromisoformat(f.start_iso) + timedelta(days=regimen.days - 1)).isoformat()
            case.medications.append(
                MedicationStatement(
                    id=ids("med"),
                    source=src,
                    extractor="facts_v1",
                    name=UNREADABLE if unreadable else f.label,
                    dose=" ".join(p for p in (f.value, f.unit) if p) or None,
                    frequency=regimen.frequency,
                    duration=regimen.duration,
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
                    **common,
                )
            )
        elif cat == "symptom":
            if not (f.quote or "").strip() or not _current_symptom(f.label, f.quote):
                continue  # a symptom must quote the source, and an allergy reaction or old illness is not one
            case.symptoms.append(
                Symptom(
                    id=ids("sym"),
                    source=src,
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

    # "Fever, day 4" on a report dated 29/09: the illness began on 26/09. A derived date, kept with its quote.
    seen_onset: set[str] = set()
    for d in docs:
        ref = _day(metas[d.doc_id].doc_date)
        ons = illness.find_onset(d.text, ref) if ref else None
        if ons is not None and ons.what not in seen_onset:
            seen_onset.add(ons.what)
            case.events.append(
                Event(
                    id=ids("evt"),
                    source="derived",
                    doc_id=d.doc_id,
                    page=1,
                    quote=ons.quote,
                    confidence=0.8,
                    extractor="illness_v1",
                    event_type="onset",
                    label=f"{ons.what.capitalize()} started",
                    date=ons.onset.isoformat(),
                    date_precision="day",
                )
            )

    # Symptoms from every source (complaint lines, clinical history, vitals, the person's words), merged into one each.
    symptoms.enrich(case, docs, {did: _day(m.doc_date) for did, m in metas.items()}, own_text, ids)

    case.patient_concerns = [
        s.strip() for s in re.split(r"(?<=[.!?])\s+", own_text) if s.strip() and _CONCERN.search(s)
    ][:6]
    _set_aside_other_person(case, patient_age, patient_sex, today or date.today())
    return case


def _set_aside_other_person(case: CaseModel, age: float | None, sex: str | None, today: date) -> None:
    """A document that looks like someone else's keeps its place in the list (rule R02 says why) but none of its
    results, conditions, medicines or findings reach the case, so no conclusion can rest on them."""
    found = identity.other_person(
        [
            identity.DocId(d.id, d.patient_name, d.patient_age, d.patient_sex, d.doc_date)
            for d in case.documents
            if d.doc_type not in ("symptoms", "timeline")
        ],
        age,
        sex,
        today,
    )
    if not found:
        return
    for d in case.documents:
        if d.id in found:
            d.other_person = found[d.id]
    for name in (
        "observations",
        "imaging",
        "conditions",
        "medications",
        "procedures",
        "symptoms",
        "events",
        "gaps",
    ):
        setattr(case, name, [e for e in getattr(case, name) if e.doc_id not in found])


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
                source=src,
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
                date=f.date_iso,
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
                date=f.date_iso,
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
                date=f.date_iso,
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
