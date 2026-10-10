"""Measured fan-out benchmark with SIMULATED provider latency (no real provider; synthetic case only).

Run from backend/:  PYTHONPATH=. .venv/bin/python scripts/bench_fanout.py [latency_seconds]

Real: the orchestration service, the 51-item fan-out plan, the AI gateway's concurrency limiter and the wave
scheduling n8n uses (batches of `max_parallel`). Simulated: every model call sleeps `latency_seconds` (default
0.05 s) instead of calling a provider. The numbers show how the pipeline's own scheduling scales with
concurrency, in units of "call latencies". Nothing about real provider latency, rate limits or retries."""

import asyncio
import sys
import time

from app.agents.registry import SpecialtyRegistry
from app.ai.gateway import GatewayConfig
from tests.orch_support import make_rig
from tests.specialist_support import relaxed_reading_policy


async def one(concurrency: int, latency: float) -> tuple[float, int, int]:
    rig = await make_rig(
        enabled=tuple(SpecialtyRegistry.from_file().enabled_ids()),
        policy=relaxed_reading_policy(plan="all_enabled"),
        config=GatewayConfig(max_concurrent_requests=concurrency),
    )
    inner = rig.provider.complete

    async def slow(request):  # type: ignore[no-untyped-def]
        await asyncio.sleep(latency)
        return await inner(request)

    rig.provider.complete = slow  # type: ignore[method-assign]
    svc, run_id = rig.service, rig.run_id
    begin = await svc.begin(run_id)
    flags = dict(begin.flags)
    fan_wall = 0.0
    items = 0
    for stage in begin.stages:
        if stage.when is not None and not flags.get(stage.when, False):
            await svc.skip_stage(run_id, stage.id, "condition_not_met")
            continue
        result = await svc.run_stage(run_id, stage.id)
        flags.update(result.flags)
        if stage.kind == "fanout" and result.status != "failed":
            plan = await svc.fanout_plan(run_id, stage.id)
            started = time.monotonic()
            for i in range(0, len(plan.items), concurrency):  # n8n: waves of max_parallel
                await asyncio.gather(
                    *(svc.run_item(run_id, stage.id, it.id) for it in plan.items[i : i + concurrency])
                )
            fan_wall += time.monotonic() - started
            items += len(plan.items)
    return fan_wall, items, len(rig.provider.requests)


async def main(latency: float) -> None:
    print(f"simulated latency per call: {latency:.3f} s (all 51 specialists, synthetic case)")
    cols = ("concurrency", "fan-out wall s", "in call-latencies", "speed-up vs 1", "items")
    print(f"{cols[0]:>11} {cols[1]:>15} {cols[2]:>18} {cols[3]:>14} {cols[4]:>6}")
    base = None
    for c in (1, 2, 4, 8):
        wall, items, _ = await one(c, latency)
        base = base or wall
        print(f"{c:>11} {wall:>15.2f} {wall / latency:>18.1f} {base / wall:>14.2f} {items:>6}")


asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.05))
