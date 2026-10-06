"""The evidence_retrieval stage with a reference retriever: it stores the retrieved passages for the run (and says
where they came from), feeds the verifier's known sources, and stays honest ("skipped") with no retriever."""

import pytest

from app.evidence.embedding import HashingEmbedder
from app.evidence.library import load_library
from app.evidence.vector import InMemoryVectorRetriever
from app.orchestration.contracts import ReferenceEvidenceArtifact
from tests.orch_support import drive, make_rig

pytestmark = pytest.mark.anyio


def reference() -> dict[str, object]:
    embedder, library = HashingEmbedder(), load_library()
    return {
        "reference_retriever": InMemoryVectorRetriever(embedder, library),
        "embedder": embedder,
        "library_version": library.library_version,
    }


async def test_without_a_retriever_the_stage_is_skipped_and_stores_nothing() -> None:
    rig = await make_rig()
    steps = await drive(rig)
    assert steps["evidence_retrieval"] == "skipped"
    assert await rig.store.get_artifact(rig.run_id, "reference_evidence") is None


async def test_with_a_retriever_the_passages_are_stored_with_their_origin() -> None:
    rig = await make_rig(reference=reference())
    steps = await drive(rig)
    assert steps["evidence_retrieval"] == "ok"
    art = await rig.store.get_artifact(rig.run_id, "reference_evidence")
    assert art is not None
    parsed = ReferenceEvidenceArtifact.model_validate(art.payload)
    assert parsed.embedding_model == "hashing-256"
    assert "synthetic" in parsed.library_version
    assert all(s.licence == "synthetic-demo" for s in parsed.sources)
    assert steps["finish"] in {"complete", "partial"}
