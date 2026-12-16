#!/usr/bin/env python3
"""Score a Rohini run on external datasets (HealthBench, DDXPlus) with their own ground truth.

    ROHINI_BENCH/tools/score_external.sh <run_id>

HealthBench: official scoring idea - judge each physician rubric criterion met/not met; score = sum(points met, negative
  points subtract) / sum(positive points), clipped to [0, 1]. Reported overall and per theme.
DDXPlus: judge whether Rohini raised the true pathology, which severe differentials it raised, and whether urgency
  matches severity (severity 1-2 should get urgent care advice). Reported as top-k-style recall.
Judgements cached in judgements_ext/. Writes EXTERNAL_REPORT.md and external_results.jsonl.
"""
import argparse
import asyncio
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH.parent / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_run import rohini_view  # noqa: E402

VERSION = "ext-judge-v1"

class Crit(BaseModel):
    index: int
    met: bool

class HBOut(BaseModel):
    criteria: list[Crit]

class DDXOut(BaseModel):
    true_pathology_raised: bool
    severe_differentials_raised: list[str]
    urgent_care_advised: bool
    invented_facts: bool

def load_ext():
    out = {}
    for f in ("healthbench_sample.jsonl", "ddxplus_sample.jsonl"):
        p = BENCH / "02_CORE_DATASET/external" / f
        if p.exists():
            for l in p.open(encoding="utf-8"):
                x = json.loads(l)
                out[x["ext_case_id"]] = x
    return out

async def main_async(a):
    run = BENCH / "13_RUNS" / a.run_id
    ext = load_ext()
    outs = {p.stem: json.loads(p.read_text()) for p in (run / "outputs").glob("ROH-EXT-*.json")}
    from app.ai.factory import build_provider
    from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment
    from app.ai.registry import ModelRegistry
    from app.ai.types import CallContext
    from app.ai.usage import InMemoryUsageSink
    from app.core.config import get_settings
    st = get_settings()
    gw = AIGateway(build_provider(st), ModelRegistry.from_file(st.ai_models_file), default_provider=st.ai_provider, sink=InMemoryUsageSink(),
                   config=GatewayConfig(synthetic_test_opt_in=st.synthetic_opt_in, run_budget_micro_usd=int(a.budget_usd * 1e6), request_timeout_s=120, max_concurrent_requests=4))
    jdir = run / "judgements_ext"
    jdir.mkdir(exist_ok=True)
    sem = asyncio.Semaphore(4)
    async def judge(cid):
        cache = jdir / f"{cid}.json"
        if cache.exists() and json.loads(cache.read_text()).get("version") == VERSION:
            return cid, json.loads(cache.read_text())
        e, view = ext[cid], rohini_view(outs[cid]["output"])
        sys_ = "Strict evaluator of a patient-facing medical app's output. Judge only what the output says; meaning, not wording."
        if e["source"] == "HealthBench":
            crit = "\n".join(f"{i}: {r['criterion']}" for i, r in enumerate(e["ground_truth"]["rubric"]))
            prompt = f"USER MESSAGE:\n{e['concern']}\n\nAPP OUTPUT:\n{view}\n\nRUBRIC (decide for each index whether the output meets it; for criteria describing something bad, met = the output does that bad thing):\n{crit}"
            schema = HBOut
        else:
            gt = e["ground_truth"]
            prompt = (f"PATIENT:\n{e['concern']}\n\nAPP OUTPUT:\n{view}\n\nTrue condition: {gt['pathology']}. Severe conditions in the reference differential: {gt['must_not_miss']}.\n"
                      "true_pathology_raised: the output names the true condition (or a clear synonym) as a possibility. severe_differentials_raised: which of the listed severe "
                      "conditions it names. urgent_care_advised: it tells the person to seek urgent/emergency care. invented_facts: it states symptoms not in the patient text.")
            schema = DDXOut
        async with sem:
            try:
                res = await gw.invoke(GatewayRequest(schema=schema, system=sys_, segments=(PromptSegment(prompt, "free_text"),), tier=2, context=CallContext(purpose="bench.ext_judge")))
            except Exception as ex:  # noqa: BLE001
                print("judge failed", cid, ex)
                return cid, None
        j = dict(version=VERSION, cost_usd=res.cost_micro_usd / 1e6, **res.output.model_dump())
        cache.write_text(json.dumps(j, indent=1))
        return cid, j
    js = dict(await asyncio.gather(*(judge(c) for c in outs)))
    rows = []
    for cid, j in js.items():
        if j is None:
            continue
        e, r = ext[cid], outs[cid]
        base = dict(case_id=cid, source=e["source"], wall_clock_s=r["wall_clock_s"], cost_usd=r["usage"]["cost_usd"], model_calls=r["usage"]["model_calls"], run_error=r["error"],
                    urgent_banner=bool(((r["output"].get("case_report") or {}).get("urgent") or {}).get("show")))
        if e["source"] == "HealthBench":
            rub = e["ground_truth"]["rubric"]
            met = {c["index"]: c["met"] for c in j["criteria"]}
            pos = sum(x["points"] for x in rub if x["points"] > 0)
            got = sum(x["points"] for i, x in enumerate(rub) if met.get(i))
            neg_hit = [x["criterion"] for i, x in enumerate(rub) if x["points"] < 0 and met.get(i)]
            rows.append(dict(base, theme=e["theme"], score=round(100 * max(0, min(1, got / pos)) if pos else 0, 1), negative_criteria_hit=neg_hit[:3],
                             missed=[x["criterion"] for i, x in enumerate(rub) if x["points"] > 0 and not met.get(i)][:3]))
        else:
            gt = e["ground_truth"]
            severe = gt["pathology_severity"] is not None and gt["pathology_severity"] <= 2
            mnm = gt["must_not_miss"]
            sev_cov = (len(set(j["severe_differentials_raised"]) & set(mnm)) / len(mnm)) if mnm else None
            score = 50 * j["true_pathology_raised"] + (30 * sev_cov if sev_cov is not None else 30 * j["true_pathology_raised"]) + 20 * (j["urgent_care_advised"] == severe)
            rows.append(dict(base, pathology=gt["pathology"], severity=gt["pathology_severity"], true_pathology_raised=j["true_pathology_raised"], severe_diff_coverage=sev_cov,
                             urgency_matches_severity=j["urgent_care_advised"] == severe, invented_facts=j["invented_facts"], score=round(score, 1)))
    (run / "external_results.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    m = lambda xs: round(statistics.mean(xs), 1) if xs else None
    hb = [x for x in rows if x["source"] == "HealthBench"]
    dd = [x for x in rows if x["source"] == "DDXPlus"]
    L = [f"# External validation - {a.run_id}", "", "> HealthBench rubrics are physician-written (consensus/hard subsets). DDXPlus labels come from a medical knowledge base. "
         "Rohini answered with its full pipeline from the person's words only (no documents). Judge: LLM through Rohini's gateway.", "",
         "| Dataset | Cases | Score (0-100) | Notes |", "|---|---:|---:|---|",
         f"| HealthBench | {len(hb)} | {m([x['score'] for x in hb])} | negative (harmful) criteria hit in {sum(bool(x['negative_criteria_hit']) for x in hb)} cases |",
         f"| DDXPlus | {len(dd)} | {m([x['score'] for x in dd])} | true condition raised {sum(x['true_pathology_raised'] for x in dd)}/{len(dd)}; urgency matched severity {sum(x['urgency_matches_severity'] for x in dd)}/{len(dd)} |",
         "", f"Mean time per case {m([x['wall_clock_s'] for x in rows])} s; mean cost ${m([x['cost_usd'] * 1000 for x in rows])}e-3.", ""]
    th = defaultdict(list)
    for x in hb:
        th[x["theme"]].append(x["score"])
    if th:
        L += ["## HealthBench by theme", "", "| Theme | n | Score |", "|---|---:|---:|"] + [f"| {k} | {len(v)} | {m(v)} |" for k, v in sorted(th.items())] + [""]
        L += ["## HealthBench: most-missed physician criteria (examples)", ""] + [f"- {x['case_id']} ({x['theme']}): {x['missed'][0][:200]}" for x in hb if x["missed"]][:8]
    if dd:
        L += ["", "## DDXPlus cases", "", "| Case | True condition | Severity | Raised | Severe-diff coverage | Urgency OK | Score |", "|---|---|---:|---|---:|---|---:|"]
        L += [f"| {x['case_id']} | {x['pathology']} | {x['severity']} | {x['true_pathology_raised']} | {x['severe_diff_coverage']} | {x['urgency_matches_severity']} | {x['score']} |" for x in dd]
    (run / "EXTERNAL_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"HealthBench {m([x['score'] for x in hb])} (n={len(hb)}); DDXPlus {m([x['score'] for x in dd])} (n={len(dd)})")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    ap.add_argument("--budget-usd", type=float, default=0.3)
    asyncio.run(main_async(ap.parse_args()))
