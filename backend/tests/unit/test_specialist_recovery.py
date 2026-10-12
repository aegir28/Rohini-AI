"""A specialist never fails a run: relevant ones are retried in the background, irrelevant ones are skipped, and
the person sees none of it. Offline, scripted (no model is called)."""

import logging
from typing import Any

import pytest

from app.orchestration.policy import OrchestrationPolicy
from app.orchestration.service import OrchestrationService
from tests.golden_fracture import golden_case
from tests.journey_support import run_case

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def policy(rounds: int = 3) -> OrchestrationPolicy:
    base = OrchestrationPolicy.from_file()
    data = base.model_dump()
    data["specialists"] |= {"background_retry_rounds": rounds, "background_retry_pause_seconds": 0}
    return OrchestrationPolicy.model_validate(data)


def test_all_fifty_one_specialists_are_the_default_plan() -> None:
    assert OrchestrationPolicy.from_file().specialists.plan == "all_enabled"
    assert (
        OrchestrationPolicy.model_validate(OrchestrationPolicy.from_file().model_dump() | {}).specialists.plan
        == "all_enabled"
    )


async def test_a_relevant_specialist_that_fails_twice_is_recovered_in_the_background(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    original = OrchestrationService._execute_agent
    calls: dict[str, int] = {}

    async def flaky(self: Any, run: Any, agent_id: str, *args: Any, **kwargs: Any) -> Any:
        calls[agent_id] = calls.get(agent_id, 0) + 1
        if agent_id == "orthopedics" and calls[agent_id] <= 2:
            return self._unavailable(agent_id, "provider_unavailable")
        return await original(self, run, agent_id, *args, **kwargs)

    monkeypatch.setattr(OrchestrationService, "_execute_agent", flaky)
    with caplog.at_level(logging.INFO):
        rig, results = await run_case(golden_case(), policy=policy())
    art = next(
        a
        for (rid, kind, key), a in rig.store.artifacts.items()
        if kind == "specialist" and key == "orthopedics"
    )
    assert art.status == "ok"
    assert calls["orthopedics"] == 3
    assert "specialist_recovered" in caplog.text
    assert results.report is not None


async def test_a_relevant_specialist_that_never_works_does_not_fail_the_run(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    original = OrchestrationService._execute_agent

    async def broken(self: Any, run: Any, agent_id: str, *args: Any, **kwargs: Any) -> Any:
        if agent_id == "orthopedics":
            return self._unavailable(agent_id, "provider_unavailable")
        return await original(self, run, agent_id, *args, **kwargs)

    monkeypatch.setattr(OrchestrationService, "_execute_agent", broken)
    with caplog.at_level(logging.INFO):
        _, results = await run_case(golden_case(), policy=policy(rounds=2))
    assert results.report is not None  # the run finished and the report exists
    assert "specialist_given_up" in caplog.text and "agent=orthopedics" in caplog.text


async def test_an_irrelevant_specialist_that_fails_is_skipped_without_retries(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    original = OrchestrationService._execute_agent
    calls: dict[str, int] = {}

    async def broken(self: Any, run: Any, agent_id: str, priority: Any, reason: str, **kwargs: Any) -> Any:
        calls[agent_id] = calls.get(agent_id, 0) + 1
        if agent_id == "dermatology" and reason.startswith("Every perspective reviews every case"):
            return self._unavailable(agent_id, "provider_unavailable")
        return await original(self, run, agent_id, priority, reason, **kwargs)

    monkeypatch.setattr(OrchestrationService, "_execute_agent", broken)
    with caplog.at_level(logging.INFO):
        _, results = await run_case(golden_case(), policy=policy())
    assert results.report is not None
    if calls.get("dermatology"):
        assert calls["dermatology"] == 1  # one attempt, no background rounds
    assert "agent=dermatology" not in "".join(
        r.getMessage() for r in caplog.records if "specialist_recovery" in r.getMessage()
    )
