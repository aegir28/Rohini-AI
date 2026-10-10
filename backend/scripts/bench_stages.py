"""Mock benchmark: model calls and orchestration time per stage for one synthetic case.

NO real provider is called. Run from backend/:
    PYTHONPATH=. .venv/bin/python scripts/bench_stages.py [assumed_call_seconds]

Measures: how many model requests each stage makes, and how long the orchestration code itself takes (the
provider is instant). Does NOT measure provider latency, rate-limit waits or retries of a real run. The
"projection" lines are arithmetic on an ASSUMED per-call latency, not a measurement. Synthetic data only."""

import asyncio
import math
import sys

from app.agents.registry import SpecialtyRegistry
from tests.orch_support import drive, make_rig
from tests.specialist_support import relaxed_reading_policy


async def main(call_s: float) -> None:
    rig = await make_rig(
        enabled=tuple(SpecialtyRegistry.from_file().enabled_ids()),
        policy=relaxed_reading_policy(plan="all_enabled"),
    )
    calls: dict[str, int] = {}
    inner = rig.service.run_stage

    async def counted(run_id, stage_id):  # type: ignore[no-untyped-def]
        before = len(rig.provider.requests)
        result = await inner(run_id, stage_id)
        calls[stage_id] = calls.get(stage_id, 0) + len(rig.provider.requests) - before
        return result

    rig.service.run_stage = counted  # type: ignore[method-assign]
    await drive(rig)
    ms = {s: d for _, s, st, d in rig.service.stage_timings}
    print(f"{'stage':26} {'model calls':>11} {'orchestration ms':>17}")
    for stage, ms_taken in ms.items():
        print(f"{stage:26} {calls.get(stage, 0):>11} {ms_taken:>17}")
    total = len(rig.provider.requests)
    fan = total - sum(calls.values())  # the per-specialist work items run outside run_stage
    print(f"{'specialist work items':26} {fan:>11}")
    print(f"\nmodel calls in total: {total}")
    print(f"\nPROJECTION (assumed {call_s:.0f}s per call, calls independent; not a measurement):")
    for c in (1, 2, 4):
        print(f"  specialist calls={fan}, concurrency {c}: ~{math.ceil(fan / c) * call_s / 60:.1f} min")


asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 30.0))
