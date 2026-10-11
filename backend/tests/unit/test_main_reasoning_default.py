"""The MAIN reasoning effort is `medium` in code, in the deployment file and at runtime, and a stale lower setting
cannot lower it. The clinical overrides stay: critical calls at least medium, Interim Doctor reconciliation high,
all 51 specialists enabled. Offline: no model call is made."""

import logging
from pathlib import Path

import pytest
import yaml

from app.agents.registry import SpecialtyRegistry
from app.ai import reasoning
from app.ai.gateway import GatewayConfig
from app.core.config import Settings
from tests.orch_support import drive, make_rig
from tests.specialist_support import relaxed_reading_policy

REPO = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.anyio


def settings(**env: str) -> Settings:
    return Settings(environment="test", _env_file=None, **env)  # type: ignore[arg-type]


def test_the_code_default_is_medium() -> None:
    assert settings().ai_reasoning_effort == "medium"
    assert reasoning.MAIN_EFFORT == "medium"


@pytest.mark.parametrize("stale", ["none", "minimal", "low"])
def test_a_stale_lower_setting_cannot_override_the_default(
    stale: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="advisorai.config"):
        assert settings(ai_reasoning_effort=stale).ai_reasoning_effort == "medium"
    assert (
        "raised" not in caplog.text and "ADVISORAI_AI_REASONING_EFFORT" in caplog.text
    )  # visible, not silent


def test_the_environment_variable_is_read_and_a_higher_value_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADVISORAI_AI_REASONING_EFFORT", "none")
    assert Settings(environment="test", _env_file=None).ai_reasoning_effort == "medium"
    monkeypatch.setenv("ADVISORAI_AI_REASONING_EFFORT", "high")
    assert Settings(environment="test", _env_file=None).ai_reasoning_effort == "high"


def test_the_deployment_file_ships_medium() -> None:
    text = (REPO / "render.yaml").read_text()
    spec = yaml.safe_load(text)
    envs = {e["key"]: e.get("value") for s in spec["services"] for e in s.get("envVars", [])}
    assert envs["ADVISORAI_AI_REASONING_EFFORT"] == "medium"
    assert envs["ADVISORAI_OPENAI_API"] == "chat"  # the endpoint is unchanged


@pytest.mark.parametrize("task", ["extraction", "routing_assist", "questions", "specialist", "report"])
@pytest.mark.parametrize("configured", [None, "none", "low", "medium"])
def test_no_call_is_ever_sent_below_medium(task: str, configured: str | None) -> None:
    assert reasoning.effective_effort(task, "", configured) in ("medium", "high")


@pytest.mark.parametrize("purpose", ["review.interim_assessment", "review.interim_comparison"])
@pytest.mark.parametrize("configured", [None, "none", "medium", "high"])
def test_the_interim_doctor_stays_high(purpose: str, configured: str | None) -> None:
    assert reasoning.effective_effort("review", purpose, configured) == "high"


def test_all_51_specialists_remain_enabled_and_planned() -> None:
    assert len(SpecialtyRegistry.from_file().enabled_ids()) == 51
    orchestration = yaml.safe_load((REPO / "registry" / "orchestration.yaml").read_text())
    assert orchestration["specialists"]["plan"] == "all_enabled"


async def test_a_full_run_sends_medium_or_high_on_every_call_and_runs_all_specialists() -> None:
    enabled = tuple(SpecialtyRegistry.from_file().enabled_ids())
    rig = await make_rig(
        enabled=enabled,
        policy=relaxed_reading_policy(plan="all_enabled"),
        config=GatewayConfig(reasoning_effort="none"),  # even a stale gateway setting cannot lower a call
    )
    await drive(rig)
    efforts = [r.reasoning_effort for r in rig.provider.requests]
    assert efforts and all(e in ("medium", "high") for e in efforts), set(efforts)
    by_schema = {r.schema_name: r.reasoning_effort for r in rig.provider.requests}
    assert by_schema["AssessmentModelOutput"] == "high" and by_schema["ComparisonModelOutput"] == "high"
    specialist_calls = [r for r in rig.provider.requests if "Specialist" in r.schema_name]
    assert len(specialist_calls) >= len(enabled)
