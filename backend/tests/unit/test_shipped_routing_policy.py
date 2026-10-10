"""The shipped policy lets the case router choose the specialists; it does not force the whole library."""

import asyncio

from app.agents.registry import SpecialtyRegistry
from app.orchestration import journey_questions as jq
from app.orchestration.policy import OrchestrationPolicy
from app.router.contracts import RouterInput
from app.router.guardrails import RequireReasonGuardrail
from app.router.router import Router
from app.router.signals import SignalExtractor
from app.router.strategies import RegistryRuleStrategy
from tests.specialist_support import build_case, load_cases

POLICY = OrchestrationPolicy.from_file()


def test_the_shipped_plan_is_routed_not_all_enabled() -> None:
    assert POLICY.specialists.plan == "routed"
    assert POLICY.limits.max_parallel_agents <= POLICY.limits.max_active_agents


def test_ordinary_golden_cases_select_a_handful_never_the_library() -> None:
    reg = SpecialtyRegistry.from_file()
    router = Router(
        reg,
        [RegistryRuleStrategy(reg, SignalExtractor.from_file())],
        [RequireReasonGuardrail()],
        max_active_agents=POLICY.limits.max_active_agents,
    )

    async def counts() -> list[int]:
        return [
            len((await router.route(RouterInput(case=build_case(c)))).plan.selected) for c in load_cases()
        ]

    sizes = asyncio.run(counts())
    assert max(sizes) <= POLICY.limits.max_active_agents < 51
    assert sum(sizes) / len(sizes) <= 5.5, "the average ordinary case uses about 3-5 perspectives"


def test_the_patient_report_carries_at_most_five_questions_for_the_current_doctor() -> None:
    assert jq.MAX_CURRENT <= 5
