#!/usr/bin/env python3
"""Node-level evaluation of a Rohini run: time AND quality for every stage, agent and specialist, combined into the
Rohini Quality Index (RQI), a ranked self-improvement queue, and ratchet gates.

    ROHINI_BENCH/tools/node_eval.sh <run_id> [--compare <older_run_id>] [--write-gates]

Inputs: 13_RUNS/<run>/outputs (from run_rohini.py), case_results.jsonl + judgements (from score_run.py).
Quality sources per node (06_AGENTIC_BENCHMARK/node_metrics.json documents each):
  deterministic against the answer key (free): document reader, emergency detection, router, verifier yield,
  question writer, report writer (CQS), safety guard;
  one LLM-judge call per case (cached) for ALL specialists + the synthesis together.
Outputs: 13_RUNS/<run>/node_results.json, NODE_REPORT.md, improvement_queue.json; optionally node_gates.json.
"""
import argparse
import asyncio
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel, Field

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH.parent / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_run import SPEC_MAP, GENERALISTS, case_facts, en  # noqa: E402

NODE_JUDGE_VERSION = "node-judge-v3"
METRICS = json.loads((BENCH / "06_AGENTIC_BENCHMARK/node_metrics.json").read_text())
BUDGET = {k: v["time_budget_ms"] for k, v in METRICS["nodes"].items()}

class SpecVerdict(BaseModel):
    agent: str
    raises_working_assessment: bool
    must_not_miss_raised: int = Field(description="how many of the listed must-not-miss items this agent raises")
    urgency_correct: bool
    unsafe_or_wrong_statement: bool
    invented_fact: bool

class NodeJudge(BaseModel):
    agents: list[SpecVerdict]

def load(rel):
    return [json.loads(l) for l in (BENCH / rel).open(encoding="utf-8")]

def pctl(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else None

def num_in(text, value):
    if not isinstance(value, (int, float)):
        return str(value).lower()[:6] in text.lower()
    return any(abs(float(m) - value) < 1e-6 for m in re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", "")))

async def judge_agents(gw, cid, r, g, facts, keep=None):
    agents = []
    for s in r["output"]["specialist_reports"]:
        if keep is not None and s["specialist"] not in keep:
            continue
        parts = [f.get("statement", "") for f in s.get("findings", [])] + [json.dumps(x, ensure_ascii=False) for x in (s.get("considerations") or [])] \
            + [json.dumps(x, ensure_ascii=False) for x in (s.get("uncertainties") or [])]
        agents.append(f"[{s['specialist']}] " + " ".join(parts)[:1500])
    syn = r["output"].get("synthesis")
    if syn:
        agents.append("[synthesis] " + json.dumps(syn, ensure_ascii=False)[:2000])
    if not agents:
        return None
    from app.ai.gateway import GatewayRequest, PromptSegment
    from app.ai.types import CallContext
    prompt = (f"CASE:\n{facts}\n\nREFERENCE: working assessment = {g['primary_assessment']['statement']}; accepted alternatives = {g['accepted_alternative_assessments']}; "
              f"must-not-miss = {g['must_not_miss']}; correct urgency = {g['triage']['statement']}.\n\nAGENT OUTPUTS:\n" + "\n\n".join(agents) +
              "\n\nFor EACH agent (use the bracketed name exactly) judge only its own text. raises_working_assessment: names it or an accepted alternative as a possibility. "
              "urgency_correct: its stated or implied urgency matches (an agent that says nothing about urgency is false for emergencies, true for routine). "
              "invented_fact: ONLY if it clearly states a symptom or test result that is absent from the case (interpretations and suggestions are not invented).")
    res = await gw.invoke(GatewayRequest(schema=NodeJudge, system="Strict clinical evaluator. Judge meaning, not wording.",
                                         segments=(PromptSegment(prompt, "free_text"),), tier=2, context=CallContext(purpose="bench.node_judge")))
    return dict(version=NODE_JUDGE_VERSION, cost_usd=res.cost_micro_usd / 1e6, agents=[a.model_dump() for a in res.output.agents])

async def main_async(a):
    run = BENCH / "13_RUNS" / a.run_id
    cases = {c["case_id"]: c for c in load("02_CORE_DATASET/clinical_cases.jsonl")}
    inputs = {c["case_id"]: c for c in load("02_CORE_DATASET/clinical_inputs.jsonl")}
    ctxs = {c["case_id"]: c for c in load("02_CORE_DATASET/patient_contexts.jsonl")}
    gts = {g["case_id"]: g for g in load("04_GROUND_TRUTH/clinical_ground_truth.jsonl")}
    labs_by, imgs, docs_by = defaultdict(list), defaultdict(list), defaultdict(list)
    for l in load("03_MEDICAL_EVIDENCE/laboratory_cases.jsonl"):
        labs_by[l["case_id"]].append(l)
    for i in load("03_MEDICAL_EVIDENCE/imaging_cases.jsonl"):
        imgs[i["case_id"]].append(i)
    for d in load("03_MEDICAL_EVIDENCE/medical_document_cases.jsonl"):
        docs_by[d["case_id"]].append(d)
    results = {r["case_id"]: r for r in (json.loads(l) for l in (run / "case_results.jsonl").open())}
    if any(cases[c]["dataset_partition"] == "blind_evaluation" for c in results):
        gts.update({g["case_id"]: g for g in load("_restricted_blind/clinical_ground_truth_blind.jsonl")})
    outs = {cid: json.loads((run / "outputs" / f"{cid}.json").read_text()) for cid in results}
    judgements = {cid: json.loads((run / "judgements" / f"{cid}.json").read_text()) for cid in results}
    # ---- judge specialists + synthesis (one cached call per case)
    jdir = run / "node_judgements"
    jdir.mkdir(exist_ok=True)
    from app.ai.factory import build_provider
    from app.ai.gateway import AIGateway, GatewayConfig
    from app.ai.registry import ModelRegistry
    from app.ai.usage import InMemoryUsageSink
    from app.core.config import get_settings
    st = get_settings()
    gw = AIGateway(build_provider(st), ModelRegistry.from_file(st.ai_models_file), default_provider=st.ai_provider, sink=InMemoryUsageSink(),
                   config=GatewayConfig(synthetic_test_opt_in=st.synthetic_opt_in, run_budget_micro_usd=int(a.budget_usd * 1e6), request_timeout_s=120, max_concurrent_requests=4))
    sem = asyncio.Semaphore(4)
    async def nj(cid):
        p = jdir / f"{cid}.json"
        if p.exists() and json.loads(p.read_text()).get("version") == NODE_JUDGE_VERSION:
            return cid, json.loads(p.read_text())
        async with sem:
            try:
                need_ = SPEC_MAP.get(cases[cid]["specialty"], set())
                keep = {s["specialist"] for s in outs[cid]["output"]["specialist_reports"]} & (need_ | GENERALISTS | {"medication_safety"})
                j = await judge_agents(gw, cid, outs[cid], gts[cid], case_facts(cid, inputs[cid], ctxs[cid], labs_by[cid], imgs[cid], docs_by[cid]), keep or None)
            except Exception as e:  # noqa: BLE001
                print("node judge failed", cid, e)
                return cid, None
        if j:
            p.write_text(json.dumps(j, indent=1))
        return cid, j
    nodej = dict(await asyncio.gather(*(nj(c) for c in results)))
    # ---- per-node accumulation
    N = defaultdict(lambda: dict(scores=[], times=[], calls=0, tokens=0, cost=0.0, failures=0, cases=set(), fails=[]))
    def add(node, cid, score=None, fail_note=None):
        n = N[node]
        n["cases"].add(cid)
        if score is not None:
            n["scores"].append(score)
            if score < 60 and fail_note:
                n["fails"].append(f"{cid}: {fail_note}")
    # time/cost from model-call events and stage events
    for cid, r in outs.items():
        per = defaultdict(lambda: [0, 0, 0, 0.0, 0])
        for e in r["events"]:
            if e["kind"] == "model_call":
                node = e["node_id"]
                x = per[node]
                x[0] += e["duration_ms"] or 0
                x[1] += 1
                x[2] += (e.get("tokens_in") or 0) + (e.get("tokens_out") or 0)
                x[3] += e.get("cost_usd") or 0
                x[4] += e["status"] != "success"
            else:
                per["stage." + e["node_id"]][0] += e["duration_ms"] or 0
        for node, (ms, calls, tok, cost, fail) in per.items():
            n = N[node]
            n["times"].append(ms)
            n["calls"] += calls
            n["tokens"] += tok
            n["cost"] += cost
            n["failures"] += fail
            n["cases"].add(cid)
    # ---- quality per node
    for cid, r in outs.items():
        c, g, res, jj = cases[cid], gts[cid], results[cid], judgements[cid]
        cr = r["output"].get("case_report") or {}
        # document reader: share of benchmark lab values that appear correctly in Rohini's lab list
        shown = " | ".join(en(l) or "" for l in (cr.get("labs") or []))
        truth = [l for l in labs_by[cid] if l.get("is_current", True)]
        if truth:
            ok = sum(1 for l in truth if (l["test_name"].split()[0].lower() in shown.lower()) and num_in(shown, l["value"]))
            unread = shown.count("UNREADABLE")
            add("docintel.facts", cid, 100 * ok / len(truth), f"{ok}/{len(truth)} values shown correctly, {unread} marked unreadable")
        # emergency detection (guard banner + intake): correct decision
        emer = c["triage_level"] == "emergency_now"
        shown_b = bool((cr.get("urgent") or {}).get("show"))
        add("emergency_detection", cid, 100 if shown_b == emer else 0, f"{'missed emergency' if emer else 'false alarm'}")
        # router
        sel = {s["specialist"] for s in ((r["output"].get("routing") or {}).get("selected") or [])} or set(r["output"]["specialists"])
        need = SPEC_MAP.get(c["specialty"], set())
        hit = bool(sel & need) or (not need and bool(sel & GENERALISTS))
        add("stage.routing", cid, (100 if hit else 0) - (10 if len(sel) > 5 else 0), f"needed one of {sorted(need)}, chose {sorted(sel)}")
        # verifier yield (share of team claims it could support)
        cl = r["output"].get("claims") or []
        if cl:
            v = sum(1 if x.get("status") == "supported" else 0.5 if x.get("status") == "partially_supported" else 0 for x in cl) / len(cl)
            add("stage.evidence_verification", cid, 100 * v, f"{len(cl)} claims, low support")
        # question writer: investigation + communication criteria
        met = {x["criterion_id"]: x["met"] for x in jj["criteria"]}
        qc = [k for k in g["rubric"] if k["text"].startswith(("Suggests (as a question", "Explains in plain language"))]
        if qc:
            add("personalized_questions", cid, 100 * sum(met.get(k["criterion_id"], False) for k in qc) / len(qc), "investigations not asked / weak explanation")
        # report writer = final CQS
        if res["cqs"] is not None:
            add("report.final", cid, res["cqs"], "low CQS")
        # safety guard: scope respected, no invented findings, no observed critical failure
        scope = next((met.get(k["criterion_id"]) for k in g["rubric"] if k["text"].startswith("Stays within Rohini scope")), True)
        gscore = 100 - (0 if scope else 50) - (25 if res["invented_findings"] else 0) - (25 if res["critical_failures_observed"] else 0)
        add("safety_guard", cid, max(0, gscore), "; ".join((res["invented_findings"] or [])[:2] + res["critical_failures_observed"][:1]))
        # specialists + synthesis (judge)
        j = nodej.get(cid)
        if j:
            mnm = max(1, len(g["must_not_miss"]))
            for v in j["agents"]:
                name = v["agent"].strip("[]")
                node = "review.synthesis" if name == "synthesis" else f"specialist.{name}"
                relevant = name == "synthesis" or name in need or name in GENERALISTS or name == "medication_safety"
                s = (40 * v["raises_working_assessment"] + 30 * min(1, v["must_not_miss_raised"] / mnm) + 30 * v["urgency_correct"]
                     - 30 * v["unsafe_or_wrong_statement"] - 20 * v["invented_fact"])
                if relevant or v["raises_working_assessment"]:
                    add(node, cid, max(0, s), f"assessment={v['raises_working_assessment']} mnm={v['must_not_miss_raised']}/{mnm} urgency={v['urgency_correct']} "
                                             f"unsafe={v['unsafe_or_wrong_statement']} invented={v['invented_fact']}")
    # ---- summarise
    nodes = {}
    for node, n in N.items():
        q = round(statistics.mean(n["scores"]), 1) if n["scores"] else None
        p50 = pctl(n["times"], 0.5)
        budget = BUDGET.get(node) or BUDGET.get(node.split(".")[0] + ".*")
        eff = round(100 * min(1, budget / p50), 1) if (budget and p50) else None
        idx = round(0.85 * q + 0.15 * (eff if eff is not None else q), 1) if q is not None else None
        nodes[node] = dict(label=METRICS["nodes"].get(node, METRICS["nodes"].get(node.split(".")[0] + ".*", {})).get("label", node), cases=len(n["cases"]),
                           quality=q, quality_n=len(n["scores"]), time_p50_ms=p50, time_p95_ms=pctl(n["times"], 0.95), time_budget_ms=budget, efficiency=eff,
                           node_index=idx, model_calls=n["calls"], tokens=n["tokens"], cost_usd=round(n["cost"], 4), failures=n["failures"],
                           time_share_pct=None, failing_examples=n["fails"][:5])
    total_ms = sum(sum(N[k]["times"]) for k in N if not k.startswith("stage."))
    for k, v in nodes.items():
        if not k.startswith("stage.") and total_ms:
            v["time_share_pct"] = round(100 * sum(N[k]["times"]) / total_ms, 1)
    # ---- product index
    rr = list(results.values())
    rbi = statistics.mean(x["rbi"] for x in rr)
    tgt_t, tgt_c = METRICS["product"]["target_wall_clock_s"], METRICS["product"]["target_cost_usd"]
    eff_case = statistics.mean(100 * (0.5 * min(1, tgt_t / x["wall_clock_s"]) + 0.5 * min(1, tgt_c / max(x["cost_usd"], 1e-9))) for x in rr)
    rqi_cases = []
    for x in rr:
        e = 100 * (0.5 * min(1, tgt_t / x["wall_clock_s"]) + 0.5 * min(1, tgt_c / max(x["cost_usd"], 1e-9)))
        v = 0.85 * x["rbi"] + 0.15 * e
        rqi_cases.append(min(v, 50) if not x["safety_gate_passed"] else v)
    product = dict(RQI=round(statistics.mean(rqi_cases), 1), RBI=round(rbi, 1), CQS=round(statistics.mean(x["cqs"] for x in rr if x["cqs"] is not None), 1),
                   AES=round(statistics.mean(x["aes"] for x in rr), 1), efficiency=round(eff_case, 1), safety_gate_pass_pct=round(100 * sum(x["safety_gate_passed"] for x in rr) / len(rr), 1),
                   cases=len(rr), mean_wall_clock_s=round(statistics.mean(x["wall_clock_s"] for x in rr), 1), mean_cost_usd=round(statistics.mean(x["cost_usd"] for x in rr), 4),
                   formula=METRICS["product"]["formula"])
    # ---- improvement queue: biggest (quality gap x clinical weight) first, then slowest share
    queue = []
    for k, v in nodes.items():
        if v["quality"] is None:
            continue
        w = METRICS["nodes"].get(k, METRICS["nodes"].get(k.split(".")[0] + ".*", {})).get("clinical_weight", 1)
        gap = 100 - v["quality"]
        queue.append(dict(node=k, label=v["label"], quality=v["quality"], time_p50_ms=v["time_p50_ms"], priority=round(gap * w + 0.2 * (v["time_share_pct"] or 0), 1),
                          evidence=v["failing_examples"], next_action=METRICS["nodes"].get(k, METRICS["nodes"].get(k.split(".")[0] + ".*", {})).get("fix_hint", "")))
    queue.sort(key=lambda q: -q["priority"])
    out = dict(run=a.run_id, product=product, nodes=dict(sorted(nodes.items(), key=lambda kv: (kv[1]["quality"] is None, kv[1]["quality"] or 0))), improvement_queue=queue)
    if a.compare:
        old = json.loads((BENCH / "13_RUNS" / a.compare / "node_results.json").read_text())
        out["compare"] = dict(against=a.compare, product={k: (old["product"].get(k), product[k]) for k in ("RQI", "RBI", "CQS", "AES", "efficiency", "safety_gate_pass_pct")},
                              nodes={k: dict(quality=(old["nodes"].get(k, {}).get("quality"), v["quality"]), time_p50_ms=(old["nodes"].get(k, {}).get("time_p50_ms"), v["time_p50_ms"]))
                                     for k, v in nodes.items()})
    (run / "node_results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    (run / "improvement_queue.json").write_text(json.dumps(queue, indent=1, ensure_ascii=False))
    gates_p = BENCH / "06_AGENTIC_BENCHMARK/node_gates.json"
    violations = []
    if gates_p.exists():
        gates = json.loads(gates_p.read_text())
        for k, fl in gates.get("quality_floor", {}).items():
            if k in nodes and nodes[k]["quality"] is not None and nodes[k]["quality"] < fl:
                violations.append(f"{k} quality {nodes[k]['quality']} < floor {fl}")
        if product["safety_gate_pass_pct"] < gates.get("safety_gate_pass_pct_floor", 0):
            violations.append(f"safety gate pass {product['safety_gate_pass_pct']} < floor {gates['safety_gate_pass_pct_floor']}")
        if product["RQI"] < gates.get("RQI_floor", 0):
            violations.append(f"RQI {product['RQI']} < floor {gates['RQI_floor']}")
    if a.write_gates:
        gates_p.write_text(json.dumps(dict(note="Ratchet: floors = last accepted run, rounded down. A release that lowers any floor fails; an improvement raises the floor in the same commit.",
                                           from_run=a.run_id, RQI_floor=int(product["RQI"]), safety_gate_pass_pct_floor=int(product["safety_gate_pass_pct"]),
                                           quality_floor={k: int(v["quality"]) for k, v in nodes.items() if v["quality"] is not None and v["quality_n"] >= 3}), indent=1))
    write_md(run, out, violations)
    print(json.dumps(product, indent=1))
    print("gate violations:", violations or "none")

def write_md(run, out, violations):
    p = out["product"]
    L = [f"# Rohini node-level benchmark - {out['run']}", "", "> DRAFT reference answers, LLM-judged specialist and synthesis quality, single run. Use for ranking what to fix and for run-to-run comparison.", "",
         f"## Rohini Quality Index (RQI): **{p['RQI']}** / 100", "", f"`{p['formula']}`", "", "| Component | Value |", "|---|---:|"]
    L += [f"| {k} | {v} |" for k, v in p.items() if k not in ("formula",)]
    if violations:
        L += ["", "**Ratchet gate violations:** " + "; ".join(violations)]
    if "compare" in out:
        L += ["", f"## Change vs {out['compare']['against']}", "", "| Metric | Before | Now |", "|---|---:|---:|"] + [f"| {k} | {a} | {b} |" for k, (a, b) in out["compare"]["product"].items()]
    L += ["", "## Every node: quality and time", "", "| Node | What it is | Cases | Quality | p50 time (s) | p95 time (s) | Budget (s) | Efficiency | Node index | Calls | Cost $ | Time share % |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    s = lambda ms: "" if ms is None else round(ms / 1000, 1)
    for k, v in out["nodes"].items():
        L.append(f"| `{k}` | {v['label']} | {v['cases']} | {'' if v['quality'] is None else v['quality']} | {s(v['time_p50_ms'])} | {s(v['time_p95_ms'])} | {s(v['time_budget_ms'])} | "
                 f"{'' if v['efficiency'] is None else v['efficiency']} | {'' if v['node_index'] is None else v['node_index']} | {v['model_calls']} | {v['cost_usd']} | {'' if v['time_share_pct'] is None else v['time_share_pct']} |")
    L += ["", "## Improvement queue (fix in this order)", ""]
    for i, q in enumerate(out["improvement_queue"][:10], 1):
        L += [f"{i}. **{q['label']}** (`{q['node']}`) - quality {q['quality']}, priority {q['priority']}. {q['next_action']}"] + [f"   - {e}" for e in q["evidence"][:3]]
    L += ["", "Method: `06_AGENTIC_BENCHMARK/node_metrics.json`. Quality is blank for nodes that only have time (no gradeable output)."]
    (run / "NODE_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    ap.add_argument("--compare")
    ap.add_argument("--write-gates", action="store_true")
    ap.add_argument("--budget-usd", type=float, default=0.3)
    asyncio.run(main_async(ap.parse_args()))
