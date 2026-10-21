"""Task 3: the shared case-context prefix is cache-friendly (same for every specialist, carries one run-scoped cache
key), and fact extraction is cached by document hash (an unchanged file makes no extraction call). Offline."""

import hashlib
from typing import Any

import pytest

from app.ai.gateway import prompt_cache_key
from app.ai.providers.openai import OpenAIProvider
from app.ai.types import ChatMessage, ModelRequest
from app.orchestration.extraction_cache import ExtractionCache, extraction_key
from tests.golden_fracture import golden_case
from tests.journey_support import run_case

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def test_the_cache_key_is_per_run_opaque_and_stable() -> None:
    a, b = prompt_cache_key("run-1"), prompt_cache_key("run-2")
    assert a == prompt_cache_key("run-1") and a != b
    assert a is not None and "run-1" not in a and prompt_cache_key(None) is None


def test_the_openai_payload_carries_the_cache_key_only_when_given() -> None:
    provider = OpenAIProvider.__new__(OpenAIProvider)
    provider._strict, provider._effort = True, None  # type: ignore[attr-defined]
    msgs = (ChatMessage("user", "x"),)
    with_key = provider.build_payload(ModelRequest(model="m", messages=msgs, cache_key="pc_abc"))
    without = provider.build_payload(ModelRequest(model="m", messages=msgs))
    assert with_key["prompt_cache_key"] == "pc_abc" and "prompt_cache_key" not in without


def test_the_extraction_key_depends_on_prompt_schema_and_text() -> None:
    base = extraction_key("p", "S", "text")
    assert base == extraction_key("p", "S", "text")
    assert (
        len(
            {
                base,
                extraction_key("p2", "S", "text"),
                extraction_key("p", "S2", "text"),
                extraction_key("p", "S", "text2"),
            }
        )
        == 4
    )
    assert extraction_key("ab", "c", "d") != extraction_key(
        "a", "bc", "d"
    )  # parts cannot bleed into each other
    assert len(base) == 64 and int(base, 16) >= 0 and hashlib.sha256(b"").hexdigest() != base


def test_the_extraction_cache_is_bounded_and_counts() -> None:
    cache: ExtractionCache[int] = ExtractionCache(max_entries=2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1  # a is now the most recent
    cache.put("c", 3)  # b is evicted
    assert cache.get("b") is None and cache.get("c") == 3 and len(cache) == 2
    assert (cache.hits, cache.misses) == (2, 1)
    with pytest.raises(ValueError):
        ExtractionCache(max_entries=0)


def _extraction_calls(rig: Any) -> int:
    return sum(1 for r in rig.provider.requests if r.schema_name == "FactsModelOutput")


async def test_a_second_run_of_the_same_documents_makes_no_extraction_call() -> None:
    from app.orchestration.workflows import WorkflowRegistry
    from tests.orch_support import CASE, OWNER, Rig, drive

    rig, _ = await run_case(golden_case())
    first = _extraction_calls(rig)
    assert first >= 1
    definition = WorkflowRegistry.from_file().get("case_analysis")
    run2, _ = await rig.store.create_run(
        OWNER, CASE, "test-key-0002", definition.id, definition.stage_ids, definition.version
    )
    await drive(Rig(rig.service, rig.store, rig.provider, run2, rig.usage))
    assert _extraction_calls(rig) == first, "unchanged documents must not be sent to the model again"
    assert rig.service._extraction_cache.hits >= first
    stage = next(
        a
        for (rid, kind, k), a in rig.store.artifacts.items()
        if rid == run2 and kind == "stage" and k == "fact_extraction"
    )
    assert stage.payload["counts"]["extraction_cache_hits"] >= 1


async def test_specialist_requests_share_one_prefix_and_one_cache_key() -> None:
    rig, _ = await run_case(golden_case())
    specialist = [r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"]
    assert len(specialist) >= 2
    texts = ["\n".join(m.content for m in r.messages) for r in specialist]
    marker = "\n<<YOUR SPECIALTY AND LIMITS>>\n"
    prefixes = {t.split(marker)[0] for t in texts if marker in t}
    assert len(prefixes) == 1, (
        "everything before the specialist-specific part must be identical for all specialists"
    )
    prefix = next(iter(prefixes))
    assert "<<CASE CONTEXT" in prefix and "<<EVIDENCE INDEX" in prefix
    assert len({r.cache_key for r in specialist}) == 1 and specialist[0].cache_key is not None
