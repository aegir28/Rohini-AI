"""Ablation: what do the routed plan and the Challenger buy, and what do they cost?

Run from backend/:  PYTHONPATH=. .venv/bin/python scripts/ablation.py [--json out.json] [--md out.md]

Four configurations of the SAME synthetic case (the golden fracture case), side by side:
  all-51          every enabled specialist runs, none skipped for lack of signal (the old behaviour)
  routed-5        routed plan: the relevant specialists + Medication Safety, at most 5, no-signal skip on
  each with and without the Challenger (its own model).

Quality is measured against what the case plants: `planted_recall` is the share of planted specialist findings
that survive verification and the claim check as a live claim; `claims_kept` and `perspectives` show breadth.
Cost is the gateway's own usage ledger (calls, tokens, micro-USD) per configuration.

OFFLINE: the provider is the scripted fake, so the numbers show how the pipeline's shape changes cost and
coverage, NOT how a real model performs. A real-model ablation needs a configured provider and key, which this
script does not read: run it by hand against a staging deployment once keys exist."""

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any

from app.ai.costledger import cost_usd, run_costs
from app.ai.registry import ModelRegistry
from app.core.config import get_settings
from tests.golden_fracture import golden_case
from tests.journey_support import run_case

REGISTRY_FILE = Path(__file__).resolve().parents[2] / "registry" / "models.yaml"
CONFIGS = [
    ("all-51", "all_enabled", False, False),
    ("all-51 + challenger", "all_enabled", False, True),
    ("routed-5", "routed", True, False),
    ("routed-5 + challenger", "routed", True, True),
]


def _challenger_answer(request: Any) -> str:
    import re

    ev = re.search(r"ev_\w+", request.messages[-1].content)
    findings = (
        [
            {
                "kind": "missed_risk",
                "text": "The record mentions this; the claims do not.",
                "evidence_ids": [ev.group(0)],
            }
        ]
        if ev
        else []
    )
    return json.dumps({"findings": findings})


def _env(plan: str, skip: bool, challenger: bool) -> None:
    os.environ["SEVOAI_SPECIALIST_PLAN"] = plan
    os.environ["SPECIALIST_SKIP_NO_SIGNAL"] = "true" if skip else "false"
    os.environ["CHALLENGER_ENABLED"] = "true" if challenger else "false"
    get_settings.cache_clear()


async def one(name: str, plan: str, skip: bool, challenger: bool) -> dict[str, Any]:
    _env(plan, skip, challenger)
    case = golden_case()

    def prepare(rig: Any) -> None:
        roles: dict[str, str | None] = {"SPECIALIST": "fake-medium", "CHALLENGER": "fake-large"}
        rig.service._gw._registry = ModelRegistry.from_file(REGISTRY_FILE).with_role_models(roles, "fake")

    rig, results = await run_case(
        case, prepare=prepare, extra_responders={"ChallengerModelOutput": _challenger_answer}
    )
    live = {c.agent for c in results.claims if not c.removed}
    planted = set(case.specialists)
    cost = next(iter(run_costs(rig.usage.records).values()))
    ch = await rig.store.get_artifact(rig.run_id, "challenger")
    return {
        "config": name,
        "specialists_planned": len(
            {
                a.key
                for (rid, k, _), a in rig.store.artifacts.items()
                if rid == rig.run_id and k == "specialist"
            }
        ),
        "specialist_calls": sum(1 for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"),
        "perspectives": len(results.reports),
        "claims_kept": sum(1 for c in results.claims if not c.removed),
        "claims_removed": sum(1 for c in results.claims if c.removed),
        "planted_recall": round(len(planted & live) / len(planted), 3) if planted else None,
        "challenger_findings": len(ch.payload.get("findings", [])) if ch is not None else 0,
        "calls": cost.total.calls,
        "cost_micro_usd": cost.total.cost_micro_usd,
        "cost_usd": round(cost_usd(cost.total.cost_micro_usd), 4),
    }


def markdown(rows: list[dict[str, Any]]) -> str:
    keys = [
        "config",
        "specialist_calls",
        "perspectives",
        "claims_kept",
        "planted_recall",
        "challenger_findings",
        "calls",
        "cost_usd",
    ]
    out = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    out += ["| " + " | ".join(str(r[k]) for k in keys) + " |" for r in rows]
    base = rows[0]["cost_micro_usd"] or 1
    out.append("")
    out.append(
        "cost vs all-51: " + ", ".join(f"{r['config']} {r['cost_micro_usd'] / base:.0%}" for r in rows)
    )
    out.append("(scripted offline provider: shape of cost and coverage, not real-model quality)")
    return "\n".join(out)


async def main_async() -> list[dict[str, Any]]:
    return [await one(*c) for c in CONFIGS]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path)
    ap.add_argument("--md", type=Path)
    args = ap.parse_args()
    rows = asyncio.run(main_async())
    md = markdown(rows)
    print(md)
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2))
    if args.md:
        args.md.write_text(md + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
