"""Two waits that were serial are now parallel, with the same results.

1. interim_comparison: the Interim Doctor reconciled 10 synthesis items in ONE call that took 51 s (the call is as slow
   as what it writes). A small case is now split across the parallel calls, about 4 items each.
2. evidence_retrieval: 24 reference searches (one database session each, about 1 s) ran one after another, 25 s, and the
   specialist fan-out waited for them. They now run together and are merged in the same order."""

import asyncio
import json
import time
from typing import Any

import pytest

from app.evidence.embedding import HashingEmbedder
from app.evidence.library import load_library
from app.evidence.vector import InMemoryVectorRetriever
from app.orchestration import interim_doctor as interim
from app.orchestration.contracts import ReferenceEvidenceArtifact
from app.orchestration.service import (
    COMPARISON_CHUNK_ITEMS,
    COMPARISON_TARGET_CHUNK_ITEMS,
    MAX_PARALLEL_COMPARISON_CHUNKS,
)
from tests.journey_cases import diabetes_case
from tests.journey_support import run_case
from tests.orch_support import drive, make_rig

pytestmark = pytest.mark.anyio


# ── the split ─────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("n", [0, 1, 3, 4, 5, 10, 12, 13, 24, 36, 37, 55, 100])
def test_every_item_is_in_exactly_one_chunk_in_order_and_no_chunk_is_over_the_limit(n: int) -> None:
    items = list(range(n))
    chunks = interim.balanced_chunks(items, 12, 4, 3)
    assert [i for c in chunks for i in c] == items
    assert all(len(c) <= 12 for c in chunks)
    if n:
        assert max(map(len, chunks)) - min(map(len, chunks)) <= 1, "evenly sized"


def test_a_small_case_is_split_across_the_parallel_calls_and_a_large_one_is_not_split_more_than_before() -> (
    None
):
    assert [len(c) for c in interim.balanced_chunks(list(range(10)), 12, 4, 3)] == [4, 3, 3]
    assert [len(c) for c in interim.balanced_chunks(list(range(3)), 12, 4, 3)] == [3], "too small to split"
    # 55 items needed 5 calls of at most 12 before; still 5 calls (now evenly sized)
    assert len(interim.balanced_chunks(list(range(55)), 12, 4, 3)) == len(
        interim.chunked(list(range(55)), 12)
    )
    assert interim.balanced_chunks([], 12, 4, 3) == [[]] == interim.chunked([], 12)


async def test_the_comparison_of_a_small_case_is_asked_in_parallel_chunks_and_every_item_gets_a_stance() -> (
    None
):
    seen: list[list[str]] = []

    def comparison(request: Any) -> str:
        items = [i["id"] for i in json.loads(request.messages[-1].content)["synthesis_items"]]
        seen.append(items)
        return json.dumps(
            {
                "stances": [
                    {"item_id": i, "stance": "agrees", "reasoning": "Matches the record."} for i in items
                ],
                "revisions": [],
                "unresolved": [],
            }
        )

    rig, _ = await run_case(diabetes_case(), extra_responders={"ComparisonModelOutput": comparison})
    art = await rig.store.get_artifact(rig.run_id, "interim_comparison")
    assert art is not None and art.payload["status"] == "ok"
    asked = [i for c in seen for i in c]
    assert len(asked) == len(set(asked)), "no item asked twice"
    expected = len(
        interim.balanced_chunks(
            asked, COMPARISON_CHUNK_ITEMS, COMPARISON_TARGET_CHUNK_ITEMS, MAX_PARALLEL_COMPARISON_CHUNKS
        )
    )
    assert len(seen) == expected
    if len(asked) > COMPARISON_TARGET_CHUNK_ITEMS:
        assert len(seen) > 1, "a case this size used to be one call"
    assert {s["item_id"] for s in art.payload["comparison"]["stances"]} == set(asked)
    assert art.payload["items_unreconciled"] == 0


# ── the retrieval ─────────────────────────────────────────────────────────────────────────────────────
class SlowRetriever:
    """The real in-memory retriever behind a fixed delay per search (a database round trip), counting concurrency."""

    def __init__(self, delay: float, inner: InMemoryVectorRetriever) -> None:
        self.delay, self.inner = delay, inner
        self.calls = 0
        self.in_flight = 0
        self.peak = 0

    async def retrieve(self, query: Any) -> Any:
        self.calls += 1
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        try:
            await asyncio.sleep(self.delay)
            return await self.inner.retrieve(query)
        finally:
            self.in_flight -= 1


def _reference(delay: float) -> tuple[dict[str, object], SlowRetriever]:
    embedder, library = HashingEmbedder(), load_library()
    slow = SlowRetriever(delay, InMemoryVectorRetriever(embedder, library))
    return {
        "reference_retriever": slow,
        "embedder": embedder,
        "library_version": library.library_version,
    }, slow


async def _stored_sources(delay: float) -> tuple[list[str], float, SlowRetriever]:
    reference, slow = _reference(delay)
    rig = await make_rig(reference=reference)
    started = time.monotonic()
    steps = await drive(rig)
    elapsed = time.monotonic() - started
    assert steps["evidence_retrieval"] == "ok"
    art = await rig.store.get_artifact(rig.run_id, "reference_evidence")
    assert art is not None
    return [s.id for s in ReferenceEvidenceArtifact.model_validate(art.payload).sources], elapsed, slow


async def test_the_searches_run_together_and_store_exactly_the_passages_the_serial_run_stored() -> None:
    fast_ids, _, fast = await _stored_sources(0.0)
    slow_ids, _, slow = await _stored_sources(0.05)
    assert slow_ids == fast_ids and slow_ids, "same passages, same order"
    assert slow.calls == fast.calls
    assert slow.peak > 1, "more than one search was in flight at the same time"
    assert slow.peak <= 8, "bounded: the database pool is shared with the rest of the run"


async def test_the_stored_passages_equal_what_asking_one_after_another_would_have_stored() -> None:
    """An independent baseline: the old serial loop, re-run here over the case the stage saw."""
    from app.evidence.contracts import RetrievalQuery
    from app.orchestration.contracts import CaseContext
    from app.orchestration.service import MAX_REFERENCE_PASSAGES, MAX_RETRIEVAL_QUERIES

    reference, slow = _reference(0.02)
    rig = await make_rig(reference=reference)
    await drive(rig)
    ctx_art = await rig.store.get_artifact(rig.run_id, "case_context")
    stored = await rig.store.get_artifact(rig.run_id, "reference_evidence")
    assert ctx_art is not None and stored is not None
    ctx = CaseContext.model_validate(ctx_art.payload)

    best: dict[str, Any] = {}
    for item in ctx.evidence_index[:MAX_RETRIEVAL_QUERIES]:
        query = item.snippet.strip()[:500]
        if not query:
            continue
        for hit in await slow.inner.retrieve(RetrievalQuery(text=query, k=3, origin="external_reference")):
            if hit.item.id not in best or hit.score > best[hit.item.id].score:
                best[hit.item.id] = hit
    found = sorted(best.values(), key=lambda h: (-h.score, h.item.id))[:MAX_REFERENCE_PASSAGES]
    expected = [r.item.external_source.id for r in found if r.item.external_source is not None]
    got = [s.id for s in ReferenceEvidenceArtifact.model_validate(stored.payload).sources]
    assert expected and got == expected
