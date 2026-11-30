"""Pack-test screen callable for the evaluator's packtests runner:
    from rohini.packscreen import screen
    screen(pack: dict, facts: list[dict]) -> "concern" | "no_signal" | "cannot_tell"
Uses the model gateway (mock by default; mock results prove plumbing only). A concern needs cited facts."""
from __future__ import annotations

import asyncio
from typing import Any

from .llm import LLM
from .gateway import MockGateway, ModelGateway
from .settings import RunConfig
from .skillpacks import SkillPack

_default_gateway: ModelGateway | None = None


def set_gateway(gw: ModelGateway | None) -> None:
    global _default_gateway
    _default_gateway = gw


def _fact_views(facts: list[dict]) -> list[dict]:
    out = []
    for i, f in enumerate(facts or []):
        out.append({"id": f.get("id") or f"t{i}", "kind": f.get("kind", "lab_value"), "name": str(f.get("name", "")),
                    "value": None if f.get("value") is None else str(f.get("value")), "unit": f.get("unit"),
                    "ref_range": f.get("ref_range"), "date": f.get("date"), "status": "verified"})
    return out


async def screen_async(pack: dict | SkillPack, facts: list[dict], gateway: ModelGateway | None = None) -> str:
    p = pack if isinstance(pack, SkillPack) else SkillPack.model_validate(pack)
    gw = gateway or _default_gateway or MockGateway()
    llm = LLM(gw, RunConfig(name="packscreen"))
    views = _fact_views(facts)
    out = await llm.call("screen", "domain_screen", {"language": "en", "facts": views, "packs": [p.brief()]},
                         effort_role="screen", max_out=1500)
    known = {v["id"] for v in views}
    for r in out.results:
        if r.domain_id == p.domain_id:
            if r.outcome == "concern" and not [i for i in r.fact_ids if i in known]:
                return "cannot_tell"          # a concern with no cited fact is not a concern
            return r.outcome
    return "cannot_tell"


def screen(pack: dict, facts: list[Any]) -> str:
    """Synchronous entry point (safe when no event loop is running; otherwise runs in a worker thread)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(screen_async(pack, facts))
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(1) as ex:
        return ex.submit(lambda: asyncio.run(screen_async(pack, facts))).result()
