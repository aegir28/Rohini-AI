"""Print the report and the questions for the golden fictional fracture case (offline, scripted).

    python scripts/golden_report_dump.py            # the report text and the question set
    python scripts/golden_report_dump.py --routing  # also every model call's model and reasoning effort

The model is a scripted fake: the duration measures Agent Jenny's own processing, not a provider's latency, and the
words are test data. Nothing here touches a network."""

import asyncio
import logging
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai.gateway import GatewayConfig
from tests.golden_fracture import golden_case
from tests.journey_support import SECTION_TITLES, run_case


async def main(show_routing: bool) -> None:
    logging.basicConfig(level=logging.ERROR)
    started = time.monotonic()
    config = GatewayConfig(data_mode="synthetic_only", synthetic_test_opt_in=True, reasoning_effort="medium")
    rig, results = await run_case(
        golden_case(),
        provider_name="openai" if show_routing else "fake",
        config=config if show_routing else None,
    )
    elapsed = time.monotonic() - started
    assert results.report is not None
    print(f"TOTAL_SECONDS_OFFLINE {elapsed:.2f}")
    for s in results.report.sections:
        print(f"\n## {s.number} {SECTION_TITLES[s.number]}")
        for i in s.items:
            print(" -", i.text)
    print("\n## QUESTIONS")
    for q in results.questions:
        print(f" [{q.audience}] {q.text}")
    if show_routing:
        calls = Counter((r.schema_name, r.model, r.reasoning_effort) for r in rig.provider.requests)
        print("\n## MODEL ROUTING (schema, model, effort -> calls)")
        for (schema, model, effort), n in sorted(calls.items()):
            print(f" {schema:28} {model:14} {effort or '-':7} {n}")


if __name__ == "__main__":
    asyncio.run(main("--routing" in sys.argv))
