"""Task 4: a per-run and per-stage cost ledger (tokens, cost, latency), and a guard that fails when the cost of a fixed
reference case rises by more than 15%. Offline: the scripted provider, priced models from registry/models.yaml."""

import json
import os
from pathlib import Path

import pytest

from app.ai.costledger import UNASSIGNED, cost_usd, run_costs
from app.ai.usage import UsageRecord
from app.core.config import get_settings
from tests.golden_fracture import golden_case
from tests.journey_support import run_case

pytestmark = pytest.mark.anyio

BASELINE = Path(__file__).parent.parent / "fixtures" / "cost_baseline.json"
MAX_RISE = 0.15  # the reference case may not cost more than 15% above its recorded baseline


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def rec(
    run: str | None, node: str | None, cost: int | None, tin: int = 10, tout: int = 5, ms: int = 7
) -> UsageRecord:
    return UsageRecord(
        purpose="p", provider="fake", model="m", tier=1, input_tokens=tin, output_tokens=tout,
        cost_micro_usd=cost, latency_ms=ms, attempts=1, outcome="success", run_id=run, node_id=node,
    )  # fmt: skip


def test_the_ledger_sums_per_run_and_per_stage() -> None:
    costs = run_costs(
        [rec("r1", "a", 100), rec("r1", "a", 50), rec("r1", "b", 25), rec("r2", None, 7), rec(None, "a", 999)]
    )
    assert set(costs) == {"r1", "r2"}, "a record with no run belongs to no run"
    r1 = costs["r1"]
    assert (r1.total.calls, r1.total.cost_micro_usd, r1.total.latency_ms) == (3, 175, 21)
    assert (r1.total.input_tokens, r1.total.output_tokens) == (30, 15)
    assert r1.by_stage["a"].cost_micro_usd == 150 and r1.by_stage["b"].calls == 1
    assert UNASSIGNED in costs["r2"].by_stage
    stages = r1.as_dict()["stages"]
    assert isinstance(stages, dict) and list(stages) == ["a", "b"]  # most expensive stage first


def test_an_unpriced_model_is_counted_not_charged_as_zero_silently() -> None:
    line = run_costs([rec("r", "a", None), rec("r", "a", 10)])["r"].total
    assert (line.cost_micro_usd, line.unpriced_calls) == (10, 1)
    assert cost_usd(1_500_000) == 1.5


async def _reference_run() -> dict[str, object]:
    """The routed plan on the golden synthetic case, with every model call scripted (no network)."""
    os.environ["SEVOAI_SPECIALIST_PLAN"] = "routed"
    os.environ["SPECIALIST_SKIP_NO_SIGNAL"] = "true"
    get_settings.cache_clear()
    try:
        rig, _ = await run_case(golden_case())
    finally:
        os.environ["SEVOAI_SPECIALIST_PLAN"] = "policy"
        os.environ["SPECIALIST_SKIP_NO_SIGNAL"] = "false"
        get_settings.cache_clear()
    costs = run_costs(rig.usage.records)
    assert len(costs) == 1
    return next(iter(costs.values())).as_dict()


async def test_the_reference_case_has_a_per_stage_ledger() -> None:
    ledger = await _reference_run()
    stages = ledger["stages"]
    assert isinstance(stages, dict) and len(stages) >= 3
    total = ledger["total"]
    assert isinstance(total, dict) and total["calls"] >= 5 and total["cost_micro_usd"] > 0
    assert sum(s["cost_micro_usd"] for s in stages.values()) == total["cost_micro_usd"]


async def test_the_reference_case_cost_has_not_risen_more_than_15_percent() -> None:
    """Fails when a change makes the same scripted case cost more than 15% above `tests/fixtures/cost_baseline.json`.
    After an INTENDED change: `UPDATE_COST_BASELINE=1 uv run pytest tests/unit/test_cost_ledger.py` and commit it."""
    total = (await _reference_run())["total"]
    assert isinstance(total, dict)
    current = {"cost_micro_usd": total["cost_micro_usd"], "calls": total["calls"]}
    if os.environ.get("UPDATE_COST_BASELINE"):
        BASELINE.write_text(json.dumps(current, indent=2) + "\n")
    baseline = json.loads(BASELINE.read_text())
    limit = baseline["cost_micro_usd"] * (1 + MAX_RISE)
    assert current["cost_micro_usd"] <= limit, (
        f"cost {current['cost_micro_usd']} micro-USD exceeds the baseline {baseline['cost_micro_usd']} by more than "
        f"{MAX_RISE:.0%} (limit {limit:.0f}); if the rise is intended, update the baseline"
    )
    assert current["calls"] <= baseline["calls"] * (1 + MAX_RISE) + 1


def test_the_guard_itself_trips_on_a_rise() -> None:
    baseline = {"cost_micro_usd": 1000}
    assert baseline["cost_micro_usd"] * (1 + MAX_RISE) >= 1150
    assert not baseline["cost_micro_usd"] * (1 + MAX_RISE) >= 1151
