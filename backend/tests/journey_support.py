"""Synthetic end-to-end cases for the patient-journey report.

Each `Case` is entirely fictional: a document (its pages), the person's own description, the facts a model would
extract from each, and what chosen specialists would answer. The offline provider is scripted from it, so the REAL
pipeline (all 51 specialists, verification, cross-review, synthesis, questions, report, trace, PDF) runs end to end
without a network call. The words of the scripted answers are test data: they exercise plumbing and content rules,
they are not medical advice."""

import hashlib
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.agents.registry import SpecialtyRegistry
from app.ai.types import ModelRequest
from app.orchestration.policy import OrchestrationPolicy
from app.orchestration.results import RunResults, parse_results
from tests.docs_support import make_pdf
from tests.image_support import ImageSpec
from tests.orch_support import DOC8, Rig, drive, make_rig

OWN8 = "own_desc"


def fact(category: str, text: str, snippet: str, page: int = 1, **extra: Any) -> dict[str, Any]:
    return {
        "category": category,
        "text": text,
        "confidence": "high",
        "page": page,
        "snippet": snippet,
        **extra,
    }


def quiet() -> dict[str, Any]:
    """A perspective with nothing to add: the specialist prompt's own "no material concern" answer."""
    return {
        "status": "complete",
        "confidence": {"overall": "moderate", "reason": "Nothing in the record points to a concern here."},
        "findings": [],
        "uncertainties": [],
        "missing_info": [],
        "contradictions": [],
        "considerations": [],
        "questions": [],
        "evidence_refs": [],
        "limitations": ["No material concern for this perspective based on the available information."],
    }


@dataclass
class Case:
    name: str
    pages: list[str]
    doc_facts: list[dict[str, Any]]
    own_text: str
    own_facts: list[dict[str, Any]] = field(default_factory=list)
    specialists: dict[str, dict[str, Any]] = field(default_factory=dict)  # id -> specialist answer body
    failing: set[str] = field(default_factory=set)  # specialists whose answers never validate
    review_items: list[dict[str, Any]] = field(default_factory=list)
    model_questions: list[dict[str, Any]] = field(default_factory=list)
    images: list[ImageSpec] = field(default_factory=list)  # uploaded images and their scripted vision answers

    def doc_ref(self, n: int) -> str:
        return f"f_{DOC8}_{n}"

    def own_ref(self, n: int) -> str:
        return f"f_{OWN8}_{n}"


def _spec_of(request: ModelRequest, focuses: dict[str, str]) -> str | None:
    text = "\n".join(m.content for m in request.messages)
    hits = [sid for sid, focus in focuses.items() if focus and focus in text]
    return hits[0] if len(hits) == 1 else None


def default_review(request: ModelRequest) -> dict[str, Any]:
    """The Medication Safety answer when a case does not script one: every medicine in the case record reviewed,
    each purpose / dose / frequency / duration exactly as the record states it ("not documented" where it is silent)."""
    text = "\n".join(m.content for m in request.messages)
    start = text.index("{", text.index("<<CASE CONTEXT"))
    record, _ = json.JSONDecoder().raw_decode(text[start:])
    entries = []
    for m in record.get("medications", []):

        def claim(value: Any) -> dict[str, Any]:
            return {"status": "documented", "value": value} if value else {"status": "not_documented"}

        entries.append(
            {
                "id": f"med_{m['fact_ref']}",
                "medication": m["name"],
                "fact_refs": [m["fact_ref"]],
                "purpose": claim(m.get("indication")),
                "dose": claim(m.get("dose")),
                "frequency": claim(m.get("freq")),
                "duration": claim(m.get("duration")),
            }
        )
    return {
        **quiet(),
        "medication_review": {
            "schema_version": "medication_review.v1",
            "medicines": entries,
            "concerns": [],
            "discussion_points": [],
            "missing_information": [],
            "limitations": ["Only documented medicines were reviewed."],
        },
    }


async def run_case(
    case: Case,
    *,
    policy: OrchestrationPolicy | None = None,
    provider_name: str = "fake",
    config: Any = None,
    extra_responders: dict[str, Any] | None = None,
    prepare: Callable[[Rig], None] | None = None,
) -> tuple[Rig, RunResults]:
    registry = SpecialtyRegistry.from_file()
    focuses = {s.id: s.focus for s in registry.specs()}
    assert len(set(focuses.values())) == len(focuses), (
        "specialist focus lines must be unique for the scripted rig"
    )

    def facts(request: ModelRequest) -> str:
        body = request.messages[-1].content
        own = case.own_text[:30] in body
        return json.dumps({"facts": case.own_facts if own else case.doc_facts})

    def specialist(request: ModelRequest) -> str:
        sid = _spec_of(request, focuses)
        if sid in case.failing:
            return "this is not json"
        body = case.specialists.get(sid or "") or (
            default_review(request) if sid == "medication_safety" else quiet()
        )
        return json.dumps(body)

    by_sha = {i.sha: i for i in case.images}

    def vision(request: ModelRequest) -> str:
        spec_ = by_sha.get(hashlib.sha256(request.images[0].data).hexdigest()) if request.images else None
        if spec_ is None or spec_.answer is None:
            return "this is not valid json"
        return json.dumps(spec_.answer)

    def review(_: ModelRequest) -> str:
        return json.dumps({"items": case.review_items})

    def questions(_: ModelRequest) -> str:
        return json.dumps({"questions": case.model_questions})

    rig = await make_rig(
        responders={
            "FactsModelOutput": facts,
            "SpecialistModelOutput:general": specialist,
            "SpecialistModelOutput:medication": specialist,
            "ImageAnalysisOutput": vision,
            "ReviewModelOutput": review,
            "QuestionsModelOutput": questions,
            **(extra_responders or {}),
        },
        pdf=make_pdf(case.pages) if case.pages else None,
        pdf_document=bool(case.pages),
        extra_docs=[(i.doc_id, i.mime, i.data) for i in case.images],
        registry=registry,
        enabled=tuple(registry.enabled_ids()),
        concern=case.own_text,
        policy=policy,
        provider_name=provider_name,
        config=config,
    )
    if prepare is not None:
        prepare(rig)  # for example: give the gateway a Challenger model before the run starts
    await drive(rig)
    rows = [
        (a.kind, a.key, a.status, a.payload)
        for (rid, _k, _key), a in rig.store.artifacts.items()
        if rid == rig.run_id
    ]
    results = parse_results(rig.run_id, uuid.uuid4(), "case_analysis", rows)
    return rig, results


SECTION_TITLES = {
    1: "Your case summary",
    2: "What your records actually show",
    3: "Your medicines: what the records say",
    4: "Tests already in your records",
    5: "What is missing, and why it matters",
    6: "Your symptoms and your current treatment",
    7: "What the specialist reviews found",
    8: "Important issues to talk about with a doctor",
    9: "Questions for your current doctor",
    10: "Questions for a second-opinion doctor",
    11: "Where this report comes from",
    12: "What cannot be determined, and safety",
}


def pdf_text(results: RunResults, titles: dict[str, str] | None = None) -> str:
    """The report as plain text, exactly the items the website shows (the product generates no PDF report).
    Kept under its old name so the many tests that read the whole report keep working."""
    del titles
    assert results.report is not None
    lines = [SECTION_TITLES[s.number] for s in results.report.sections]
    for s in results.report.sections:
        for i in s.items:
            lines.append(i.text)
            lines += [str(v) for v in (i.meta or {}).values()]
    lines += [q.text for q in results.questions]
    return "\n".join(lines)


def section(results: RunResults, number: int) -> list[Any]:
    assert results.report is not None
    return next(s for s in results.report.sections if s.number == number).items


def texts(results: RunResults, number: int) -> list[str]:
    return [i.text for i in section(results, number)]
