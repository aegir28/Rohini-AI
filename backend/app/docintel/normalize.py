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

ProvenanceStatus = Literal[
    "verified",
    "wrong_document",
    "page_missing",
    "snippet_too_long",
    "snippet_not_found",
    "value_not_in_source",
    "unchecked",
]
MedicationStatus = Literal["active", "stopped", "held", "not_documented"]
ConflictKind = Literal["medication", "lab", "imaging", "pathology", "date"]

# Words that make a finding a suspicion, not an established fact. A hedge that is itself negated ("no
# suspicious
# lesion", "not likely") says the opposite and must not label the finding as suspected.
_HEDGE = re.compile(
    r"\b(?:suspect\w*|suspicious|possib(?:le|ly)|probab(?:le|ly)|likely|query|questionable|equivocal|"
    r"indeterminate|cannot\s+(?:be\s+)?(?:exclude\w*|rule\w*\s+out)|(?:may|might|could)\s+(?:represent|be|indicate|reflect)|"
    r"suggestive\s+of|\?)",
    re.I,
)
_NEGATED_HEDGE = re.compile(
    r"\b(?:no|not|without|nor|never|un)\s+(?:\w+\s+)?(?:suspect\w*|suspicious|possib(?:le|ly)|probab(?:le|ly)|likely)\b",
    re.I,
)


def is_hedged(text: str) -> bool:
    """True when the wording is a suspicion ("possibly atypical", "suspicious nodule", "cannot be
    excluded")."""
    stripped = _NEGATED_HEDGE.sub(" ", text)
    return bool(_HEDGE.search(stripped))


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
_UNIT_BASE = r"(?:mcg|miu|uiu|µiu|µg|ug|mg|kg|ng|pg|g|ml|dl|l|iu|units?|u|meq|mmol|mmhg)"
# A unit is recognised whole or not at all: mg/dL, mmol/L, g/dL, ng/L, mg/5 mL. "mg/kg/day" is not recognised,
# so no unit is recorded for it (never a truncated one).
_UNIT = rf"(?:{_UNIT_BASE}(?:\s*/\s*(?:\d+(?:\.\d+)?\s*)?{_UNIT_BASE})?|%)"
# A strength is the whole run of numbers before the unit: "500", "500-1000" (range), "49/51" or "5/160/12.5"
# (fixed-dose combination). Matching only the last number turned "49/51 mg" into "51 mg" (another strength).
_DOSE = re.compile(rf"(?<![\d./])(\d+(?:\.\d+)?(?:\s*[-/]\s*\d+(?:\.\d+)?)*)\s*({_UNIT})(?![A-Za-z/%])", re.I)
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
_ROUTE_WORDS = "|".join(_ROUTES)
_ROUTE = re.compile(rf"\b({_ROUTE_WORDS})\b", re.I)
_FREQ_SRC = (
    r"(?:once daily|twice daily|thrice daily|three times (?:a|per) day|two times (?:a|per) day|"
    r"\d+ times (?:a|per) day|(?:two|three|four|\d+) times daily|once a day|twice a day|every \d+ hours?|"
    r"every (?:other )?day|weekly|"
    r"once weekly|at night|at bedtime|as needed|prn|od|bd|bid|tid|tds|qid|qd|hs|\d-\d-\d|daily)"
)
_FREQ = re.compile(rf"\b({_FREQ_SRC})\b", re.I)
_FORM = (
    r"(?:tablets?|tabs?|capsules?|caps?|solution|suspension|syrup|drops?|cream|ointment|gel|spray|inhaler|"
    r"injection|infusion|patch|dose|formulation)"
)
# A route counts only in an administration context: after a dose or frequency, before a dosage form,
# or labelled.
# "Oral hypoglycemic agent" is a drug class, not a route.
_ROUTE_CONTEXT = re.compile(
    rf"(?:(?<![A-Za-z])(?:{_UNIT})\s*,?\s*(?:via\s+|by\s+)?(?P<a>{_ROUTE_WORDS})\b)"
    rf"|(?:\b{_FREQ_SRC}\s*,?\s*(?:via\s+|by\s+)?(?P<b>{_ROUTE_WORDS})\b)"
    rf"|(?:\b(?P<c>{_ROUTE_WORDS})\s+{_FORM}\b)"
    rf"|(?:\broute\s*[:=-]\s*(?P<d>{_ROUTE_WORDS})\b)"
    rf"|(?:\bvia\s+(?:the\s+)?(?P<e>{_ROUTE_WORDS})\s+route\b)",
    re.I,
)
_DURATION = re.compile(r"\bfor\s+(\d+\s*(?:day|week|month|year)s?)\b", re.I)
_INDICATION = re.compile(
    r"\b(?:indicated for|prescribed for|to treat|for)\s+(?!\d)([A-Za-z][A-Za-z0-9 '\-]{2,60}?)"
    r"(?=\s*(?:[,.;()]|since|from|started|stopped|every|daily|twice|once|orally|$))",
    re.I,
)
# Words that make a "for X" phrase a meal, a time, a trip or a duration, not a documented medical purpose.
_NOT_A_PURPOSE = re.compile(
    r"\b(?:breakfast|lunch|dinner|meals?|food|travel|holiday|morning|evening|night|weekend|convenience|comfort|"
    r"days?|weeks?|months?|years?|use|use only)\b",
    re.I,
)
_NEGATOR = re.compile(r"\b(?:not|no|never|without|cannot|unable|non)\b|n't\b", re.I)
_DATE_TOKEN = (
    r"(\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{4}|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}|"
    r"[A-Za-z]{3,9}\.?,?\s+\d{4}|\d{4})"
)
_START = re.compile(rf"\b(?:started|started on|commenced|initiated|since)\s+{_DATE_TOKEN}", re.I)
_STOP = re.compile(rf"\b(?:stopped|stopped on|discontinued|ceased|withdrawn)\s+(?:on\s+)?{_DATE_TOKEN}", re.I)
_STOPPED = re.compile(r"\b(?:stopped|discontinued|ceased|withdrawn)\b", re.I)
_NO_LONGER = re.compile(r"\bno longer (?:taking|taken|using|on|takes?)\b", re.I)
_NOT_TAKING = re.compile(r"\b(?:not|never)\s+(?:currently\s+)?(?:taking|taken|using|on)\b", re.I)
_HELD = re.compile(r"\b(?:on hold|withheld|held)\b", re.I)
# Only wording that clearly states present use. A bare "current" or "taking" is not enough.
_ACTIVE = re.compile(
    r"\b(?:currently (?:taking|on|using)|ongoing|is (?:taking|using)|has been (?:taking|using))\b", re.I
)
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
    "h": "high",
    "low": "low",
    "decreased": "low",
    "reduced": "low",
    "l": "low",
    "abnormal": "abnormal",
    "critical": "critical",
}
# A flag is an explicit result marker: right after the value and unit, or at the very end ("... 8.2 % high",
# "... 190 mg/dL H"). Words inside the test name ("High sensitivity troponin", "low density lipoprotein")
# never count.
_FLAG_WORD = r"(?:(?i:high|low|abnormal|critical|elevated|raised|increased|decreased|reduced)|(?-i:H|L))"
_FLAG_AFTER_VALUE = re.compile(rf"\d\s*(?:(?i:{_UNIT}))?\s*[,;(]?\s*({_FLAG_WORD})\)?(?=\s*(?:[,.;()]|$))")
_FLAG_TRAILING = re.compile(rf"\s({_FLAG_WORD})\)?\s*[.;]?\s*$")
_REF = re.compile(
    r"(?:ref(?:erence)?(?:\s+range)?|normal(?:\s+range)?|target)\s*[:=]?\s*"
    r"((?:(?:below|under|up\s+to|less\s+than|above|over|greater\s+than)\s+|[<>]=?\s*)?\d+(?:\.\d+)?(?:\s*(?:-|\u2013|to)\s*\d+(?:\.\d+)?)?\s*[A-Za-z%/µ]*)",
    re.I,
)
_COLLECTED = re.compile(rf"\bcollected\s+(?:on\s+)?{_DATE_TOKEN}", re.I)

_MODALITY_SRC = (
    r"(?:x-?ray|radiograph|ct(?:\s+scan)?|mri|ultrasound|usg|sonography|echocardiogram|echo|pet(?:-ct)?|"
    r"mammogra\w+|dexa|angiogra\w+|doppler)"
)
_MODALITY = re.compile(rf"\b({_MODALITY_SRC})\b", re.I)
# A body region is read only from study wording like "MRI of the lumbar spine". "CT scan for chest pain"
# gives the
# reason for the study, not a region, so "for" is never accepted.
_REGION = re.compile(
    rf"\b{_MODALITY_SRC}\s+of\s+(?:the\s+)?([A-Za-z][A-Za-z \-]{{2,40}}?)"
    r"(?=\s+(?:shows?|showed|reveals?|revealed|demonstrates?|reported|noted|seen|is|was|are|were|performed|done|"
    r"with|on|dated|:|-|,|\.|\()|\s*[:,.(]|$)",
    re.I,
)
# A specimen is a short noun phrase. Anything with a verb in it ("patient was sent") is not one.
_NOT_A_SPECIMEN = re.compile(
    r"\b(?:was|were|is|are|sent|taken|performed|showed|shows|revealed|reveals|done|received|submitted|"
    r"obtained|reported|patient)\b",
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


def _negated_before(text: str, pos: int, words: int = 4) -> bool:
    """A negator within the last few words of the same clause before `pos` ("not for pregnancy")."""
    head = re.split(r"[,;.]", text[:pos])[-1].split()[-words:]
    return bool(_NEGATOR.search(" ".join(head)))


def _medication_status(whole: str) -> tuple[MedicationStatus, bool]:
    """(status, negated). A negated statement is never turned into a positive one: "not taking" and "was not
    discontinued" leave the status undocumented and are flagged; "no longer taking" is a stop."""
    if _NO_LONGER.search(whole):
        return "stopped", False
    negated = bool(_NOT_TAKING.search(whole))
    for pattern, status in ((_STOPPED, "stopped"), (_HELD, "held"), (_ACTIVE, "active")):
        for m in pattern.finditer(whole):
            if _negated_before(whole, m.start()):
                negated = True
            elif not negated:
                return status, False  # type: ignore[return-value]
    return "not_documented", negated


def _purpose(text: str) -> str | None:
    for m in _INDICATION.finditer(text):
        phrase = _tidy(m[1])
        if not phrase:
            continue
        plausible = len(phrase.split()) <= 8 and not _NOT_A_PURPOSE.search(phrase)
        if plausible and not _negated_before(text, m.start()):
            return phrase
    return None


def _route(whole: str) -> str | None:
    for m in _ROUTE_CONTEXT.finditer(whole):
        word = next(g for g in m.groups() if g)
        if not _negated_before(whole, m.start(next(i for i, g in enumerate(m.groups(), 1) if g)), 2):
            return _ROUTES[word.lower()]
    return None


def _unit(raw: str | None) -> str | None:
    return re.sub(r"\s*/\s*", "/", _tidy(raw) or "") or None


_DOSE_AHEAD = r"[A-Za-z_][\w-]*\s+\d+(?:\.\d+)?\s*(?:mg|mcg|µg|g|ml|iu|units?|%)\b"
_NEXT_MED = re.compile(rf"[;\n]|,\s*(?={_DOSE_AHEAD})|\s+and\s+(?={_DOSE_AHEAD})", re.I)


def own_segment(quote: str, label: str) -> str:
    """The part of a source line that belongs to ONE medicine: from its name up to the next one.
    "Metformin 500 mg twice daily; Amlodipine 5 mg once daily" gives each its own frequency. When the
    name is not found in the line, the whole line is returned."""
    name = label.strip()
    i = quote.lower().find(name.lower()) if name else -1
    if i < 0:
        return quote
    rest = quote[i + len(name) :]
    cut = _NEXT_MED.search(rest)
    return name + (rest[: cut.start()] if cut else rest)


def _whole(fact: ExtractedFact, *, own: bool = False) -> str:
    """The words a fact's details are read from: its text, value and unit, and the quote it was verified
    against. The quote is the document's own wording ("Metformin 500 mg Twice daily"), so a frequency or
    duration written there is the document's, not an inference."""
    quote = fact.source.snippet if fact.source else ""
    if own and quote:
        quote = own_segment(quote, fact.text)
    return _SPACE.sub(" ", " ".join(p for p in (fact.text, fact.value, fact.unit, quote) if p))


PLAIN_DOSE = re.compile(r"\d+(?:[.,]\d+)?(?:\s*[-\u2013/]\s*\d+(?:[.,]\d+)?)?")
# A statement that the person takes NO medicine is not a medicine ("take no medicines at all"), whatever the
# model filed it under. It stays in the record as a statement (history), so the contradiction with a listed
# medicine is still visible; it just never becomes a medication card.
_NO_MEDICINES = re.compile(
    r"^\s*(?:i\s+)?(?:(?:do\s*n[o']?t|don'?t|am\s+not|not)\s+(?:take|taking|use|using|on)|take|taking|use|using|"
    r"have|am\s+on)?\s*(?:no|any|none\s+of|zero)\b[^.]{0,30}\b(?:medicines?|medications?|drugs?|pills?|tablets?)\b"
    r"|\b(?:no|not\s+on(?:\s+any)?)\s+(?:regular\s+|current\s+)?(?:medicines?|medications?)\b",
    re.IGNORECASE,
)


def _medication(fact: ExtractedFact) -> MedicationDetail:
    whole = _whole(fact, own=True)
    dose_match = _DOSE.search(whole)
    dose, unit = (dose_match[1].replace(" ", ""), _unit(dose_match[2])) if dose_match else (None, None)
    if dose is None and fact.value and PLAIN_DOSE.fullmatch(fact.value.strip()):
        # Only a number (or range) is a dose. A model that puts the WHOLE line in `value` ("Metformin tablet -
        # twice daily") has not given a dose, and the text must not be shown as one.
        dose, unit = fact.value.strip(), _unit(fact.unit)
    freq = _FREQ.search(whole)
    duration = _DURATION.search(whole)
    start, stop = _START.search(whole), _STOP.search(whole)
    started = parse_date(start[1]) if start else None
    stopped = parse_date(stop[1]) if stop else None
    name = _FORM_WORDS.sub("", fact.text.strip())
    if cut := _NAME_END.search(name):
        name = name[: cut.start()]
    name = name.rstrip(" \t-\u2013\u2014:;,/(")  # "Metformin tablet -" -> "Metformin tablet"
    return _build(
        MedicationDetail,
        name=_tidy(name) or fact.text.strip(),
        dose=dose,
        unit=unit,
        route=_route(whole),
        frequency=_tidy(freq[1]) if freq else None,
        duration=_tidy(duration[1]) if duration else None,
        start=started if started and started.known else None,  # an unreadable "date" is not recorded
        stop=stopped if stopped and stopped.known else None,
        indication=_purpose(fact.text),
        status=_medication_status(whole)[0],
    )


_RESULT_END = re.compile(r"\.\s+(?=[A-Z])|[;\n]")


def _own_result_text(fact: ExtractedFact) -> str:
    """The part of the quote that belongs to this result, up to the next result on the same line,
    so a printed reference range is read for the right test (and only what the document printed)."""
    quote = fact.source.snippet if fact.source else ""
    name = fact.text.strip()
    i = quote.lower().find(name.lower()) if name else -1
    if i < 0:
        return quote
    rest = quote[i:]
    cut = _RESULT_END.search(rest)
    return rest[: cut.start()] if cut else rest


def _lab(fact: ExtractedFact) -> LabDetail:
    whole = _SPACE.sub(" ", " ".join(p for p in (fact.text, fact.value, fact.unit) if p))
    value, unit = fact.value, fact.unit
    if value is None:
        found = _DOSE.search(fact.text)
        if found:
            value, unit = found[1], found[2]
    flag = (
        _FLAG_AFTER_VALUE.search(fact.text) or _FLAG_TRAILING.search(fact.text)
        if re.search(r"\d", fact.text)
        else None
    )
    ref = _REF.search(whole) or _REF.search(_own_result_text(fact))
    collected = _COLLECTED.search(whole)
    return _build(
        LabDetail,
        test=_tidy(re.split(r"[:=]|\s\d", fact.text, maxsplit=1)[0]) or fact.text.strip(),
        value=_tidy(value),
        unit=_unit(unit),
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
    found = _SPECIMEN.search(fact.text)
    specimen = _tidy(found[1]) if found else None
    if specimen and (_NOT_A_SPECIMEN.search(specimen) or len(specimen.split()) > 6):
        specimen = None
    diagnosis = _PATH_DIAG.search(fact.text)
    return _build(
        PathologyDetail,
        specimen=specimen,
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
    if (
        fact.date is None or not fact.date.strip()
    ):  # a blank date is no date, not "a date that cannot be read"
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
        whole = _whole(fact)
        if _medication_status(whole)[1]:
            uncertainty.append(
                "worded as not taken or not stopped: the status is not recorded as active or stopped"
            )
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
        if fact.category == "medication" and _NO_MEDICINES.search(fact.text):
            fact = fact.model_copy(update={"category": "history"})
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
        } and is_hedged(fact.text)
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
    by_id = {f.fact_id: f for f in facts}

    def stated(kind: str, fields: list[str], ids: list[str]) -> str:
        """What each record says, exactly as written, so neither value is hidden ("500 mg and 1000 mg")."""
        out: list[str] = []
        for field in fields:
            values: list[str] = []
            for fid in ids:
                d = by_id[fid].detail if fid in by_id else None
                if kind == "medication" and isinstance(d, MedicationDetail):
                    v = _med_key_fields(d).get(field)
                elif kind == "lab" and isinstance(d, LabDetail):
                    v = (
                        (f"{d.value} {d.unit or ''}".strip() if d.value else None)
                        if field == "value"
                        else d.unit
                    )
                else:
                    v = None
                if v and v not in values:
                    values.append(v)
            if len(values) > 1:
                out.append(f"{field}: {' and '.join(values)}")
        return f" The records say: {'; '.join(out)}." if out else ""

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
                f"The records disagree on the {' and '.join(fields)} of the same {names[kind]} ({subject})."
                f"{stated(kind, fields, ids)} Both are kept; neither has been chosen."
            ),
        )
        for n, (_k, kind, subject, ids, fields) in enumerate(found, start=1)
    ]
