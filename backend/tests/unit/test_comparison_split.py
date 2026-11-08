"""interim_comparison: the Interim Doctor reconciled 10 synthesis items in ONE call that took 51 s (the call is as slow
as what it writes). A small case is now split across the parallel calls, about 4 items each.

(The parallel reference searches of evidence_retrieval were reverted: they ended a production run with a database
error right after case_structuring. See the hotfix PR.)"""

import json
from typing import Any

import pytest

from app.orchestration import interim_doctor as interim
from app.orchestration.service import (
    COMPARISON_CHUNK_ITEMS,
    COMPARISON_TARGET_CHUNK_ITEMS,
    MAX_PARALLEL_COMPARISON_CHUNKS,
)
from tests.journey_cases import diabetes_case
from tests.journey_support import run_case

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
