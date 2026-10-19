"""Model routing through the REAL orchestration path: which model and which reasoning effort every call asks for.

REAL: the shipped registry (`registry/models.yaml`, provider `openai`), the real gateway (routing, effort policy, output
budget), the real orchestration service with all 51 specialists, the Interim Doctor's two passes, review, questions.
FAKE: the model provider itself, which only records the `ModelRequest` the gateway built and answers from a script.
This proves what Agent Jenny ASKS for; it is NOT a live-provider test and says nothing about what the real endpoint accepts."""

from collections import Counter

import pytest

from app.agents.registry import SpecialtyRegistry
from app.ai import reasoning
from app.ai.gateway import GatewayConfig
from app.ai.types import ModelRequest
from app.orchestration.results import RunResults
from tests.golden_fracture import golden_case
from tests.journey_support import run_case
from tests.orch_support import Rig

pytestmark = pytest.mark.anyio

LUNA = "gpt-6-luna"
CONFIG = GatewayConfig(data_mode="synthetic_only", synthetic_test_opt_in=True, reasoning_effort="medium")


async def run_on_luna() -> tuple[list[ModelRequest], RunResults, Rig]:
    rig, results = await run_case(golden_case(), provider_name="openai", config=CONFIG)
    return rig.provider.requests, results, rig


async def test_every_call_of_a_full_run_is_routed_to_the_luna_model() -> None:
    requests, _, _ = await run_on_luna()
    assert requests, "the run made no model call"
    assert {r.model for r in requests} == {LUNA}, Counter(r.model for r in requests)


async def test_all_51_specialists_and_the_interim_doctor_run_on_luna_at_or_above_the_floor() -> None:
    requests, _, _ = await run_on_luna()
    by_schema: dict[str, list[ModelRequest]] = {}
    for r in requests:
        by_schema.setdefault(r.schema_name, []).append(r)
    specialists = by_schema["SpecialistModelOutput"]
    registry = SpecialtyRegistry.from_file()
    # One request per specialist, none skipped (a bounded re-ask would add more, never fewer).
    assert len(specialists) >= len(registry.enabled_ids()) == 51
    assert all(r.model == LUNA for r in specialists)
    assert all(reasoning.RANK[r.reasoning_effort or "none"] >= reasoning.RANK["medium"] for r in specialists)
    # The Interim Doctor: both steps run on Luna; step A at medium, the reconciliation (step B) at HIGH.
    for schema, effort in (("AssessmentModelOutput", "medium"), ("ComparisonModelOutput", "high")):
        calls = by_schema[schema]
        assert calls, f"{schema} was never requested"
        assert {r.model for r in calls} == {LUNA}
        assert {r.reasoning_effort for r in calls} == {effort}


async def test_no_call_of_the_run_is_sent_below_the_main_default_effort() -> None:
    requests, _, _ = await run_on_luna()
    efforts = Counter(r.reasoning_effort for r in requests)
    assert not (set(efforts) - {"medium", "high"}), efforts
    assert efforts["high"] >= 1


async def test_the_independent_assessment_is_requested_before_any_specialist() -> None:
    requests, _, _ = await run_on_luna()
    order = [r.schema_name for r in requests]
    first_specialist = order.index("SpecialistModelOutput")
    assert "AssessmentModelOutput" in order[:first_specialist]
    assert order.index("ComparisonModelOutput") > max(
        i for i, name in enumerate(order) if name == "SpecialistModelOutput"
    )


async def test_the_reconciliation_is_answered_for_every_synthesis_item_in_chunks() -> None:
    _, _, rig = await run_on_luna()
    art = await rig.store.get_artifact(rig.run_id, "interim_comparison")
    assert art is not None and art.status == "ok"
    assert art.payload["items_unreconciled"] == 0
