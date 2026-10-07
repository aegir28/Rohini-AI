"""The interim review with 51 perspectives: bounded batches, nothing dropped, same synthesis.

One request never carries every perspective's claims. Perspectives stay together and follow the registry's order; a
batch the reviewer cannot answer (or that is beyond the cap or the time budget) is carried by the deterministic
fallback, so every perspective still reaches the synthesis with its own attribution."""

import json
import time
from typing import Any

import pytest

from app.agents.registry import SpecialtyRegistry
from app.ai.types import ModelRequest, ProviderUnavailableError
from app.orchestration import review
from app.orchestration.contracts import SynthesisArtifact
from app.orchestration.policy import Timeouts
from app.orchestration.review import REVIEW_BATCH_CLAIMS, assign_rows, batch_body, partition_claims
from app.schemas.cross_review import MatrixRow
from app.schemas.evidence import Claim
from tests.orch_support import drive, make_rig, specialist_json
from tests.specialist_support import relaxed_reading_policy
from tests.unit.test_all_specialists import IDS, agent_of

pytestmark = pytest.mark.anyio


def claim(agent: str, n: int, *, removed: bool = False) -> Claim:
    extra: dict[str, Any] = {"removed": True} if removed else {}
    return Claim(
        id=f"cl_{agent}_fd{n}",
        text=f"Statement {n} of {agent}.",
        kind="patient_fact",
        agent=agent,
        status="supported",
        rationale="checked",
        patient_fact_ids=[f"f_{agent}_{n}"],
        external_source_ids=[],
        **extra,
    )


def claims_of(per_agent: int = 4, agents: list[str] | None = None) -> list[Claim]:
    return [claim(a, n) for a in (agents or IDS) for n in range(1, per_agent + 1)]


# ── partitioning ──────────────────────────────────────────────────────────────────────────────────────
def test_every_usable_claim_is_in_exactly_one_bounded_batch_in_registry_order() -> None:
    claims = [*claims_of(4), claim("cardiology", 99, removed=True)]
    batches = partition_claims(claims, IDS)
    flat = [c.id for b in batches for c in b]
    assert sorted(flat) == sorted(c.id for c in claims if not c.removed), (
        "all usable, none twice, none removed"
    )
    assert all(len(b) <= REVIEW_BATCH_CLAIMS for b in batches)
    assert len(batches) == 8  # 7 perspectives (28 claims) fit a batch of 30; 51 / 7 rounds up to 8
    agents = [c.agent for b in batches for c in b]
    assert [a for i, a in enumerate(agents) if i == 0 or a != agents[i - 1]] == IDS, "registry order"


def test_a_perspectives_claims_stay_together_unless_it_alone_exceeds_a_batch() -> None:
    batches = partition_claims(claims_of(4), IDS)
    for agent in IDS:
        assert len({i for i, b in enumerate(batches) if any(c.agent == agent for c in b)}) == 1, agent
    big = partition_claims(
        [*claims_of(4, ["cardiology"]), *[claim("neurology", n) for n in range(1, 72)]], IDS
    )
    assert [len(b) for b in big] == [30, 30, 15] or sum(len(b) for b in big) == 75
    assert all(len(b) <= REVIEW_BATCH_CLAIMS for b in big)
    assert sum(1 for b in big for c in b if c.agent == "neurology") == 71


def test_cross_review_rows_go_to_the_batches_they_relate_to_and_none_is_left_out() -> None:
    batches = partition_claims(claims_of(4), IDS)
    related = MatrixRow(
        id="mx_a",
        topic="t",
        cells={},
        relationship="agreement",
        item_ids=["cl_dentistry_oral_medicine_fd1"],
        perspectives=[],
        summary="s",
    )
    unrelated = MatrixRow(
        id="mx_b",
        topic="Missing: x",
        cells={},
        relationship="missing_info",
        item_ids=[],
        perspectives=[],
        summary="s",
    )
    rows = assign_rows(batches, [related, unrelated])
    assert related in rows[-1] and related not in rows[0]
    assert unrelated in rows[0], "a row related to nothing goes to the first batch"
    assert sum(len(r) for r in rows) >= 2
    body = json.loads(batch_body(batches[0], rows[0]))
    assert len(body["claims"]) <= REVIEW_BATCH_CLAIMS and body["cross_review"][0]["id"] == "mx_b"


# ── the 51-specialist pipeline ────────────────────────────────────────────────────────────────────────
def echo_review(request: ModelRequest) -> str:
    """A reviewer that restates each claim it is shown, citing it (faithful, so it passes verification)."""
    shown = json.loads(request.messages[-1].content)["claims"]
    return json.dumps(
        {
            "items": [
                {
                    "text": f"{c['text']} Claim {c['id']}.",  # distinct per claim, or duplicates are dropped
                    "kind": c["kind"],
                    "group": "fact" if c["kind"] == "patient_fact" else "interpretation",
                    "confidence": "high",
                    "derived_from": [c["id"]],
                }
                for c in shown
            ]
        }
    )


async def run51(review_responder: Any, **policy_update: Any) -> Any:
    reg = SpecialtyRegistry.from_file()

    def specialist(request: ModelRequest) -> str:
        return specialist_json(medication=agent_of(reg, request) == "medication_safety")

    policy = relaxed_reading_policy(plan="all_enabled")
    if policy_update:
        policy = policy.model_copy(update=policy_update)
    rig = await make_rig(
        responders={
            "SpecialistModelOutput:general": specialist,
            "SpecialistModelOutput:medication": specialist,
            "ReviewModelOutput": review_responder,
        },
        registry=reg,
        enabled=tuple(reg.enabled_ids()),
        policy=policy,
    )
    await drive(rig)
    return rig


def review_requests(rig: Any) -> list[dict[str, Any]]:
    return [
        json.loads(r.messages[-1].content)
        for r in rig.provider.requests
        if r.schema_name == "ReviewModelOutput"
    ]


async def synthesis_of(rig: Any) -> SynthesisArtifact:
    art = await rig.store.get_artifact(rig.run_id, "synthesis")
    assert art is not None
    return SynthesisArtifact.model_validate(art.payload)


async def test_a_51_specialist_review_is_asked_in_bounded_batches_that_cover_every_perspective_once() -> None:
    rig = await run51(echo_review)
    requests = review_requests(rig)
    assert 1 < len(requests) <= review.MAX_REVIEW_BATCHES
    shown = [c["id"] for body in requests for c in body["claims"]]
    assert all(len(body["claims"]) <= REVIEW_BATCH_CLAIMS for body in requests)
    assert len(shown) == len(set(shown)), "no claim is sent twice"
    owners = {max((a for a in IDS if cid.startswith(f"cl_{a}_")), key=len) for cid in shown}
    assert owners == set(IDS), "all 51 perspectives were put in front of the reviewer"
    syn = await synthesis_of(rig)
    assert syn.produced_by == "model"
    cited = {d for i in syn.synthesis.items for d in i.derived_from}
    assert {f"cl_{a}_fd1" for a in IDS} <= cited, (
        "every perspective's claim reached the synthesis with its id"
    )
    assert max(len(json.dumps(b)) for b in requests) < 30_000, "no giant prompt"


async def test_a_batch_the_reviewer_cannot_answer_is_carried_by_the_fallback_not_dropped() -> None:
    calls = {"n": 0}

    def flaky(request: ModelRequest) -> str:
        calls["n"] += 1
        if calls["n"] == 2:
            raise ProviderUnavailableError()
        return echo_review(request)

    rig = await run51(flaky)
    syn = await synthesis_of(rig)
    cited = {d for i in syn.synthesis.items for d in i.derived_from}
    assert {f"cl_{a}_fd1" for a in IDS} <= cited, "the failed batch's perspectives are still in the synthesis"
    assert syn.produced_by == "model" and any(k.startswith("reviewer_") for k in syn.dropped)


async def test_batches_beyond_the_cap_are_carried_by_the_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(review, "MAX_REVIEW_BATCHES", 2)
    rig = await run51(echo_review)
    assert len(review_requests(rig)) == 2
    syn = await synthesis_of(rig)
    cited = {d for i in syn.synthesis.items for d in i.derived_from}
    assert {f"cl_{a}_fd1" for a in IDS} <= cited


async def test_the_reviews_time_budget_stops_new_batches_and_the_rest_is_carried() -> None:
    def slow_first(request: ModelRequest) -> str:
        time.sleep(1.2)  # uses the 1 s budget
        return echo_review(request)

    policy_timeouts = Timeouts(stage_seconds=180, agent_seconds=120, interim_review_seconds=1)
    rig = await run51(slow_first, timeouts=policy_timeouts)
    assert len(review_requests(rig)) == 1, "the budget was used up after the first batch"
    syn = await synthesis_of(rig)
    cited = {d for i in syn.synthesis.items for d in i.derived_from}
    assert {f"cl_{a}_fd1" for a in IDS} <= cited, "no perspective was silently dropped"
    assert syn.dropped.get("reviewer_stage_deadline_exceeded", 0) >= 1


async def test_the_synthesis_stays_valid_for_the_questions_and_the_report_stages() -> None:
    rig = await run51(echo_review)
    report = await rig.service.final_report(rig.run_id)
    assert report is not None and [s.number for s in report.sections] == list(range(1, 20))
    syn = await synthesis_of(rig)
    assert len({i.id for i in syn.synthesis.items}) == len(syn.synthesis.items), (
        "unique syn_ ids across batches"
    )
