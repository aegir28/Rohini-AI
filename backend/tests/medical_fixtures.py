"""Deterministic, invented medical documents for the evidence layer. Every sentence is made up for plumbing
tests; none is medical content or advice. Facts are written the way a text extractor would hand them over: the
quoted snippet is a line of the page it cites."""

import uuid
from collections.abc import Sequence
from typing import Any

from app.docintel.contracts import DocumentText, ExtractedFact, PageText
from app.orchestration.store import CaseInputs

OWNER = uuid.UUID("11111111-1111-4111-8111-111111111111")
CASE = uuid.UUID("22222222-2222-4222-8222-222222222222")
INPUTS = CaseInputs(CASE, OWNER, "Second opinion on my records.", None, "second_opinion", 52, "F", [])


def fx(
    fid: str,
    doc: str,
    category: str,
    text: str,
    *,
    date: str | None = None,
    value: str | None = None,
    unit: str | None = None,
    page: int = 1,
    snippet: str | None = None,
    confidence: str = "high",
) -> ExtractedFact:
    raw: dict[str, Any] = {
        "id": fid,
        "doc_id": doc,
        "category": category,
        "text": text,
        "value": value,
        "unit": unit,
        "date": date,
        "entities": [],
        "confidence": confidence,
        # A fact's date must be inside the quote it cites, so a dated fact quotes its date.
        "source": {
            "doc_id": doc,
            "page": page,
            "snippet": snippet or (f"{text} on {date}" if date else text),
        },
    }
    return ExtractedFact.model_validate({k: v for k, v in raw.items() if v is not None})


def pages_for(doc: str, facts: Sequence[ExtractedFact], extra: Sequence[str] = ()) -> DocumentText:
    """The text of `doc`: each fact's snippet on its page, plus any filler lines."""
    by_page: dict[int, list[str]] = {}
    for f in facts:
        if f.doc_id == doc:
            by_page.setdefault(f.source.page, []).append(f.source.snippet)
    n = max(by_page, default=1)
    return DocumentText(
        doc_id=doc,
        pages=[
            PageText(page=p, text="\n".join([*by_page.get(p, []), *extra]), has_text_layer=True)
            for p in range(1, n + 1)
        ],
        extractor="static-fixture",
    )


def texts_for(facts: Sequence[ExtractedFact]) -> dict[str, DocumentText]:
    return {d: pages_for(d, facts) for d in sorted({f.doc_id for f in facts})}


# ── a medicine list (doc_a) and a second, partly contradicting list (doc_b) ──────────────────────────
MEDS_A = [
    fx(
        "m1",
        "doc_a",
        "medication",
        "Tab. Metformin 500 mg twice daily orally for type 2 diabetes, started March 2020",
    ),
    fx("m2", "doc_a", "medication", "Atorvastatin 20 mg at night"),
    fx("m3", "doc_a", "medication", "Aspirin 75 mg once daily, stopped 12 January 2026"),
    fx("m4", "doc_a", "medication", "Amlodipine 5 mg once daily"),
    fx("m5", "doc_a", "medication", "Ramipril"),
]
MEDS_B = [
    fx("m6", "doc_b", "medication", "Metformin 1000 mg twice daily"),
    fx("m7", "doc_b", "medication", "Aspirin 75 mg once daily, currently taking"),
]
# ── laboratory reports: same test, same day, different values (a contradiction to keep) ──────────────
LABS_A = [
    fx("l1", "doc_a", "lab_result", "HbA1c 8.2 % (ref 4.0-5.6 %) high", date="12 April 2026"),
    fx("l2", "doc_a", "lab_result", "Creatinine 1.4 mg/dL", date="12 April 2026"),
    fx("l3", "doc_a", "lab_result", "Sodium 9 mmol/L (reference range: 4-5 mmol/L)", date="12 April 2026"),
]
LABS_B = [fx("l4", "doc_b", "lab_result", "HbA1c 7.1 %", date="2026-04-12")]
# ── imaging and pathology ────────────────────────────────────────────────────────────────────────────
IMAGING_A = [
    fx(
        "i1",
        "doc_a",
        "imaging_finding",
        "MRI of the lumbar spine shows a disc bulge at L4-L5. Impression: mild protrusion",
        date="March 2026",
    )
]
IMAGING_B = [
    fx(
        "i2",
        "doc_b",
        "imaging_finding",
        "MRI of the lumbar spine reported. Impression: no protrusion",
        date="March 2026",
    )
]
PATHOLOGY = [
    fx(
        "p1",
        "doc_a",
        "pathology_finding",
        "Biopsy of left breast shows invasive ductal carcinoma. Diagnosis: invasive ductal carcinoma",
        date="5 February 2026",
    )
]
# ── dates of every kind ──────────────────────────────────────────────────────────────────────────────
DATES = [
    fx("d1", "doc_a", "surgery", "Appendectomy", date="2019"),
    fx("d2", "doc_b", "surgery", "Appendectomy", date="2020"),
    fx("d3", "doc_a", "diagnosis", "Hypertension", date="about 2018"),
    fx("d4", "doc_a", "hospitalization", "Admission for observation", date="10 Jan 2026 to 14 Jan 2026"),
    fx("d5", "doc_a", "symptom", "Chest tightness"),  # no date at all
    fx("d6", "doc_a", "encounter", "Clinic visit", date="05/04/2026"),  # day-first or month-first: unreadable
    fx("d7", "doc_a", "diagnosis", "Possible anaemia", date="2026-02-03"),
    fx("d8", "doc_a", "vital_sign", "Blood pressure 150/95 mmHg", date="2026-02-03"),
]
