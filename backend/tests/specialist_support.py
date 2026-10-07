"""Helpers for the specialist-ecosystem tests: synthetic golden cases (evals/specialist_routing/cases.yaml) expanded into
`case.v1`, and the same cases expressed as a document plus the extraction output a fake provider returns for it."""

import json
from pathlib import Path
from typing import Any

import yaml

from app.schemas import CaseV1

CASES_FILE = Path(__file__).resolve().parents[2] / "evals" / "specialist_routing" / "cases.yaml"
DATE = "2026-03-12"


def load_cases() -> list[dict[str, Any]]:
    return list(yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))["cases"])


def case_by_id(case_id: str) -> dict[str, Any]:
    return next(c for c in load_cases() if c["id"] == case_id)


def _med(raw: str) -> tuple[str, str | None, str | None]:
    parts = [p.strip() for p in raw.split("|")]
    return parts[0], (parts[1] if len(parts) > 1 else None), (parts[2] if len(parts) > 2 else None)


def build_case(spec: dict[str, Any]) -> CaseV1:
    """The structured case a golden entry describes (record items carry fact ids f_<case>_<n>)."""
    counter = iter(range(1, 1000))

    def ref() -> str:
        return f"f_{spec['id']}_{next(counter)}"

    def items(key: str) -> list[dict[str, str]]:
        return [{"text": t, "fact_ref": ref()} for t in spec.get(key, [])]

    def invs(key: str) -> list[dict[str, Any]]:
        return [
            {"name": n, "value": None, "flag": None, "date": DATE, "fact_ref": ref()}
            for n in spec.get(key, [])
        ]

    meds = []
    for raw in spec.get("meds", []):
        name, dose, freq = _med(raw)
        meds.append({"name": name, "dose": dose, "freq": freq, "start": None, "fact_ref": ref()})
    doc = {
        "schema_version": "case.v1",
        "case_id": f"c_{spec['id']}",
        "demographics": {"age": spec["age"], "sex": spec["sex"]},
        "chief_concern": spec["chief"],
        "symptoms": [{"text": t, "onset": None, "fact_ref": ref()} for t in spec.get("symptoms", [])],
        "diagnoses": [
            {"name": n, "status": "documented", "fact_ref": ref()} for n in spec.get("diagnoses", [])
        ],
        "history": items("history"),
        "allergies": [],
        "medications": meds,
        "investigations": {
            "labs": invs("labs"),
            "imaging": invs("imaging"),
            "ecg": invs("ecg"),
            "pathology": invs("pathology"),
        },
        "procedures": [],
        "surgeries": [],
        "treatment_history": [],
        "recommendations": [
            {"by": "treating clinician", "text": t, "fact_ref": ref()}
            for t in spec.get("recommendations", [])
        ],
        "proposed": {
            "treatment": spec.get("proposed_treatment", []),
            "procedure": spec.get("proposed_procedure", []),
        },
        "timeline_ref": f"tl_{spec['id']}",
        "unresolved_questions": [],
        "missing_information": [],
        "evidence_refs": [],
        "extensions": {},
    }
    return CaseV1.model_validate(_omit_none(doc))


def _omit_none(node: Any) -> Any:
    """The wire contract refuses nulls on optional fields: leave them out instead."""
    if isinstance(node, dict):
        return {k: _omit_none(v) for k, v in node.items() if v is not None}
    if isinstance(node, list):
        return [_omit_none(v) for v in node]
    return node


def document_for(spec: dict[str, Any]) -> tuple[list[str], str]:
    """The golden entry as page lines plus the extraction JSON a fake provider returns for them.

    The pipeline builds its own case from extracted facts, so this is how a golden case goes through the REAL
    stages (document text, extraction, structuring, routing). Pathology and imaging items become lab/imaging
    facts; a proposed procedure becomes a procedure fact."""
    lines: list[str] = []
    facts: list[dict[str, Any]] = []

    def add(category: str, text: str, **extra: Any) -> None:
        quote = (
            f"{text} on {extra['date']}" if extra.get("date") else text
        )  # the date must be inside the quote
        lines.append(quote)
        facts.append(
            {"category": category, "text": text, "confidence": "high", "page": 1, "snippet": quote, **extra}
        )

    for t in spec.get("symptoms", []):
        add("symptom", t)
    for t in spec.get("diagnoses", []):
        add("diagnosis", t)
    for t in spec.get("history", []):
        add("history", t)
    for raw in spec.get("meds", []):
        name, dose, freq = _med(raw)
        add("medication", " ".join(p for p in (name, dose, freq) if p))
    for t in [*spec.get("labs", []), *spec.get("pathology", [])]:
        add("lab_result", t, date=DATE)
    for t in spec.get("imaging", []):
        add("imaging_finding", t, date=DATE)
    for t in spec.get("ecg", []):
        add("imaging_finding", t, date=DATE)
    for t in spec.get("recommendations", []):
        add("recommendation", t)
    for t in spec.get("proposed_procedure", []):
        add("procedure", t)
    for t in spec.get("proposed_treatment", []):
        add("recommendation", f"Proposed treatment: {t}")
    return lines, json.dumps({"facts": facts})


# ── scripted fake-provider answers for ANY document built by `document_for` ────────────────────────────
def specialist_responder(facts_json: str, doc8: str) -> Any:
    """Specialist and reviewer answers that cite the document's first facts by id and quote their text, so the same
    scripted provider serves every specialist in every golden case. The words are placeholders for plumbing tests,
    not medical content."""
    facts = json.loads(facts_json)["facts"]
    ref = [f"f_{doc8}_{n}" for n in range(1, len(facts) + 1)]

    def generic() -> str:
        first, second = facts[0]["text"], facts[min(1, len(facts) - 1)]["text"]
        findings = [
            {
                "id": "fd1",
                "statement": f"The record documents: {first}.",
                "kind": "patient_fact",
                "importance": "high",
                "fact_refs": [ref[0]],
            },
            {
                "id": "fd2",
                "statement": f"The record also documents: {second}.",
                "kind": "patient_fact",
                "importance": "medium",
                "fact_refs": [ref[min(1, len(facts) - 1)]],
            },
        ]
        return json.dumps(
            {
                "status": "complete",
                "confidence": {"overall": "moderate", "reason": "Based on documented items only."},
                "findings": findings if len(facts) > 1 else findings[:1],
                "uncertainties": [
                    {"id": "u1", "text": "It is not clear how current these records are.", "impact": "medium"}
                ],
                "missing_info": [
                    {
                        "id": "m1",
                        "item": "Results from the last twelve months",
                        "why_it_matters": "They show whether the picture has changed.",
                    }
                ],
                "contradictions": [],
                "considerations": [],
                "questions": [
                    {"id": "q1", "text": "How current are these results?", "priority": 2, "linked_to": ["u1"]}
                ],
                "evidence_refs": [],
                "limitations": ["Only the uploaded documents were reviewed."],
            }
        )

    def medication() -> str:
        meds = [(n, f) for n, f in enumerate(facts) if f["category"] == "medication"]
        body = json.loads(generic())
        body["medication_review"] = {
            "schema_version": "medication_review.v1",
            "medicines": [
                {
                    "id": f"med{n}",
                    "medication": f["text"],
                    "fact_refs": [ref[n]],
                    "purpose": {"status": "not_documented"},
                    "dose": {"status": "not_documented"},
                    "frequency": {"status": "not_documented"},
                    "duration": {"status": "not_documented"},
                }
                for n, f in meds
            ],
            "concerns": [],
            "discussion_points": [],
            "missing_information": ["Duration of treatment"] if meds else [],
            "limitations": ["Only documented medicines were reviewed."],
        }
        return json.dumps(body)

    def review() -> str:
        first = facts[0]["text"]
        return json.dumps(
            {
                "items": [
                    {
                        "text": f"The record documents: {first}.",
                        "kind": "patient_fact",
                        "group": "fact",
                        "confidence": "high",
                        "derived_from": ["cl_general_medicine_fd1"],
                    }
                ]
            }
        )

    return {
        "SpecialistModelOutput:general": lambda request: generic(),
        "SpecialistModelOutput:medication": lambda request: medication(),
        "ReviewModelOutput": lambda request: review(),
    }


def relaxed_reading_policy(*, plan: str = "routed", **limits: int) -> Any:
    """The shipped policy with the reading-level ceiling raised (and optionally limits changed): golden cases use long
    medical words that a plain-language report would need a model to simplify, and the offline provider does not. The
    reading-level enforcement itself is covered by its own tests; nothing in the shipped policy file is touched.
    `plan` is `routed` here (the router's own selection, which the routing tests assert); the shipped policy plans
    every enabled specialist (`all_enabled`), covered by test_all_specialists.py."""
    from app.orchestration.policy import Limits, OrchestrationPolicy, Reading, Specialists

    policy = OrchestrationPolicy.from_file()
    update: dict[str, Any] = {
        "reading": Reading(max_grade=12, max_section_grade=14, when_unmet="needs_review"),
        "specialists": Specialists.model_validate(policy.specialists.model_dump() | {"plan": plan}),
    }
    if limits:
        update["limits"] = Limits.model_validate(policy.limits.model_dump() | limits)
    return policy.model_copy(update=update)
