"""The per-run budget is a hard stop for the 51-specialist architecture.

When it is used up, no new model call is launched (specialists, review batches, rewrites), nothing is retried to
get around it, the specialists that already finished keep their results, the rest are recorded honestly as
`budget_exceeded`, and a valid partial report is still produced."""

from dataclasses import dataclass

import pytest

from app.ai.gateway import GatewayConfig
from app.ai.types import ModelRequest
from app.orchestration.contracts import SynthesisArtifact
from tests.orch_support import Rig, drive, specialist_json
from tests.unit.test_all_specialists import IDS
from tests.unit.test_specialist_resilience import Pauses

pytestmark = pytest.mark.anyio

# A scripted specialist call costs about 400 micro-USD (fake-medium, ~3.4k tokens in with the lessons and the specialist knowledge pack, ~230 out): this cap lets a handful
# of the 51 finish.
TINY_BUDGET = GatewayConfig(run_budget_micro_usd=5_500)


@dataclass
class Ran:
    rig: Rig
    pauses: Pauses
    result: dict[str, str]


async def run_with_budget(config: GatewayConfig) -> Ran:
    from app.agents.registry import SpecialtyRegistry
    from tests.orch_support import make_rig
    from tests.specialist_support import relaxed_reading_policy
    from tests.unit.test_all_specialists import agent_of

    reg = SpecialtyRegistry.from_file()

    def respond(request: ModelRequest) -> str:
        return specialist_json(medication=agent_of(reg, request) == "medication_safety")

    rig = await make_rig(
        responders={"SpecialistModelOutput:general": respond, "SpecialistModelOutput:medication": respond},
        registry=reg,
        enabled=tuple(reg.enabled_ids()),
        policy=relaxed_reading_policy(plan="all_enabled"),
        config=config,
    )
    pauses = Pauses()
    rig.service._sleep = pauses
    result = await drive(rig)
    return Ran(rig, pauses, result)


async def test_an_exhausted_run_budget_stops_new_calls_keeps_finished_specialists_and_marks_the_rest_honestly() -> (
    None
):
    ran = await run_with_budget(TINY_BUDGET)
    rig, pauses = ran.rig, ran.pauses
    found = await rig.store.list_artifacts(rig.run_id, "specialist")
    by_id = {a.key: a.payload for a in found}
    assert set(by_id) == set(IDS), "all 51 have a stored, attributable result"
    done = [i for i in IDS if by_id[i]["status"] == "ok"]
    stopped = [i for i in IDS if by_id[i]["status"] != "ok"]
    assert 1 <= len(done) < 51 and len(done) + len(stopped) == 51
    assert all(by_id[i]["reason_code"] == "budget_exceeded" for i in stopped), "named, not invented"
    assert all(by_id[i].get("report") is None for i in stopped), "no opinion is fabricated"
    assert all(by_id[i]["report"]["specialist"] == i for i in done), "finished results keep their identity"
    assert pauses.seconds == [], "budget_exceeded is not transient: nothing was retried to get around it"


async def test_after_the_budget_is_gone_no_provider_call_is_made_for_specialists_review_or_rewrites() -> None:
    rig = (await run_with_budget(TINY_BUDGET)).rig
    specialist_calls = [r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"]
    done = [
        a for a in await rig.store.list_artifacts(rig.run_id, "specialist") if a.payload["status"] == "ok"
    ]
    assert len(specialist_calls) <= len(done) + 1, "at most the call that crossed the cap, then none"
    assert not [
        r for r in rig.provider.requests if r.schema_name in {"ReviewModelOutput", "SimplifiedModelOutput"}
    ]


async def test_a_valid_partial_report_is_still_produced_from_the_finished_specialists() -> None:
    ran = await run_with_budget(TINY_BUDGET)
    rig, result = ran.rig, ran.result
    assert result["specialist_collect"] == "unavailable" and result["finish"] == "partial"
    report = await rig.service.final_report(rig.run_id)
    assert report is not None and [s.number for s in report.sections] == list(range(1, 13))
    text = " ".join(i.text for s in report.sections for i in s.items)
    assert "could not be completed" in text, "the report says which perspectives are missing"
    syn_art = await rig.store.get_artifact(rig.run_id, "synthesis")
    assert syn_art is not None and SynthesisArtifact.model_validate(syn_art.payload).synthesis.items
    assert SynthesisArtifact.model_validate(syn_art.payload).produced_by == "fallback", (
        "no model call was possible"
    )


async def test_the_budget_never_triggers_when_the_run_is_within_it() -> None:
    ran = await run_with_budget(GatewayConfig(run_budget_micro_usd=5_000_000))
    rig, result = ran.rig, ran.result
    assert result["specialist_collect"] == "ok" and result["finish"] == "complete"
    assert all(a.payload["status"] == "ok" for a in await rig.store.list_artifacts(rig.run_id, "specialist"))


async def test_the_default_gateway_budget_is_zero_so_the_explicit_setting_is_what_enforces_it() -> None:
    from app.core.config import Settings

    assert GatewayConfig().run_budget_micro_usd == 0
    s = Settings(_env_file=None, ai_run_budget_usd="1.00")
    assert s.ai_run_budget_usd == 1
