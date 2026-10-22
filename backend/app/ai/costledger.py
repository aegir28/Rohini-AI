"""Cost per run and per stage, from the usage records the gateway already writes (tokens, micro-USD, latency).

Pure functions over `UsageRecord`s: the same numbers the database holds, so a test, the ablation script and an
admin view all read one definition of "what a run cost". Numbers only; a record carries no content."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from app.ai.usage import UsageRecord

UNASSIGNED = "unassigned"


@dataclass(frozen=True, slots=True)
class CostLine:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_micro_usd: int = 0
    unpriced_calls: int = 0  # calls whose model had no price entered (their cost is unknown, not zero)
    latency_ms: int = 0

    def plus(self, r: UsageRecord) -> "CostLine":
        return CostLine(
            self.calls + 1,
            self.input_tokens + r.input_tokens,
            self.output_tokens + r.output_tokens,
            self.cost_micro_usd + (r.cost_micro_usd or 0),
            self.unpriced_calls + (1 if r.cost_micro_usd is None else 0),
            self.latency_ms + r.latency_ms,
        )

    def as_dict(self) -> dict[str, int]:
        return {
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_micro_usd": self.cost_micro_usd,
            "unpriced_calls": self.unpriced_calls,
            "latency_ms": self.latency_ms,
        }


@dataclass(frozen=True, slots=True)
class RunCost:
    run_id: str
    total: CostLine
    by_stage: dict[str, CostLine]

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "total": self.total.as_dict(),
            "stages": {
                k: v.as_dict() for k, v in sorted(self.by_stage.items(), key=lambda kv: -kv[1].cost_micro_usd)
            },
        }


def run_costs(records: Iterable[UsageRecord]) -> dict[str, RunCost]:
    """One `RunCost` per run id (records with no run are left out: they belong to no run)."""
    totals: dict[str, CostLine] = defaultdict(CostLine)
    stages: dict[str, dict[str, CostLine]] = defaultdict(lambda: defaultdict(CostLine))
    for r in records:
        if not r.run_id:
            continue
        totals[r.run_id] = totals[r.run_id].plus(r)
        stage = r.node_id or UNASSIGNED
        stages[r.run_id][stage] = stages[r.run_id][stage].plus(r)
    return {rid: RunCost(rid, totals[rid], dict(stages[rid])) for rid in totals}


def cost_usd(micro: int) -> float:
    return micro / 1_000_000
