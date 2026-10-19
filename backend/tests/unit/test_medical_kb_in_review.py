"""The medical knowledge base reaches the specialists during a review: each one searches its own part, gets a few draft
passages in its own prompt, can cite them, and the verifier checks the citation like any other reference."""

import json
import re
from typing import Any

import pytest

from app.evidence.embedding import HashingEmbedder
from app.evidence.library import load_library
from app.evidence.vector import InMemoryVectorRetriever
from tests.orch_support import DOC8, drive, facts_json, make_rig
from tests.specialist_support import specialist_responder
from tests.unit.test_specialist_evidence_context import prompt_of, reports_and_claims

pytestmark = pytest.mark.anyio

KB_HEADER = "<<MEDICAL KNOWLEDGE BASE PASSAGES FOR YOUR SPECIALTY"
KB_ID = re.compile(r"^(kb\.[a-z0-9-]+#\d+) \(", re.M)


def reference() -> dict[str, object]:
    embedder, library = HashingEmbedder(), load_library(packs=True)
    return {
        "reference_retriever": InMemoryVectorRetriever(embedder, library),
        "embedder": embedder,
        "library_version": library.library_version,
    }


def kb_ids(request: Any) -> list[str]:
    text = prompt_of(request)
    return KB_ID.findall(text.split(KB_HEADER, 1)[1]) if KB_HEADER in text else []


def citing_kb(base: Any) -> Any:
    def respond(request: Any) -> str:
        body = json.loads(base(request))
        ids = kb_ids(request)
        if ids:
            sid = ids[0]
            passage = prompt_of(request).split(f"{sid} (", 1)[1].split("): ", 1)[1].splitlines()[0]
            body["findings"].append(
                {
                    "id": "fd_kb",
                    "statement": passage.split(".")[0] + ".",
                    "kind": "external_evidence",
                    "importance": "low",
                    "fact_refs": [],
                    "source_ids": [sid],
                }
            )
        return json.dumps(body)

    return respond


async def test_specialists_get_draft_knowledge_base_passages_in_their_own_prompt() -> None:
    rig = await make_rig(reference=reference())
    await drive(rig)
    calls = [r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"]
    with_kb = [r for r in calls if kb_ids(r)]
    assert with_kb, "at least some specialists received knowledge-base passages"
    for r in with_kb:
        text = prompt_of(r)
        block = text.split(KB_HEADER, 1)[1]
        assert "draft" in block and len(kb_ids(r)) <= 3, "small, and marked draft"
        # they sit in the specialist's own (last) part of the prompt, after the shared case and evidence
        assert (
            text.index("<<CASE CONTEXT")
            < text.index("<<RETRIEVED REFERENCE EVIDENCE")
            < text.index(KB_HEADER)
        )
    stored = [
        a
        for (rid, k, _), a in rig.store.artifacts.items()
        if rid == rig.run_id and k == "specialist_references"
    ]
    assert stored, "the passages are stored per specialist so they can be verified and traced"


async def test_a_specialist_can_cite_a_knowledge_base_passage_and_the_verifier_accepts_it_as_background() -> (
    None
):
    base = specialist_responder(facts_json(), DOC8)
    rig = await make_rig(
        responders={
            "SpecialistModelOutput:general": citing_kb(base["SpecialistModelOutput:general"]),
            "SpecialistModelOutput:medication": base["SpecialistModelOutput:medication"],
        },
        reference=reference(),
    )
    steps = await drive(rig)
    assert steps["finish"] in {"complete", "partial"}
    results = await reports_and_claims(rig)
    cited = [
        (r.specialist, f)
        for r in results.reports
        for f in r.findings
        if f.id == "fd_kb" and f.source_ids and f.source_ids[0].startswith("kb.")
    ]
    assert cited, "a knowledge-base citation is kept"
    agent, finding = cited[0]
    claim = next(c for c in results.claims if c.id == f"cl_{agent}_fd_kb")
    assert claim.external_source_ids == finding.source_ids
    assert claim.status == "partially_supported" and not claim.removed  # background: never "supported"


async def test_without_the_knowledge_base_nothing_changes() -> None:
    embedder, library = HashingEmbedder(), load_library()  # the synthetic library alone
    rig = await make_rig(
        reference={
            "reference_retriever": InMemoryVectorRetriever(embedder, library),
            "embedder": embedder,
            "library_version": library.library_version,
        }
    )
    await drive(rig)
    calls = [r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"]
    assert calls and not any(kb_ids(r) for r in calls)
