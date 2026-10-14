"""Critical clinical calls never run with reasoning off, whatever the global setting says. Offline; no provider call."""

import pytest
from pydantic import SecretStr

from app.ai import reasoning
from app.ai.gateway import GatewayConfig
from app.ai.providers.openai import OpenAIChatProvider, OpenAIProvider
from app.ai.types import ChatMessage, ModelRequest
from tests.orch_support import drive, make_rig
from tests.specialist_support import relaxed_reading_policy

pytestmark = pytest.mark.anyio

CRITICAL_TASKS = ["specialist", "review", "verification", "image_analysis", "report", "second_opinion"]
SIMPLE_TASKS = ["extraction", "routing_assist", "questions"]


@pytest.mark.parametrize("configured", [None, "none", "minimal", "low"])
@pytest.mark.parametrize("task", CRITICAL_TASKS)
def test_a_critical_task_is_never_sent_below_medium(task: str, configured: str | None) -> None:
    assert reasoning.effective_effort(task, "", configured) in ("medium", "high")


@pytest.mark.parametrize("purpose", ["review.interim_comparison"])
@pytest.mark.parametrize("configured", [None, "none", "low", "medium"])
def test_the_interim_doctor_step_b_runs_at_high(purpose: str, configured: str | None) -> None:
    assert reasoning.effective_effort("review", purpose, configured) == "high"


@pytest.mark.parametrize("task", SIMPLE_TASKS)
def test_simple_tasks_are_also_never_below_the_main_default(task: str) -> None:
    assert reasoning.effective_effort(task, "", "none") == "medium"
    assert reasoning.effective_effort(task, "", "low") == "medium"
    assert reasoning.effective_effort(task, "", None) == "medium"


def test_a_higher_configured_value_is_never_lowered() -> None:
    assert reasoning.effective_effort("specialist", "", "high") == "high"
    assert reasoning.effective_effort("review", "review.interim_comparison", "high") == "high"


def test_a_critical_call_gets_output_headroom_for_the_hidden_reasoning_but_not_beyond_the_model() -> None:
    assert reasoning.output_budget(3000, "high", 8192) == 8192
    assert reasoning.output_budget(1000, "medium", 8192) == 2000
    assert reasoning.output_budget(1000, None, 8192) == 1000


def test_the_endpoint_check_refuses_function_calling_with_reasoning_on_chat_completions() -> None:
    with pytest.raises(ValueError):
        reasoning.assert_endpoint_compatible(api="chat", uses_tools=True, effort="medium")
    reasoning.assert_endpoint_compatible(api="responses", uses_tools=True, effort="medium")
    reasoning.assert_endpoint_compatible(api="chat", uses_tools=False, effort="medium")


def test_both_openai_adapters_carry_the_effort_with_structured_output_and_no_tools() -> None:
    key = SecretStr("sk-test-" + "x" * 32)
    req = ModelRequest(
        model="m",
        messages=(ChatMessage("user", "x"),),
        response_schema={"type": "object"},
        schema_name="o",
        reasoning_effort="medium",
    )
    responses = OpenAIProvider(key, reasoning_effort="none").build_payload(req)
    chat = OpenAIChatProvider(key, reasoning_effort="none").build_payload(req)
    assert responses["reasoning"] == {"effort": "medium"} and "tools" not in responses
    assert chat["reasoning_effort"] == "medium" and "tools" not in chat


def test_every_critical_task_has_a_floor() -> None:
    assert GatewayConfig().reasoning_effort is None  # the gateway default defers to the main default (medium)
    assert all(reasoning.floor_for(t) != "none" for t in CRITICAL_TASKS)


async def test_every_model_call_in_a_full_synthetic_run_carries_the_right_effort() -> None:
    from app.agents.registry import SpecialtyRegistry

    rig = await make_rig(
        enabled=tuple(SpecialtyRegistry.from_file().enabled_ids()),
        policy=relaxed_reading_policy(plan="all_enabled"),
        config=GatewayConfig(reasoning_effort="none"),
    )
    await drive(rig)
    seen: dict[str, set[str | None]] = {}
    for r in rig.provider.requests:
        seen.setdefault(r.schema_name, set()).add(r.reasoning_effort)
    specialist_like = {k: v for k, v in seen.items() if "Specialist" in k}
    assert specialist_like and all(v <= {"medium", "high"} for v in specialist_like.values()), seen
    assert seen.get("AssessmentModelOutput") == {"medium"}, seen  # step A: medium (speed round)
    assert seen.get("ComparisonModelOutput") == {"high"}, seen  # step B: high
    assert seen.get("FactsModelOutput", set()) <= {"medium"}, seen  # extraction runs at the main default


def test_only_the_specialists_and_the_translation_can_be_lowered_and_the_interim_doctor_never() -> None:
    lowered = {"specialist": "low", "translate": "low"}
    assert reasoning.effective_effort("specialist", "agent.run", "medium", lowered) == "low"
    assert reasoning.effective_effort("report", "report.translate", "medium", lowered) == "low"
    assert reasoning.effective_effort("review", "review.interim_assessment", "medium", lowered) == "medium"
    assert reasoning.effective_effort("review", "review.interim_comparison", "medium", lowered) == "high"
    assert reasoning.effective_effort("verification", "x", "medium", lowered) == "medium"
    assert (
        reasoning.effective_effort("specialist", "agent.run", "medium", None) == "medium"
    )  # default unchanged
    assert reasoning.effective_effort("specialist", "agent.run", "medium", {"specialist": "none"}) == "medium"
