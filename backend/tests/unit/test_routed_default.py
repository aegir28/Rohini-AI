"""Routed mode is the default (3-4 relevant specialists + Medication Safety, at most 5), `all_enabled` stays behind a
setting, and a specialist nothing points to is skipped BEFORE its model call with the reason recorded. Offline."""

from collections.abc import Iterator
from typing import Any

import pytest

from app.agents.registry import SpecialtyRegistry
from app.core.config import Settings, get_settings
from app.orchestration.service import (
    LEAN_HARD_CAP,
    NO_SIGNAL_CODE,
    REVIEW_ALL_REASON,
    OrchestrationService,
)
from app.router.contracts import RoutingDecision
from app.schemas.routing import RoutingPlan, RoutingSelection
from tests.golden_fracture import golden_case
from tests.journey_support import run_case


@pytest.fixture
def four_relevant(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """These ranking tests were written for the earlier limit (4 relevant + Medication Safety); they still pin the
    ranking rules at that setting. The default of 3 has its own test in test_routed_default.py."""
    monkeypatch.setenv("ADVISORAI_MAX_ROUTED_SPECIALISTS", "4")
    get_settings.cache_clear()
    yield
    monkeypatch.delenv("ADVISORAI_MAX_ROUTED_SPECIALISTS")
    get_settings.cache_clear()


pytestmark = pytest.mark.anyio

REGISTRY = SpecialtyRegistry.from_file()
MED = next(s.id for s in REGISTRY.specs() if s.extension == "medication_review")
OTHERS = [s.id for s in REGISTRY.specs() if s.id != MED][:8]


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def service() -> OrchestrationService:
    svc = OrchestrationService.__new__(OrchestrationService)
    svc._reg = REGISTRY  # only the registry is needed to shape a plan
    return svc


def decision(ids: list[str]) -> RoutingDecision:
    plan = RoutingPlan(
        selected=[
            RoutingSelection(specialist=i, priority="optional", reason="the case points to it") for i in ids
        ],
        not_selected=[],
        missing_for_routing=[],
    )
    return RoutingDecision(plan=plan, trace=[])


def test_the_defaults_are_routed_and_skip_without_signal(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("SEVOAI_SPECIALIST_PLAN", "SPECIALIST_SIGNAL_GATE"):
        monkeypatch.delenv(name, raising=False)
    s = Settings(environment="test", _env_file=None)
    assert s.sevoai_specialist_plan == "routed" and s.specialist_signal_gate is True


def test_all_enabled_is_still_selectable_by_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEVOAI_SPECIALIST_PLAN", "all_enabled")
    assert Settings(environment="test", _env_file=None).sevoai_specialist_plan == "all_enabled"


def test_three_relevant_specialists_by_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADVISORAI_MAX_ROUTED_SPECIALISTS", "3")
    get_settings.cache_clear()
    try:
        ids = [s.specialist for s in service()._plan_lean(decision(OTHERS)).plan.selected]
    finally:
        monkeypatch.delenv("ADVISORAI_MAX_ROUTED_SPECIALISTS")
        get_settings.cache_clear()
    assert len(ids) == 4 and ids[:3] == OTHERS[:3] and ids[-1] == MED


def test_many_relevant_specialists_become_four_plus_medication_safety_by_default() -> None:
    plan = service()._plan_lean(decision(OTHERS)).plan
    ids = [s.specialist for s in plan.selected]
    assert len(ids) == LEAN_HARD_CAP == 5
    assert ids[:4] == OTHERS[:4] and ids[-1] == MED


def test_medication_safety_already_selected_is_not_added_twice() -> None:
    plan = service()._plan_lean(decision([MED, *OTHERS[:6]])).plan
    ids = [s.specialist for s in plan.selected]
    assert ids.count(MED) == 1 and len(ids) <= LEAN_HARD_CAP


def test_nobody_is_added_to_fill_the_number() -> None:
    plan = service()._plan_lean(decision(OTHERS[:2])).plan
    assert [s.specialist for s in plan.selected] == [*OTHERS[:2], MED]


def test_medication_safety_with_no_medicine_on_record_carries_the_no_signal_reason() -> None:
    plan = service()._plan_lean(decision(OTHERS[:3]), has_medications=False).plan
    med = next(s for s in plan.selected if s.specialist == MED)
    assert med.reason == REVIEW_ALL_REASON


async def test_a_specialist_nothing_points_to_makes_no_model_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """All-enabled planning with skipping on: the case's signals pick who is consulted; the rest are recorded as
    skipped (no_relevant_signal) and cost no model call."""
    monkeypatch.setenv("SEVOAI_SPECIALIST_PLAN", "all_enabled")
    monkeypatch.setenv("SPECIALIST_SIGNAL_GATE", "true")
    get_settings.cache_clear()
    try:
        rig, _ = await run_case(golden_case())
        arts: dict[str, Any] = {
            k: v
            for (rid, kind, k), v in rig.store.artifacts.items()
            if rid == rig.run_id and kind == "specialist"
        }
        skipped = {k for k, a in arts.items() if a.payload["status"] == "skipped"}
        assert skipped, "some specialists have no relevant signal in the golden case"
        assert all(
            arts[k].payload["reason_code"] == NO_SIGNAL_CODE and arts[k].payload.get("report") is None
            for k in skipped
        )
        called = " ".join(m.content for r in rig.provider.requests for m in r.messages)
        for sid in skipped:
            focus = REGISTRY.spec(sid).focus
            assert focus not in called, f"{sid} was sent to the model although it was skipped"
        roster = next(
            v
            for (rid, kind, _k), v in rig.store.artifacts.items()
            if rid == rig.run_id and kind == "specialist_roster"
        )
        assert roster.payload["skipped"] == len(skipped)
    finally:
        get_settings.cache_clear()


async def test_with_skipping_off_every_enabled_specialist_still_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEVOAI_SPECIALIST_PLAN", "all_enabled")
    monkeypatch.setenv("SPECIALIST_SIGNAL_GATE", "false")
    get_settings.cache_clear()
    try:
        rig, _ = await run_case(golden_case())
        statuses = {
            a.payload["status"]
            for (rid, kind, _k), a in rig.store.artifacts.items()
            if rid == rig.run_id and kind == "specialist"
        }
        assert "skipped" not in statuses
    finally:
        get_settings.cache_clear()
