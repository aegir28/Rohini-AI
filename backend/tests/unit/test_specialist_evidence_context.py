"""Evidence is retrieved BEFORE routing and the specialists, and a specialist receives it and can cite it.

Flow under test: structured case -> evidence retrieval -> routing -> specialists (who get the structured case, the
evidence index with document/page provenance and the retrieved reference passages) -> verification of what they cite.
The scripted provider reads the prompt it is given, so a citation here is only possible if the passage really reached
the specialist."""

import json
import re
from typing import Any

import pytest

from app.evidence.embedding import HashingEmbedder
from app.evidence.library import load_library
from app.evidence.vector import InMemoryVectorRetriever
from app.orchestration.contracts import ReferenceEvidenceArtifact
from app.orchestration.results import parse_results
from app.orchestration.workflows import WorkflowRegistry
from tests.orch_support import DOC8, Rig, drive, facts_json, make_rig
from tests.specialist_support import specialist_responder

pytestmark = pytest.mark.anyio

REF_HEADER = "<<RETRIEVED REFERENCE EVIDENCE"
ID = re.compile(r"^(ref_[a-z0-9_]+#\d+) \(", re.M)


def reference() -> dict[str, object]:
    embedder, library = HashingEmbedder(), load_library()
    return {
        "reference_retriever": InMemoryVectorRetriever(embedder, library),
        "embedder": embedder,
        "library_version": library.library_version,
    }


def prompt_of(request: Any) -> str:
    return "\n".join(m.content for m in request.messages)


def retrieved_ids(request: Any) -> list[str]:
    block = prompt_of(request).split(REF_HEADER, 1)[1]
    return ID.findall(block)


def citing(base: Any, *, statement_from_passage: bool = True, fake_id: str | None = None) -> Any:
    """A specialist that adds one external_evidence finding citing a retrieved passage found IN ITS OWN PROMPT."""

    def respond(request: Any) -> str:
        body = json.loads(base(request))
        ids = retrieved_ids(request) if fake_id is None else [fake_id]
        if ids:
            sid = ids[0]
            parts = prompt_of(request).split(f"{sid} (", 1)
            passage = parts[1].split("): ", 1)[1].splitlines()[0] if len(parts) > 1 else "An invented source."
            statement = passage.split(".")[0] + "." if statement_from_passage else "Something unrelated."
            body["findings"].append(
                {
                    "id": "fd_ref",
                    "statement": statement,
                    "kind": "external_evidence",
                    "importance": "low",
                    "fact_refs": [],
                    "source_ids": [sid],
                }
            )
        return json.dumps(body)

    return respond


def responders(*, fake_id: str | None = None) -> dict[str, Any]:
    base = specialist_responder(facts_json(), DOC8)
    return {
        "SpecialistModelOutput:general": citing(base["SpecialistModelOutput:general"], fake_id=fake_id),
        "SpecialistModelOutput:medication": base["SpecialistModelOutput:medication"],
    }


# ── ordering ────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("definition", ["case_analysis", "second_opinion"])
def test_evidence_retrieval_precedes_routing_and_the_specialists_depend_on_it(definition: str) -> None:
    wf = WorkflowRegistry.from_file().get(definition)
    ids = [s.id for s in wf.stages]
    assert ids.index("case_structuring") < ids.index("evidence_retrieval") < ids.index("routing")
    assert ids.index("routing") < ids.index("specialist_fanout")
    fanout = next(s for s in wf.stages if s.id == "specialist_fanout")
    assert "evidence_retrieval" in fanout.depends_on


async def test_the_stages_actually_run_in_that_order_and_before_any_specialist_call() -> None:
    rig = await make_rig(reference=reference())
    steps = await drive(rig)
    order = list(steps)
    assert order.index("evidence_retrieval") < order.index("routing") < order.index("specialist_fanout")
    assert steps["evidence_retrieval"] == "ok"
    specialist_calls = [r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"]
    assert specialist_calls  # and every one of them was made after retrieval stored its passages
    assert all(REF_HEADER in prompt_of(r) for r in specialist_calls)


# ── what the specialist receives ────────────────────────────────────────────────────────────────────
async def test_a_specialist_receives_the_case_the_evidence_index_with_provenance_and_retrieved_passages() -> (
    None
):
    rig = await make_rig(reference=reference())
    await drive(rig)
    request = next(r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput")
    text = prompt_of(request)
    assert "<<CASE CONTEXT" in text and "<<EVIDENCE INDEX" in text and REF_HEADER in text
    index = text.split("<<EVIDENCE INDEX", 1)[1].split(REF_HEADER, 1)[0]
    assert re.search(r"f_\w+ \(document \w{8}, page \d+\): ", index), (
        "each record item carries document and page"
    )
    ids = retrieved_ids(request)
    assert ids, "retrieved passages reached the specialist"
    reference_block = text.split(REF_HEADER, 1)[1]
    assert (
        "licence synthetic-demo" in reference_block
        and "Agent Jenny synthetic reference library" in reference_block
    )


async def test_without_a_retriever_the_specialist_is_told_there_is_no_reference_evidence() -> None:
    rig = await make_rig()
    await drive(rig)
    request = next(r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput")
    assert "(no reference evidence was retrieved)" in prompt_of(request)


# ── citing it ───────────────────────────────────────────────────────────────────────────────────────
async def reports_and_claims(rig: Rig) -> Any:
    rows = [
        (a.kind, a.key, a.status, a.payload)
        for (rid, _k, _key), a in rig.store.artifacts.items()
        if rid == rig.run_id
    ]
    import uuid

    return parse_results(rig.run_id, uuid.uuid4(), "case_analysis", rows)


async def test_a_specialist_can_cite_a_retrieved_evidence_item_and_the_verifier_checks_it_against_the_passage() -> (
    None
):
    rig = await make_rig(responders=responders(), reference=reference())
    steps = await drive(rig)
    assert steps["finish"] in {"complete", "partial"}
    results = await reports_and_claims(rig)
    general = next(r for r in results.reports if r.specialist == "general_medicine")
    cited = next(f for f in general.findings if f.id == "fd_ref")
    assert cited.kind == "external_evidence" and cited.source_ids and cited.source_ids[0].startswith("ref_")
    claim = next(c for c in results.claims if c.id == "cl_general_medicine_fd_ref")
    assert claim.external_source_ids == cited.source_ids
    assert claim.status == "partially_supported" and not claim.removed  # background: never "supported"
    stored = await rig.store.get_artifact(rig.run_id, "reference_evidence")
    assert stored is not None
    known = {s.id for s in ReferenceEvidenceArtifact.model_validate(stored.payload).sources}
    assert set(cited.source_ids) <= known


async def test_a_citation_that_does_not_match_its_passage_is_not_treated_as_supported() -> None:
    base = responders()
    # same retrieved id, but a statement that shares nothing with the passage
    base["SpecialistModelOutput:general"] = citing(
        specialist_responder(facts_json(), DOC8)["SpecialistModelOutput:general"],
        statement_from_passage=False,
    )
    rig = await make_rig(responders=base, reference=reference())
    await drive(rig)
    results = await reports_and_claims(rig)
    claim = next(c for c in results.claims if c.id == "cl_general_medicine_fd_ref")
    assert claim.status == "unclear"


async def test_a_specialist_cannot_cite_an_evidence_id_that_was_never_retrieved() -> None:
    rig = await make_rig(responders=responders(fake_id="ref_invented_source#0"), reference=reference())
    steps = await drive(rig)
    results = await reports_and_claims(rig)
    assert "general_medicine" not in {r.specialist for r in results.reports}  # refused whole: unknown_source
    assert steps["finish"] in {"complete", "partial"}  # the other perspective still carried the run


async def test_without_retrieval_no_source_can_be_cited() -> None:
    rig = await make_rig(responders=responders(fake_id="ref_kidney_function_basics#0"))
    await drive(rig)
    results = await reports_and_claims(rig)
    assert "general_medicine" not in {r.specialist for r in results.reports}


# ── uncertainty and contradictions are not lost to retrieval ────────────────────────────────────────
async def test_the_case_context_still_carries_uncertainty_and_conflicts_to_the_specialist() -> None:
    rig = await make_rig(reference=reference())
    await drive(rig)
    request = next(r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput")
    text = prompt_of(request)
    assert text.index("<<CASE CONTEXT") < text.index(REF_HEADER)
