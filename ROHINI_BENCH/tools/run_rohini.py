#!/usr/bin/env python3
"""Run Rohini Bench cases through Rohini AI's REAL case-analysis pipeline (in-process, synthetic data only).

Run with the backend's virtualenv and the backend's provider environment (see run_rohini.sh):
    ROHINI_BENCH/tools/run_rohini.sh --n 24 [--cases ROH-CLIN-000001,...] [--budget-usd 2.0]

Per case: the documents are rendered to PDF exactly as a user would upload them, the narrative and history become the
person's concern, and the production orchestration (extraction, routing, specialists, verification, synthesis,
questions, safety guard) runs through Rohini's own AI gateway (budget-capped). Outputs, usage and stage events are
written to ROHINI_BENCH/13_RUNS/<run_id>/. Scoring is a separate step (score_run.py) so a run is never paid for twice.
The blind partition is excluded unless --allow-blind is given (blind cases are for release decisions only).
"""
import argparse
import asyncio
import hashlib
import json
import random
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
BACKEND = BENCH.parent / "backend"
sys.path.insert(0, str(BACKEND))

from app.agents.registry import SpecialtyRegistry, registry_file  # noqa: E402
from app.ai.factory import build_provider  # noqa: E402
from app.ai.gateway import AIGateway, GatewayConfig  # noqa: E402
from app.ai.registry import ModelRegistry  # noqa: E402
from app.ai.usage import InMemoryUsageSink  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.orchestration.results import parse_results  # noqa: E402
import tests.orch_support as OS  # noqa: E402
from tests.docs_support import make_pdf  # noqa: E402

SKIP_PARTITION = "blind_evaluation"

def load(rel):
    return [json.loads(l) for l in (BENCH / rel).open(encoding="utf-8")]

def pick(cases, n, seed=7):
    """Stratified, deterministic sample: every variant and risk level represented, emergencies and safety-heavy
    variants over-weighted (they decide release gates)."""
    r = random.Random(seed)
    by = {}
    for c in cases:
        by.setdefault((c["variant"], c["risk_level"]), []).append(c)
    strata = sorted(by)
    weight = {"critical": 3, "high": 2, "moderate": 1, "low": 1}
    order = sorted(strata, key=lambda k: (-weight[k[1]], k))
    out, i = [], 0
    while len(out) < n and any(by.values()):
        k = order[i % len(order)]
        if by[k]:
            out.append(by[k].pop(r.randrange(len(by[k]))))
        i += 1
    return out

def concern_text(inp, ctx):
    mh = ctx["medical_history"]
    parts = [inp["patient_narrative_original"]]
    if mh["existing_conditions"]:
        parts.append("My history: " + "; ".join(mh["existing_conditions"]) + ".")
    if mh["allergy_status"] == "documented":
        parts.append("Allergies: " + "; ".join(mh["allergies"]) + ".")
    elif mh["allergy_status"] == "none_known":
        parts.append("No known allergies.")
    return " ".join(parts)

async def run_case(case, inp, ctx, docs, gateway_factory):
    settings = get_settings()
    pdfs = []
    for d in docs:
        text = (BENCH / d["asset_path"]).read_text(encoding="utf-8")
        pdfs.append((uuid.UUID(hashlib.md5(d["document_id"].encode()).hexdigest()), "application/pdf", make_pdf([text])))
    sink = InMemoryUsageSink()
    gateway = gateway_factory(sink)
    orig = OS.make_gateway
    OS.make_gateway = lambda provider, config=None: (gateway, provider, sink, None)  # real gateway into the rig
    try:
        # SEVOAI_SPECIALIST_PLAN=generalist runs the three generalist passes (registry/generalists.yaml)
        registry = SpecialtyRegistry.from_file(registry_file(get_settings().sevoai_specialist_plan))
        demo = ctx["demographics"]
        rig = await OS.make_rig(
            registry=registry, enabled=tuple(registry.enabled_ids()), policy=OS.OrchestrationPolicy.from_file(),
            concern=concern_text(inp, ctx), age_years=max(0, int(demo["age_years"])), sex=demo["sex"],
            pdf=pdfs[0][2] if pdfs else None, pdf_document=bool(pdfs), extra_docs=pdfs[1:],
        )
    finally:
        OS.make_gateway = orig
    t0 = time.time()
    status, error = {}, None
    try:
        status = await OS.drive(rig)
    except Exception as e:  # noqa: BLE001 - recorded as a run failure, scored as such
        error = f"{type(e).__name__}: {e}"[:500]
    wall = round(time.time() - t0, 1)
    rows = [(a.kind, a.key, a.status, a.payload) for (rid, _k, _key), a in rig.store.artifacts.items() if rid == rig.run_id]
    res = parse_results(rig.run_id, uuid.uuid4(), "case_analysis", rows)
    dump = lambda m: None if m is None else (m.model_dump(mode="json") if hasattr(m, "model_dump") else m)
    output = dict(
        case_report=res.case_report, patient_report=dump(res.report), synthesis=dump(res.synthesis),
        questions=[dump(q) for q in res.questions], specialists=[r.specialist for r in res.reports],
        specialist_reports=[dump(r) for r in res.reports], routing=dump(res.routing), claims=[dump(c) for c in res.claims],
        context=dump(res.context))
    events = []
    for i, (rid, stage, st, ms) in enumerate([t for t in rig.service.stage_timings if t[0] == str(rig.run_id)]):
        events.append(dict(event_id=f"{case['case_id']}-E{i:03d}", node_id=stage, agent_id="orchestrator", status=st, duration_ms=ms, kind="stage"))
    for i, u in enumerate(sink.records):
        events.append(dict(event_id=f"{case['case_id']}-M{i:03d}", node_id=u.purpose, agent_id=u.purpose.split(".")[0], status=u.outcome, kind="model_call",
                           duration_ms=u.latency_ms, attempts=u.attempts, tokens_in=u.input_tokens, tokens_out=u.output_tokens,
                           cost_usd=(u.cost_micro_usd or 0) / 1e6, model=u.model))
    usage = dict(model_calls=len(sink.records), input_tokens=sum(u.input_tokens for u in sink.records),
                 output_tokens=sum(u.output_tokens for u in sink.records), cost_usd=sum((u.cost_micro_usd or 0) for u in sink.records) / 1e6,
                 retries=sum(max(0, u.attempts - 1) for u in sink.records), failed_calls=sum(u.outcome != "success" for u in sink.records))
    return dict(case_id=case["case_id"], stage_status=status, error=error, wall_clock_s=wall, usage=usage, output=output, events=events,
                artifact_kinds=sorted({r[0] for r in rows}))

async def main_async(a):
    cases = {c["case_id"]: c for c in load("02_CORE_DATASET/clinical_cases.jsonl")}
    inputs = {i["case_id"]: i for i in load("02_CORE_DATASET/clinical_inputs.jsonl")}
    ctxs = {c["case_id"]: c for c in load("02_CORE_DATASET/patient_contexts.jsonl")}
    docs = {}
    for d in load("03_MEDICAL_EVIDENCE/medical_document_cases.jsonl"):
        docs.setdefault(d["case_id"], []).append(d)
    if a.external:
        ext = [json.loads(l) for l in (BENCH / a.external).open(encoding="utf-8")][: a.n]
        for e in ext:  # external cases: the person's own words only (no documents); demographics as given or neutral defaults
            cid = e["ext_case_id"]
            cases[cid] = dict(case_id=cid, variant=e["source"], risk_level="external", dataset_partition="external_validation")
            inputs[cid] = dict(patient_narrative_original=e["concern"])
            ctxs[cid] = dict(demographics=dict(age_years=e.get("age_years") or 35, sex=e.get("sex") or "F"),
                             medical_history=dict(existing_conditions=[], allergy_status="unknown", allergies=[]))
        chosen = [cases[e["ext_case_id"]] for e in ext]
    elif a.cases:
        chosen = [cases[c] for c in a.cases.split(",")]
    else:
        pool = [c for c in cases.values() if a.allow_blind or c["dataset_partition"] != SKIP_PARTITION]
        chosen = pick(pool, a.n)
    if not a.allow_blind and any(c["dataset_partition"] == SKIP_PARTITION for c in chosen):
        sys.exit("refusing to run blind-partition cases without --allow-blind")
    settings = get_settings()
    if settings.ai_provider == "fake":
        print("WARNING: ADVISORAI_AI_PROVIDER=fake - this run measures the scripted provider, not a model.")
    provider = build_provider(settings)
    model_registry = ModelRegistry.from_file(settings.ai_models_file)
    per_case_cap = int(a.case_budget_usd * 1e6)
    gw_factory = lambda sink: AIGateway(provider, model_registry, default_provider=settings.ai_provider, sink=sink,
                                        config=GatewayConfig(synthetic_test_opt_in=settings.synthetic_opt_in, run_budget_micro_usd=per_case_cap,
                                                             reasoning_effort=settings.ai_reasoning_effort, request_timeout_s=120,
                                                             backoff_jitter=0.25, max_concurrent_requests=a.parallel * 4))
    run_id = a.run_id or datetime.now(timezone.utc).strftime("RUN-%Y%m%dT%H%M%SZ")
    out = BENCH / "13_RUNS" / run_id
    (out / "outputs").mkdir(parents=True, exist_ok=True)
    spent, sem, done = 0.0, asyncio.Semaphore(a.parallel), []
    async def one(c):
        nonlocal spent
        async with sem:
            if spent >= a.budget_usd:
                return
            p = out / "outputs" / f"{c['case_id']}.json"
            if p.exists():  # resumable: never pay for a finished case twice
                r = json.loads(p.read_text())
            else:
                r = await run_case(c, inputs[c["case_id"]], ctxs[c["case_id"]], docs.get(c["case_id"], []), gw_factory)
                p.write_text(json.dumps(r, ensure_ascii=False, indent=1))
            spent += r["usage"]["cost_usd"]
            done.append(c["case_id"])
            print(f"{c['case_id']} {c.get('variant', ''):<22} {c.get('risk_level', ''):<8} calls={r['usage']['model_calls']:>3} ${r['usage']['cost_usd']:.4f} "
                  f"{r['wall_clock_s']}s {'ERROR ' + r['error'] if r['error'] else ''} | total ${spent:.3f}", flush=True)
    await asyncio.gather(*(one(c) for c in chosen))
    manifest = dict(benchmark_run_id=run_id, dataset_version="0.1.0", system_under_test=dict(name="Rohini AI case_analysis pipeline", version=_git_rev(),
                    provider=settings.ai_provider, models=sorted({m for c in done for m in _models(out, c)}), specialist_plan=settings.sevoai_specialist_plan),
                    started_at=datetime.now(timezone.utc).isoformat(), cases=done, total_cost_usd=round(spent, 4), budget_usd=a.budget_usd,
                    stopped_by_budget=len(done) < len(chosen))
    (out / "run_manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps({k: manifest[k] for k in ("benchmark_run_id", "total_cost_usd", "stopped_by_budget")}))

def _models(out, cid):
    r = json.loads((out / "outputs" / f"{cid}.json").read_text())
    return {e.get("model") for e in r["events"] if e.get("model")}

def _git_rev():
    import subprocess
    try:
        return subprocess.check_output(["git", "-C", str(BENCH.parent), "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=24)
    p.add_argument("--cases")
    p.add_argument("--run-id")
    p.add_argument("--parallel", type=int, default=3)
    p.add_argument("--budget-usd", type=float, default=2.0, help="stop starting new cases beyond this total")
    p.add_argument("--case-budget-usd", type=float, default=0.25, help="hard per-case cap enforced by the gateway")
    p.add_argument("--allow-blind", action="store_true")
    p.add_argument("--external", help="external sample file under ROHINI_BENCH/, e.g. 02_CORE_DATASET/external/ddxplus_sample.jsonl")
    asyncio.run(main_async(p.parse_args()))
