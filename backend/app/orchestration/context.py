"""Case structuring: build the structured, de-identified case context from what extraction found.

Deterministic: no model. Free text (the person's concern, fact text) is de-identified here, so `case.v1`
carries no identity, as its contract says. Facts keep their source (document, page, quote), and every fact
becomes an evidence item, so any later statement can be traced to a page.
"""

import re
from collections.abc import Collection, Mapping, Sequence

from app.docintel.contracts import DocumentText, ExtractedFact
from app.docintel.normalize import (
    PLAIN_DOSE,
    ImagingDetail,
    LabDetail,
    MedicationDetail,
    NormalizedFact,
    PathologyDetail,
    normalize_facts,
)
from app.docintel.timeline import build_timeline
from app.evidence.contracts import EvidenceItem
from app.orchestration.contracts import CaseContext, DocumentBrief, FactNote, TimelineEntry
from app.orchestration.own_description import is_own_description
from app.orchestration.store import CaseInputs
from app.orchestration.wire import make
from app.safety.deidentify import deidentify
from app.schemas.case import (
    CaseV1,
    Demographics,
    Diagnosis,
    FactItem,
    InvestigationItem,
    Investigations,
    Medication,
    MissingInformation,
    Proposed,
    Recommendation,
    Symptom,
)

_DATED_CATEGORIES = frozenset(
    {
        "lab_result",
        "imaging_finding",
        "pathology_finding",
        "procedure",
        "surgery",
        "diagnosis",
        "hospitalization",
        "encounter",
        "vital_sign",
        "measurement",
    }
)
_SHOWN_NAMES = 4  # medicine names listed on one missing-information line
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}")
_DMY = re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b")
_MY = re.compile(r"\b([A-Za-z]{3,9})\.?,?\s+(\d{4})\b")
_MONTHS = {
    m: i
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1
    )
}
_SUSPECTED = re.compile(r"\b(?:suspect\w*|possible|probable|likely|query|\?)", re.I)
_ECG = re.compile(r"\b(?:ecg|ekg|electrocardiogram)\b", re.I)


def clean(text: str) -> str:
    return deidentify(text).text


def to_iso_date(value: str | None) -> str | None:
    """An ISO date from what a document wrote ("2026-04-12", "12 April 2026", "April 2026"), else None."""
    if not value:
        return None
    if _ISO.match(value):
        return value[:10]
    if m := _DMY.search(value):
        month = _MONTHS.get(m.group(2)[:3].lower())
        if month:
            return f"{m.group(3)}-{month:02d}-{int(m.group(1)):02d}"
    if m := _MY.search(value):
        month = _MONTHS.get(m.group(1)[:3].lower())
        if month:
            return f"{m.group(2)}-{month:02d}-01"
    return None


def _value(fact: ExtractedFact) -> str | None:
    parts = [p for p in (fact.value, fact.unit) if p]
    return clean(" ".join(parts)) if parts else None


# Fields of a normalised fact that carry the document's own words (de-identified); everything else is structure.
_TEXT_KEYS = frozenset(
    {
        "label",
        "snippet",
        "value",
        "unit",
        "text",
        "name",
        "dose",
        "route",
        "frequency",
        "duration",
        "indication",
        "test",
        "reference_range",
        "modality",
        "body_region",
        "impression",
        "finding",
        "specimen",
        "diagnosis",
        "uncertainty",
        "missing",
        "section",
        "description",
        "subject",
    }
)


def _clean_tree(node: object, key: str | None = None) -> object:
    if isinstance(node, dict):
        return {k: _clean_tree(v, k) for k, v in node.items()}
    if isinstance(node, list):
        return [_clean_tree(v, key) for v in node]
    if isinstance(node, str) and key in _TEXT_KEYS:
        return clean(node)
    return node


def _clean_fact(fact: NormalizedFact) -> NormalizedFact:
    """The same fact with the document's wording de-identified. Ids, dates, categories and the provenance
    verdict are untouched, so the trail still resolves."""
    return NormalizedFact.model_validate(_clean_tree(fact.model_dump(mode="json", exclude_none=True)))


def _gaps(
    facts: Sequence[NormalizedFact], unreadable: int, image_docs: Collection[str] = ()
) -> list[MissingInformation]:
    """What the documents do not say that this kind of record normally would (one line per kind, not per fact)."""
    out: list[MissingInformation] = []
    if unreadable:
        out.append(
            MissingInformation(
                item=f"{unreadable} document(s) could not be read",
                why_matters="They have no text layer and OCR is not available, so their content is not in the record.",
            )
        )
    # The person's own description has no dates and no prescriptions to check: only documents are held to that.
    facts = [f for f in facts if not is_own_description(f.doc_id) and f.doc_id not in image_docs]
    undated = [f for f in facts if not f.date.known and f.category in _DATED_CATEGORIES]
    if undated:
        out.append(
            MissingInformation(
                item=f"Dates for {len(undated)} documented finding(s)",
                why_matters="Without a readable date a finding cannot be placed on the timeline.",
            )
        )
    for field in ("dose", "frequency", "documented purpose"):
        names = sorted(
            {
                f.detail.name if isinstance(f.detail, MedicationDetail) else f.label
                for f in facts
                if f.category == "medication" and field in f.missing
            }
        )
        if names:
            shown = ", ".join(names[:_SHOWN_NAMES]) + (
                f" and {len(names) - _SHOWN_NAMES} more" if len(names) > 5 else ""
            )
            out.append(
                MissingInformation(
                    item=f"The {field} of: {shown}",
                    why_matters="The record does not state it, and it is not assumed.",
                )
            )
    return out


def build_case_context(
    inputs: CaseInputs,
    facts: Sequence[ExtractedFact],
    documents: Sequence[DocumentBrief],
    unreadable_documents: int,
    texts: Mapping[str, DocumentText] | None = None,
    unreadable_kinds: Sequence[str] = (),
) -> CaseContext:
    """With `texts`, every fact is re-checked against the page it cites and a fact that fails is left out
    (counted in `unverified_facts_dropped`); without them the facts are used as given and marked `unchecked`."""
    normalised = normalize_facts(facts, texts)
    kept_ids = {f.fact_id for f in normalised.facts}
    kept = [f for f in facts if f.id in kept_ids]
    detail = {f.fact_id: _clean_fact(f) for f in normalised.facts}

    symptoms: list[Symptom] = []
    diagnoses: list[Diagnosis] = []
    history: list[FactItem] = []
    allergies: list[FactItem] = []
    meds: list[Medication] = []
    procedures: list[FactItem] = []
    surgeries: list[FactItem] = []
    treatment_history: list[FactItem] = []
    recs: list[Recommendation] = []
    labs: list[InvestigationItem] = []
    imaging: list[InvestigationItem] = []
    ecg: list[InvestigationItem] = []
    pathology: list[InvestigationItem] = []
    timeline: list[TimelineEntry] = []

    # The category after normalisation: a "medication" that is really a statement of taking no medicine is history.
    category_of = {f.fact_id: f.category for f in normalised.facts}

    for fact in kept:
        text, iso = clean(fact.text), to_iso_date(fact.date)
        d = detail[fact.id].detail
        match category_of.get(fact.id, fact.category):
            case "symptom":
                symptoms.append(
                    make(Symptom, text=text, onset=fact.date and clean(fact.date), fact_ref=fact.id)
                )
            case "diagnosis":
                diagnoses.append(
                    make(
                        Diagnosis,
                        name=text,
                        status="suspected" if _SUSPECTED.search(fact.text) else "documented",
                        fact_ref=fact.id,
                    )
                )
            case "medication":
                m = d if isinstance(d, MedicationDetail) else None
                # `value` is a dose only when it is a number: a model that files the whole line there ("Metformin
                # tablet - twice daily") has given no dose.
                plain = _value(fact) if fact.value and PLAIN_DOSE.fullmatch(fact.value.strip()) else None
                dose = plain or (f"{m.dose} {m.unit or ''}".strip() if m and m.dose else None)
                meds.append(
                    make(
                        Medication,
                        name=clean(m.name) if m else text,
                        dose=dose,
                        freq=m.frequency if m else None,
                        start=m.start.text if m and m.start else None,
                        route=m.route if m else None,
                        duration=m.duration if m else None,
                        stop=m.stop.text if m and m.stop else None,
                        indication=m.indication if m else None,
                        status=m.status if m and m.status != "not_documented" else None,  # unstated: left out
                        fact_ref=fact.id,
                    )
                )
            case "allergy":
                allergies.append(make(FactItem, text=text, fact_ref=fact.id))
            case "procedure":
                procedures.append(make(FactItem, text=text, fact_ref=fact.id))
            case "surgery":
                surgeries.append(make(FactItem, text=text, fact_ref=fact.id))
            case "treatment_history":
                treatment_history.append(make(FactItem, text=text, fact_ref=fact.id))
            case "recommendation":
                recs.append(make(Recommendation, by="document", text=text, fact_ref=fact.id))
            case "lab_result" | "imaging_finding" | "pathology_finding":
                # An undated result is still a result: it belongs with the investigations (its date is left out,
                # never guessed) so tests are reviewed as tests, not buried in history.
                extra: dict[str, str | None] = {}
                if isinstance(d, LabDetail):
                    extra = {"unit": d.unit, "reference_range": d.reference_range, "flag": d.flag}
                elif isinstance(d, ImagingDetail):
                    extra = {
                        "modality": d.modality,
                        "body_region": d.body_region,
                        "impression": d.impression,
                    }
                elif isinstance(d, PathologyDetail):
                    extra = {"specimen": d.specimen, "diagnosis": d.diagnosis}
                name, value = text, _value(fact)
                if isinstance(d, LabDetail):
                    # "HbA1c 8.2 % high" is the test HbA1c with the result 8.2 %: the name and the result are kept apart.
                    name = clean(d.test)
                    value = value or (f"{d.value} {d.unit or ''}".strip() if d.value else None)
                item = make(InvestigationItem, name=name, value=value, date=iso, fact_ref=fact.id, **extra)
                if fact.category == "lab_result":
                    labs.append(item)
                elif fact.category == "pathology_finding":
                    pathology.append(item)
                elif _ECG.search(fact.text):
                    ecg.append(item)
                else:
                    imaging.append(item)
            case _:
                history.append(make(FactItem, text=text, fact_ref=fact.id))
        if iso is not None:
            timeline.append(TimelineEntry(id=f"tl_{fact.id}", date=iso, title=text[:120], fact_id=fact.id))
    timeline.sort(key=lambda e: (e.date, e.id))

    evidence = [
        EvidenceItem(id=f"ev_{f.id}", origin="patient_document", patient_source=f.source) for f in kept
    ]
    proposed = [clean(inputs.proposed_treatment)] if inputs.proposed_treatment else []
    cleaned = list(detail.values())
    case = CaseV1(
        schema_version="case.v1",
        case_id=str(inputs.case_id),
        demographics=Demographics(age=inputs.age_years, sex=inputs.sex),  # type: ignore[arg-type]
        chief_concern=clean(inputs.concern),
        symptoms=symptoms,
        diagnoses=diagnoses,
        history=history,
        allergies=allergies,
        medications=meds,
        investigations=Investigations(labs=labs, imaging=imaging, ecg=ecg, pathology=pathology),
        procedures=procedures,
        surgeries=surgeries,
        treatment_history=treatment_history,
        recommendations=recs,
        proposed=Proposed(treatment=proposed, procedure=[]),
        timeline_ref=f"timeline_{inputs.case_id}",
        unresolved_questions=[],
        missing_information=_gaps(cleaned, unreadable_documents, {d.doc_id for d in documents if d.image_id}),
        evidence_refs=[e.id for e in evidence],
        extensions={},
    )
    conflicts = [
        c.model_copy(update={"subject": clean(c.subject), "description": clean(c.description)})
        for c in normalised.conflicts
    ]
    return CaseContext(
        schema_version="case_context.v1",
        case=case,
        evidence_index=evidence,
        documents=list(documents),
        timeline=timeline,
        unreadable_documents=unreadable_documents,
        unreadable_kinds=list(unreadable_kinds),
        facts=cleaned,
        timeline_detail=build_timeline(cleaned, conflicts),
        conflicts=conflicts,
        uncertainties=[FactNote(fact_id=f.fact_id, text=n) for f in cleaned for n in f.uncertainty],
        unverified_facts_dropped=len(normalised.rejected),
        **({"reanalysis_note": inputs.note.strip()[:1000]} if inputs.note and inputs.note.strip() else {}),
    )


def record_text(case: CaseV1) -> dict[str, str]:
    """fact id -> everything the structured case says about that fact (name, value, unit, date...).

    Verification checks a claim against this AND the quoted snippet: a quote is short, the structured fact
    carries the value and date the model was shown. Nothing here is new information; it is the same record."""
    out: dict[str, list[str]] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            ref = node.get("fact_ref")
            if isinstance(ref, str):
                out.setdefault(ref, []).extend(
                    str(v) for k, v in node.items() if k != "fact_ref" and isinstance(v, str | int | float)
                )
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(case.model_dump(mode="json"))
    return {ref: " ".join(parts) for ref, parts in out.items()}
