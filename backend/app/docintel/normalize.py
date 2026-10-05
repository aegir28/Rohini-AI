"""Normalised medical facts: what a fact says, in typed fields, with its full trail back to the page.

Deterministic. Nothing here reads a model or decides what anything means. Each field is filled ONLY when the
fact's own wording states it; otherwise it stays empty. A medicine's purpose is not inferred, an abnormal
flag is not worked out from a value and a range, a chronology is not invented. Two facts that disagree are
both kept and linked by a `FactConflict`; neither is chosen.

Trail for every fact:  document -> page -> quoted snippet -> `ExtractionRecord` -> `NormalizedFact`.
A fact whose snippet cannot be found on its cited page is NOT normalised (it is returned in `rejected`).
"""

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Annotated, Literal

from pydantic import Field

from app.docintel.contracts import (
    DocumentText,
    ExtractedFact,
    ExtractionBatch,
    FactCategory,
    Provenance,
    verify_provenance,
)
from app.docintel.dates import DocDate, parse_date
from app.schemas.common import Confidence, Id, NonEmpty, PageNumber, WireModel

ProvenanceStatus = Literal["verified", "wrong_document", "page_missing", "snippet_not_found", "unchecked"]
MedicationStatus = Literal["active", "stopped", "held", "not_documented"]
ConflictKind = Literal["medication", "lab", "imaging", "pathology", "date"]

_SUSPECTED = re.compile(r"\b(?:suspect\w*|possible|probable|likely|query|\?)", re.I)
_SPACE = re.compile(r"\s+")


# ── typed detail, one per structured category ─────────────────────────────────────────────────────
class MedicationDetail(WireModel):
    kind: Literal["medication"] = "medication"
    name: NonEmpty
    dose: str | None = None
    unit: str | None = None
    route: str | None = None
    frequency: str | None = None
    duration: str | None = None
    start: DocDate | None = None
    stop: DocDate | None = None
    indication: str | None = None  # only when the document states a purpose; never inferred
    status: MedicationStatus = "not_documented"


class LabDetail(WireModel):
    kind: Literal["lab"] = "lab"
    test: NonEmpty
    value: str | None = None
    unit: str | None = None
    reference_range: str | None = None
    flag: Literal["high", "low", "abnormal", "critical"] | None = None  # only when the document states one
    collected: DocDate | None = None


class ImagingDetail(WireModel):
    kind: Literal["imaging"] = "imaging"
    modality: str | None = None
    body_region: str | None = None
    study_date: DocDate | None = None
    finding: NonEmpty
    impression: str | None = None


class PathologyDetail(WireModel):
    kind: Literal["pathology"] = "pathology"
    specimen: str | None = None
    finding: NonEmpty
    diagnosis: str | None = None
    date: DocDate | None = None


Detail = Annotated[
    MedicationDetail | LabDetail | ImagingDetail | PathologyDetail, Field(discriminator="kind")
]


class ExtractionRecord(WireModel):
    """How a fact came to exist and whether its trail was checked against the page it cites."""

    method: NonEmpty  # for example "model_extraction" (always through the AI gateway) or "static-fixture"
    extractor: NonEmpty  # which implementation produced the page text
    provenance: ProvenanceStatus
    confidence: Confidence


class NormalizedFact(WireModel):
    fact_id: Id
    doc_id: Id
    page: PageNumber
    section: str | None = None
    snippet: NonEmpty  # the quote that was found on `page`
    category: FactCategory
    label: NonEmpty  # the fact's text (de-identified later, where the case is built)
    value: str | None = None
    unit: str | None = None
    date: DocDate
    detail: Detail | None = None
    certainty: Literal["documented", "suspected"] = "documented"
    uncertainty: list[str] = Field(default_factory=list)
    missing: list[str] = Field(
        default_factory=list
    )  # what this kind of fact normally states but this one does not
    conflicts: list[Id] = Field(default_factory=list)
    extraction: ExtractionRecord

    @property
    def verified(self) -> bool:
        return self.extraction.provenance == "verified"


class FactConflict(WireModel):
    id: Id
    kind: ConflictKind
    subject: NonEmpty
    fact_ids: Annotated[list[Id], Field(min_length=2)]
    fields: list[str]  # which fields differ
    description: NonEmpty  # neutral wording; no side is chosen


class NormalizationResult(WireModel):
    facts: list[NormalizedFact]
    rejected: dict[str, Provenance]  # fact id -> why its trail failed
    conflicts: list[FactConflict]


# ── deterministic field readers (each returns None when the wording does not say) ─────────────────
_UNIT = r"(?:mg|mcg|µg|ug|g|kg|ml|l|iu|units?|u|%|meq|mmol|mmhg)"
_DOSE = re.compile(rf"(\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?)\s*({_UNIT})(?![a-z])", re.I)
_ROUTES = {
    "oral": "oral",
    "orally": "oral",
    "po": "oral",
    "iv": "intravenous",
    "intravenous": "intravenous",
    "intravenously": "intravenous",
    "im": "intramuscular",
    "intramuscular": "intramuscular",
    "sc": "subcutaneous",
    "subcutaneous": "subcutaneous",
    "topical": "topical",
    "inhaled": "inhaled",
    "sublingual": "sublingual",
    "rectal": "rectal",
    "ophthalmic": "ophthalmic",
}
_ROUTE = re.compile(r"\b(" + "|".join(_ROUTES) + r")\b", re.I)
_FREQ = re.compile(
    r"\b(once daily|twice daily|thrice daily|three times (?:a|per) day|two times (?:a|per) day|"
    r"\d+ times (?:a|per) day|once a day|twice a day|every \d+ hours?|every (?:other )?day|weekly|"
    r"once weekly|at night|at bedtime|as needed|prn|od|bd|bid|tid|tds|qid|qd|hs|\d-\d-\d)\b",
    re.I,
)
_DURATION = re.compile(r"\bfor\s+(\d+\s*(?:day|week|month|year)s?)\b", re.I)
_INDICATION = re.compile(
    r"\b(?:indicated for|prescribed for|to treat|for)\s+(?!\d)([A-Za-z][A-Za-z0-9 '\-]{2,60}?)"
    r"(?=\s*(?:[,.;()]|since|from|started|stopped|every|daily|twice|once|orally|$))",
    re.I,
)
_DATE_TOKEN = (
    r"(\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{4}|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}|"
    r"[A-Za-z]{3,9}\.?,?\s+\d{4}|\d{4})"
)
_START = re.compile(rf"\b(?:started|started on|commenced|initiated|since)\s+{_DATE_TOKEN}", re.I)
_STOP = re.compile(rf"\b(?:stopped|stopped on|discontinued|ceased|withdrawn)\s+(?:on\s+)?{_DATE_TOKEN}", re.I)
_STOPPED = re.compile(r"\b(?:stopped|discontinued|ceased|withdrawn)\b", re.I)
_HELD = re.compile(r"\b(?:on hold|withheld|held)\b", re.I)
_ACTIVE = re.compile(r"\b(?:currently taking|current|ongoing|continues|continuing|taking)\b", re.I)
_FORM_WORDS = re.compile(r"^(?:tab(?:let)?s?|cap(?:sule)?s?|inj(?:ection)?|syrup|syp)\.?\s+", re.I)
_NAME_END = re.compile(
    rf"\s+(?:\d|{_FREQ.pattern}|{_ROUTE.pattern}|started|since|stopped|discontinued|for\b|current|currently)",
    re.I,
)

_FLAGS = {
    "high": "high",
    "elevated": "high",
    "raised": "high",
    "increased": "high",
    "low": "low",
    "decreased": "low",
    "reduced": "low",
    "abnormal": "abnormal",
    "critical": "critical",
}
_FLAG = re.compile(r"\b(" + "|".join(_FLAGS) + r")\b", re.I)
_REF = re.compile(
    r"(?:ref(?:erence)?(?:\s+range)?|normal(?:\s+range)?)\s*[:=]?\s*"
    r"((?:[<>]=?\s*)?\d+(?:\.\d+)?(?:\s*(?:-|\u2013|to)\s*\d+(?:\.\d+)?)?\s*[A-Za-z%/µ]*)",
    re.I,
)
_COLLECTED = re.compile(rf"\bcollected\s+(?:on\s+)?{_DATE_TOKEN}", re.I)

_MODALITY = re.compile(
    r"\b(x-?ray|radiograph|ct(?:\s+scan)?|mri|ultrasound|usg|sonography|echocardiogram|echo|pet(?:-ct)?|"
    r"mammogra\w+|dexa|angiogra\w+|doppler)\b",
    re.I,
)
_REGION = re.compile(
    r"\b(?:of|for)\s+(?:the\s+)?([A-Za-z][A-Za-z \-]{2,40}?)"
    r"(?=\s+(?:shows?|showed|reveals?|revealed|demonstrates?|reported|noted|seen|is|was|are|were|performed|done|with|on|dated|:|-|,|\.|\()|\s*[:,.(]|$)",
    re.I,
)
_IMPRESSION = re.compile(r"\b(?:impression|conclusion|opinion)\s*[:\-]\s*(.+)$", re.I)
_SPECIMEN = re.compile(
    r"\b(?:specimen|biopsy|sample|cytology)\s*(?:of|from|:|-)\s*(?:the\s+)?([A-Za-z][A-Za-z ,\-]{2,50}?)"
    r"(?=\s*(?:shows?|showed|reveals?|:|\.|;|\(|$))",
    re.I,
)
_PATH_DIAG = re.compile(r"\b(?:diagnosis|result|final diagnosis)\s*[:\-]\s*(.+)$", re.I)


def _build[M: WireModel](cls: type[M], **fields: object) -> M:
    """The wire contract refuses explicit nulls: an unstated optional field is simply left out."""
    return cls(**{k: v for k, v in fields.items() if v is not None})


def _tidy(value: str | None) -> str | None:
    if value is None:
        return None
    out = _SPACE.sub(" ", value).strip(" .,;:")
    return out or None


def _medication(fact: ExtractedFact) -> MedicationDetail:
    whole = _SPACE.sub(" ", " ".join(p for p in (fact.text, fact.value, fact.unit) if p))
    dose_match = _DOSE.search(whole)
    dose, unit = (dose_match[1].replace(" ", ""), dose_match[2]) if dose_match else (None, None)
    if dose is None and fact.value:
        dose, unit = fact.value.strip(), (fact.unit or None)
    route = _ROUTE.search(whole)
    freq = _FREQ.search(whole)
    duration = _DURATION.search(whole)
    purpose = _INDICATION.search(fact.text)
    start, stop = _START.search(whole), _STOP.search(whole)
    status: MedicationStatus = "not_documented"
    if _STOPPED.search(whole):
        status = "stopped"
    elif _HELD.search(whole):
        status = "held"
    elif _ACTIVE.search(whole):
        status = "active"
    name = _FORM_WORDS.sub("", fact.text.strip())
    if cut := _NAME_END.search(name):
        name = name[: cut.start()]
    return _build(
        MedicationDetail,
        name=_tidy(name) or fact.text.strip(),
        dose=dose,
        unit=unit,
        route=_ROUTES[route[1].lower()] if route else None,
        frequency=_tidy(freq[1]) if freq else None,
        duration=_tidy(duration[1]) if duration else None,
        start=parse_date(start[1]) if start else None,
        stop=parse_date(stop[1]) if stop else None,
        indication=_tidy(purpose[1]) if purpose else None,
        status=status,
    )


def _lab(fact: ExtractedFact) -> LabDetail:
    whole = _SPACE.sub(" ", " ".join(p for p in (fact.text, fact.value, fact.unit) if p))
    value, unit = fact.value, fact.unit
    if value is None:
        found = _DOSE.search(fact.text)
        if found:
            value, unit = found[1], found[2]
    flag = _FLAG.search(whole)
    ref = _REF.search(whole)
    collected = _COLLECTED.search(whole)
    return _build(
        LabDetail,
        test=_tidy(re.split(r"[:=]|\s\d", fact.text, maxsplit=1)[0]) or fact.text.strip(),
        value=_tidy(value),
        unit=_tidy(unit),
        reference_range=_tidy(ref[1]) if ref else None,
        flag=_FLAGS[flag[1].lower()] if flag else None,
        collected=parse_date(collected[1]) if collected else parse_date(fact.date),
    )


def _imaging(fact: ExtractedFact) -> ImagingDetail:
    modality = _MODALITY.search(fact.text)
    region = _REGION.search(fact.text)
    impression = _IMPRESSION.search(fact.text)
    return _build(
        ImagingDetail,
        modality=_tidy(modality[1]) if modality else None,
        body_region=_tidy(region[1]) if region else None,
        study_date=parse_date(fact.date),
        finding=fact.text.strip(),
        impression=_tidy(impression[1]) if impression else None,
    )


def _pathology(fact: ExtractedFact) -> PathologyDetail:
    specimen = _SPECIMEN.search(fact.text)
    diagnosis = _PATH_DIAG.search(fact.text)
    return _build(
        PathologyDetail,
        specimen=_tidy(specimen[1]) if specimen else None,
        finding=fact.text.strip(),
        diagnosis=_tidy(diagnosis[1]) if diagnosis else None,
        date=parse_date(fact.date),
    )


def _detail(fact: ExtractedFact) -> MedicationDetail | LabDetail | ImagingDetail | PathologyDetail | None:
    match fact.category:
        case "medication":
            return _medication(fact)
        case "lab_result":
            return _lab(fact)
        case "imaging_finding":
            return _imaging(fact)
        case "pathology_finding":
            return _pathology(fact)
    return None


def _notes(fact: ExtractedFact, date: DocDate, detail: object) -> tuple[list[str], list[str]]:
    uncertainty: list[str] = []
    missing: list[str] = []
    if fact.date is None:
        missing.append("date")
    elif not date.known:
        uncertainty.append(f"the date could not be read without guessing: {date.text}")
    elif date.uncertain:
        uncertainty.append(f"the date is approximate: {date.text}")
    elif date.precision in ("month", "year", "range"):
        uncertainty.append(f"the date is not an exact day: {date.text}")
    if fact.confidence == "low":
        uncertainty.append("low extraction confidence")
    if isinstance(detail, MedicationDetail):
        missing += [
            name
            for name, present in (
                ("dose", detail.dose),
                ("frequency", detail.frequency),
                ("route", detail.route),
                ("documented purpose", detail.indication),
            )
            if not present
        ]
    elif isinstance(detail, LabDetail):
        missing += [
            name
            for name, present in (("value", detail.value), ("reference range", detail.reference_range))
            if not present
        ]
    elif isinstance(detail, PathologyDetail) and not detail.specimen:
        missing.append("specimen")
    elif isinstance(detail, ImagingDetail) and not detail.modality:
        missing.append("modality")
    return uncertainty, missing


def _norm(text: str | None) -> str:
    return _SPACE.sub(" ", text or "").strip().casefold()


def normalize_facts(
    facts: Sequence[ExtractedFact],
    documents: Mapping[str, DocumentText] | None = None,
    *,
    method: str = "model_extraction",
) -> NormalizationResult:
    """Normalise facts. With `documents`, each fact's trail is re-checked against the page it cites and a
    failing fact is rejected; without them a fact is kept with provenance `unchecked` (not verified)."""
    verdicts: dict[str, Provenance] = {}
    if documents is not None:
        for doc_id in {f.doc_id for f in facts}:
            doc = documents.get(doc_id)
            batch = ExtractionBatch(doc_id=doc_id, facts=[f for f in facts if f.doc_id == doc_id])
            if doc is None:
                verdicts.update({f.id: "page_missing" for f in batch.facts})
            else:
                verdicts.update(verify_provenance(batch, doc).verdicts)
    out: list[NormalizedFact] = []
    rejected: dict[str, Provenance] = {}
    for fact in facts:
        verdict = verdicts.get(fact.id)
        if documents is not None and verdict != "verified":
            rejected[fact.id] = verdict or "page_missing"
            continue
        date = parse_date(fact.date)
        detail = _detail(fact)
        uncertainty, missing = _notes(fact, date, detail)
        suspected = fact.category in {
            "diagnosis",
            "condition",
            "imaging_finding",
            "pathology_finding",
        } and bool(_SUSPECTED.search(fact.text))
        if suspected:
            uncertainty.append("worded as suspected or possible, not as established")
        doc = documents.get(fact.doc_id) if documents else None
        out.append(
            _build(
                NormalizedFact,
                fact_id=fact.id,
                doc_id=fact.doc_id,
                page=fact.source.page,
                section=fact.source.section,
                snippet=fact.source.snippet,
                category=fact.category,
                label=fact.text.strip(),
                value=fact.value,
                unit=fact.unit,
                date=date,
                detail=detail,
                certainty="suspected" if suspected else "documented",
                uncertainty=uncertainty,
                missing=missing,
                extraction=ExtractionRecord(
                    method=method,
                    extractor=doc.extractor if doc else "unknown",
                    provenance="verified" if documents is not None else "unchecked",
                    confidence=fact.confidence,
                ),
            )
        )
    conflicts = find_conflicts(out)
    linked: dict[str, list[str]] = defaultdict(list)
    for c in conflicts:
        for fid in c.fact_ids:
            linked[fid].append(c.id)
    return NormalizationResult(
        facts=[f.model_copy(update={"conflicts": linked.get(f.fact_id, [])}) for f in out],
        rejected=rejected,
        conflicts=conflicts,
    )


# ── contradictions: found, described neutrally, never resolved ────────────────────────────────────
_DATED_EVENTS = {"procedure", "surgery", "diagnosis", "condition", "hospitalization", "encounter"}


def _different_moments(a: DocDate, b: DocDate) -> bool:
    """True only when BOTH state a date and the dates differ: that is a change over time, not a conflict.
    If either date is missing the two cannot be told apart in time, so they are compared."""
    return a.known and b.known and (a.start, a.end) != (b.start, b.end)


def _med_moment(f: NormalizedFact) -> DocDate:
    start = f.detail.start if isinstance(f.detail, MedicationDetail) else None
    return f.date if f.date.known else (start or DocDate())


def _differs(a: str | None, b: str | None) -> bool:
    return a is not None and b is not None and _norm(a) != _norm(b)


def _med_key_fields(x: MedicationDetail) -> dict[str, str | None]:
    return {
        "dose": f"{x.dose} {x.unit or ''}".strip() if x.dose else None,
        "frequency": x.frequency,
        "route": x.route,
        "status": None if x.status == "not_documented" else x.status,
    }


def find_conflicts(facts: Sequence[NormalizedFact]) -> list[FactConflict]:
    found: list[tuple[str, ConflictKind, str, list[str], list[str]]] = []

    def add(kind: ConflictKind, subject: str, ids: list[str], fields: list[str]) -> None:
        found.append((f"{kind}|{subject}|{'|'.join(ids)}", kind, subject, ids, fields))

    meds: dict[str, list[NormalizedFact]] = defaultdict(list)
    labs: dict[str, list[NormalizedFact]] = defaultdict(list)
    studies: dict[tuple[str, str], list[NormalizedFact]] = defaultdict(list)
    path: dict[str, list[NormalizedFact]] = defaultdict(list)
    events: dict[tuple[str, str], list[NormalizedFact]] = defaultdict(list)
    for f in facts:
        d = f.detail
        if isinstance(d, MedicationDetail):
            meds[_norm(d.name)].append(f)
        elif isinstance(d, LabDetail):
            labs[_norm(d.test)].append(f)
        elif isinstance(d, ImagingDetail) and d.modality and d.body_region:
            studies[(_norm(d.modality), _norm(d.body_region))].append(f)
        elif isinstance(d, PathologyDetail) and d.specimen:
            path[_norm(d.specimen)].append(f)
        if f.category in _DATED_EVENTS:
            events[(f.category, _norm(f.label))].append(f)

    def pairs(items: list[NormalizedFact]) -> list[tuple[NormalizedFact, NormalizedFact]]:
        return [(a, b) for i, a in enumerate(items) for b in items[i + 1 :]]

    for name, items in meds.items():
        for a, b in pairs(items):
            if _different_moments(_med_moment(a), _med_moment(b)):
                continue
            ka, kb = _med_key_fields(a.detail), _med_key_fields(b.detail)  # type: ignore[arg-type]
            diff = [k for k in ka if _differs(ka[k], kb[k])]
            if diff:
                add("medication", name, [a.fact_id, b.fact_id], diff)
    for name, items in labs.items():
        for a, b in pairs(items):
            la, lb = a.detail, b.detail
            assert isinstance(la, LabDetail) and isinstance(lb, LabDetail)
            if _different_moments(la.collected or DocDate(), lb.collected or DocDate()):
                continue
            diff = [
                k for k, x, y in (("value", la.value, lb.value), ("unit", la.unit, lb.unit)) if _differs(x, y)
            ]
            if diff:
                add("lab", name, [a.fact_id, b.fact_id], diff)
    for (modality, region), items in studies.items():
        for a, b in pairs(items):
            ia, ib = a.detail, b.detail
            assert isinstance(ia, ImagingDetail) and isinstance(ib, ImagingDetail)
            if not _different_moments(ia.study_date or DocDate(), ib.study_date or DocDate()) and _differs(
                ia.impression or ia.finding, ib.impression or ib.finding
            ):
                add("imaging", f"{modality} {region}", [a.fact_id, b.fact_id], ["impression"])
    for specimen, items in path.items():
        for a, b in pairs(items):
            pa, pb = a.detail, b.detail
            assert isinstance(pa, PathologyDetail) and isinstance(pb, PathologyDetail)
            if not _different_moments(pa.date or DocDate(), pb.date or DocDate()) and _differs(
                pa.diagnosis or pa.finding, pb.diagnosis or pb.finding
            ):
                add("pathology", specimen, [a.fact_id, b.fact_id], ["diagnosis"])
    for (_category, label), items in events.items():
        for a, b in pairs(items):
            if a.date.known and b.date.known and (a.date.start, a.date.end) != (b.date.start, b.date.end):
                add("date", label, [a.fact_id, b.fact_id], ["date"])

    found.sort(key=lambda x: x[0])
    names = {
        "medication": "medicine",
        "lab": "lab result",
        "imaging": "imaging study",
        "pathology": "pathology result",
        "date": "event",
    }
    return [
        FactConflict(
            id=f"cf_{n}",
            kind=kind,
            subject=subject,
            fact_ids=ids,
            fields=fields,
            description=(
                f"The records give different {', '.join(fields)} for the same {names[kind]} ({subject}). "
                "Both are kept; neither has been chosen."
            ),
        )
        for n, (_k, kind, subject, ids, fields) in enumerate(found, start=1)
    ]
