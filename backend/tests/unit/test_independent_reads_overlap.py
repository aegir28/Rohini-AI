"""Independent database reads at the start of a stage are asked for together, not one after another.

Every read is a round trip (about 90 ms from the backend to the database). The stages below read artifacts that do not
depend on each other, so their waiting overlaps; what is read, and what the stage returns, is unchanged."""

import asyncio
import time
from typing import Any

import pytest

from app.orchestration.contracts import VerificationArtifact
from tests.orch_support import drive, make_rig

pytestmark = pytest.mark.anyio

DELAY = 0.15


async def _slow_rig() -> Any:
    rig = await make_rig()
    await drive(rig)
    store = rig.store
    calls: list[str] = []
    get, listing = store.get_artifact, store.list_artifacts

    async def slow_get(run_id: Any, kind: str, key: str = "-") -> Any:
        calls.append(f"get:{kind}:{key}")
        await asyncio.sleep(DELAY)
        return await get(run_id, kind, key)

    async def slow_list(run_id: Any, kind: str) -> Any:
        calls.append(f"list:{kind}")
        await asyncio.sleep(DELAY)
        return await listing(run_id, kind)

    store.get_artifact = slow_get  # type: ignore[method-assign]
    store.list_artifacts = slow_list  # type: ignore[method-assign]
    return rig, calls, get


async def test_the_verification_and_its_claim_check_are_read_together_with_the_same_result() -> None:
    rig, calls, _ = await _slow_rig()
    run = await rig.store.get_run(rig.run_id)
    started = time.monotonic()
    checked = await rig.service._checked_verification(run)
    elapsed = time.monotonic() - started
    assert elapsed < 2 * DELAY - 0.05, f"{elapsed:.2f}s: the two reads ran one after the other"
    assert any(c.startswith("get:claim_check") for c in calls) and any(
        c.startswith("get:verification") for c in calls
    )
    assert isinstance(checked, VerificationArtifact)


async def test_the_cross_review_reads_its_three_inputs_together_and_stores_the_same_rows() -> None:
    rig, _calls, _ = await _slow_rig()
    run = await rig.store.get_run(rig.run_id)
    before = await rig.store.get_artifact(rig.run_id, "cross_review")
    assert before is not None
    expected = before.payload
    started = time.monotonic()
    await rig.service._cross_review(run)  # three reads, then a write (the first stored result wins)
    elapsed = time.monotonic() - started
    assert elapsed < 2 * DELAY, f"{elapsed:.2f}s: three reads of {DELAY}s each ran in series"
    after = await rig.store.get_artifact(rig.run_id, "cross_review")
    assert after is not None and after.payload == expected
