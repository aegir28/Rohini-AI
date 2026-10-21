"""Task 6: the final claim check removes a surviving claim whose citation does not resolve, whose measurement is
not in the cited record, or that the Challenger marked unsupported; it counts every removal by reason, never adds
a claim, never revives one, and the removals reach the report and the Evidence page alike. Offline."""

import json
import re
from typing import Any

import pytest

from app.ai.types import ModelRequest
from app.orchestration import claimcheck
from app.orchestration.contracts import CaseContext, ClaimCheckArtifact, VerificationArtifact
from app.orchestration.results import parse_results
from tests.golden_fracture import golden_case
from tests.journey_support import run_case

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


async def _payload(rig: Any, kind: str) -> Any:
    art = await rig.store.get_artifact(rig.run_id, kind)
    assert art is not None
    return art.payload


async def _inputs() -> tuple[Any, CaseContext, VerificationArtifact]:
    rig, _ = await run_case(golden_case())
    ctx = CaseContext.model_validate(await _payload(rig, "case_context"))
    ver = VerificationArtifact.model_validate(await _payload(rig, "verification"))
    return rig, ctx, ver


async def test_a_clean_run_loses_nothing_and_stores_a_verdict() -> None:
    rig, ctx, ver = await _inputs()
    art = await rig.store.get_artifact(rig.run_id, "claim_check")
    assert art is not None
    got = ClaimCheckArtifact.model_validate(art.payload)
    assert got.checked == sum(1 for c in ver.claims if not c.removed)
    assert (
        got.removed == claimcheck.check(ver.claims, ctx.evidence_index).removed
    )  # deterministic, same inputs


async def test_each_failure_is_removed_with_its_reason_and_counted() -> None:
    _, ctx, ver = await _inputs()
    live = [c for c in ver.claims if not c.removed and c.patient_fact_ids]
    assert len(live) >= 3
    a, b, c = live[:3]
    claims = [
        a.model_copy(update={"patient_fact_ids": ["f_missing"]}),
        b.model_copy(update={"text": b.text + " The reading was 98765.", "external_source_ids": []}),
        c,
    ]
    got = claimcheck.check(claims, ctx.evidence_index, challenged={c.id})
    assert got.removed == {
        a.id: claimcheck.UNKNOWN_CITATION,
        b.id: claimcheck.NUMBER_NOT_IN_RECORD,
        c.id: claimcheck.CHALLENGED,
    }
    assert got.by_reason == {
        claimcheck.UNKNOWN_CITATION: 1,
        claimcheck.NUMBER_NOT_IN_RECORD: 1,
        claimcheck.CHALLENGED: 1,
    }


async def test_apply_removes_but_never_revives_or_adds() -> None:
    _, _ctx, ver = await _inputs()
    live = next(c for c in ver.claims if not c.removed)
    already = live.model_copy(update={"removed": True, "removal_reason": "insufficient_evidence"})
    verdict = ClaimCheckArtifact(
        schema_version="claim_check.v1",
        checked=1,
        removed={live.id: "challenged"},
        by_reason={"challenged": 1},
    )
    out = claimcheck.apply([live, already], verdict)
    assert out[0].removed is True and out[0].removal_reason == "claim_check:challenged"
    assert out[1].removal_reason == "insufficient_evidence" and len(out) == 2
    assert (
        claimcheck.apply([already], ClaimCheckArtifact(schema_version="claim_check.v1", checked=0))[0]
        is already
    )


async def test_the_evidence_page_reads_the_same_removals() -> None:
    rig, _, ver = await _inputs()
    victim = next(c for c in ver.claims if not c.removed)
    verdict = ClaimCheckArtifact(
        schema_version="claim_check.v1",
        checked=1,
        removed={victim.id: "challenged"},
        by_reason={"challenged": 1},
    )
    rows = [
        ("verification", "-", "ok", json.loads(ver.model_dump_json())),
        ("claim_check", "-", "ok", json.loads(verdict.model_dump_json())),
    ]
    res = parse_results(rig.run_id, rig.run_id, "case_analysis", rows)
    assert next(c for c in res.claims if c.id == victim.id).removed is True


async def test_a_challenged_claim_is_removed_in_a_real_run(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.ai.registry import ModelRegistry
    from app.core.config import get_settings
    from tests.orch_support import drive, make_rig
    from tests.unit.test_challenger import REGISTRY_FILE

    monkeypatch.setenv("CHALLENGER_ENABLED", "true")
    get_settings.cache_clear()

    def respond(request: ModelRequest) -> str:
        body = request.messages[-1].content
        claim = re.search(r"^(cl_\w+):", body.split("TEAM CLAIMS:")[1], re.M)
        ev = re.search(r"ev_\w+", body)
        assert claim and ev
        finding = {
            "kind": "unsupported_claim",
            "text": "The record does not show this.",
            "claim_id": claim[1],
            "evidence_ids": [ev[0]],
        }
        return json.dumps({"findings": [finding]})

    try:
        rig = await make_rig(responders={"ChallengerModelOutput": respond})
        base = ModelRegistry.from_file(REGISTRY_FILE)
        rig.service._gw._registry = base.with_role_models(
            {"SPECIALIST": "fake-medium", "CHALLENGER": "fake-large"}, "fake"
        )
        await drive(rig)
        got = ClaimCheckArtifact.model_validate(await _payload(rig, "claim_check"))
        assert got.by_reason.get("challenged") == 1
        run = await rig.store.get_run(rig.run_id)
        assert run is not None
        ver = await rig.service._checked_verification(run)
        assert sum(1 for c in ver.claims if (c.removal_reason or "").startswith("claim_check:")) == 1
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_digits_inside_a_name_are_not_measurements() -> None:
    assert claimcheck._numbers("Vitamin B12 and Marker10a and COVID19 were discussed") == set()
    assert claimcheck._numbers("HbA1c was 8.2 and glucose 126") == {"8.2", "126"}
