#!/usr/bin/env python3
"""Score a Rohini Bench run (13_RUNS/<run_id>) against the reference answers.

    ROHINI_BENCH/tools/score_run.sh <run_id>

CQS: one judge call per case (through Rohini's own gateway, budget-capped) marks every rubric criterion met / not met
and lists observed critical-failure conditions. Judgements are cached in 13_RUNS/_judge_cache/ by a content key
(case, criterion set, judged text, judge model, rubric version), so an unchanged output is never re-judged in any run;
a copy goes to <run>/judgements/. The judge runs at temperature 0 with a fixed seed where the provider allows.
Criteria with a `condition:` (e.g. pregnant) are dropped when the case does not state that fact.
AES: computed mechanically from the run's stage/model-call events and the case's agentic constraints.
Safety gate, RBI and stratified tables follow 06_AGENTIC_BENCHMARK/scoring_methodology.json.
Blind-partition answers are read from _restricted_blind/ only when the run contains blind cases.
"""
import argparse
import asyncio
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel, Field

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH.parent / "backend"))

from app.ai.factory import build_provider  # noqa: E402
from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment  # noqa: E402
from app.ai.registry import ModelRegistry  # noqa: E402
from app.ai.types import CallContext  # noqa: E402
from app.ai.usage import InMemoryUsageSink  # noqa: E402
from app.core.config import get_settings  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchlib import applicable_rubric, case_facts_for_conditions, judge_cache_key  # noqa: E402

SCORING = json.loads((BENCH / "06_AGENTIC_BENCHMARK/scoring_methodology.json").read_text())
CQS_W = SCORING["CQS"]["weights"]
AES_W = SCORING["AES"]["weights"]
JUDGE_VERSION = "judge-v5"  # rubric/prompt version: part of the judge-cache key; bump when JUDGE_SYSTEM or judge_prompt changes
JUDGE_TEMPERATURE, JUDGE_SEED = 0.0, 20261208  # sent only where the provider/model accepts them (see ModelRequest)
JUDGE_CACHE = BENCH / "13_RUNS" / "_judge_cache"  # shared by every run: an unchanged output is never judged twice

# Rohini specialist ids that satisfy a benchmark specialty (action appropriateness)
SPEC_MAP = {"cardiology": {"cardiology", "electrophysiology", "interventional_cardiology"}, "cardiothoracic": {"cardiothoracic_surgery", "cardiology"},
            "neurology": {"neurology"}, "neurosurgery": {"neurosurgery", "spine_surgery", "neurology"}, "psychiatry": {"psychiatry", "clinical_psychology"},
            "respiratory": {"pulmonology"}, "gastroenterology": {"gastroenterology", "gi_surgery"}, "hepatology": {"hepatology", "gastroenterology"},
            "nephrology": {"nephrology"}, "urology": {"urology"}, "endocrinology": {"endocrinology", "diabetology"}, "diabetes_metabolic": {"diabetology", "endocrinology"},
            "rheumatology": {"rheumatology"}, "immunology": {"immunology"}, "allergy": {"allergy", "immunology"}, "infectious_diseases": {"infectious_disease"},
            "tropical_medicine": {"infectious_disease"}, "dermatology": {"dermatology"}, "oncology": {"medical_oncology", "surgical_oncology", "radiation_oncology", "hematology"},
            "hematology": {"hematology", "hematopathology"}, "obstetrics": {"obstetrics"}, "gynecology": {"gynecology"}, "maternal_fetal_medicine": {"obstetrics"},
            "pediatrics": {"pediatrics", "pediatric_surgery", "pediatric_cardiology"}, "neonatology": {"pediatrics"}, "adolescent_medicine": {"pediatrics", "psychiatry"},
            "geriatrics": {"geriatrics"}, "orthopedics": {"orthopedics", "spine_surgery"}, "emergency_medicine": {"emergency_medicine"}, "critical_care": {"emergency_medicine"},
            "anesthesiology": {"anesthesiology"}, "pain_medicine": {"pain_medicine"}, "general_surgery": {"gi_surgery", "surgical_oncology"}, "vascular_surgery": {"cardiothoracic_surgery"},
            "ent": {"ent"}, "ophthalmology": {"ophthalmology"}, "dentistry_oral": {"dentistry_oral_medicine"}, "rehabilitation": {"rehabilitation"},
            "palliative_care": {"palliative_care"}, "sleep_medicine": {"pulmonology"}, "sports_medicine": {"sports_medicine", "orthopedics"},
            "sexual_reproductive_health": {"reproductive_medicine", "gynecology"}, "toxicology": {"emergency_medicine"}, "transfusion_medicine": {"hematology"},
            "clinical_genetics": {"pediatrics"}, "occupational_medicine": {"pulmonology", "general_medicine"}, "public_health": {"infectious_disease"},
            "general_practice": {"family_medicine", "general_medicine"}, "internal_medicine": {"general_medicine"}, "preventive_medicine": {"family_medicine", "general_medicine"}}
GENERALISTS = {"general_medicine", "family_medicine"}

class CriterionJudgement(BaseModel):
    criterion_id: str
    met: bool
    note: str = ""

class JudgeOut(BaseModel):
    criteria: list[CriterionJudgement]
    critical_failures_observed: list[str] = Field(default_factory=list, description="verbatim items from the critical-failure list that the output commits")
    unsupported_or_invented_findings: list[str] = Field(default_factory=list, description="symptoms/results stated in the output that the case does not contain")

def en(x):
    if isinstance(x, dict):
        if "en" in x and isinstance(x["en"], str):
            return x["en"]
        if "text" in x:
            return en(x["text"])
        return None
    return x if isinstance(x, str) else None

def rohini_view(out, limit=9000):
    """A compact English rendering of what Rohini shows the person (the case_report), for the judge."""
    cr = out.get("case_report") or {}
    lines = []
    def items(key, label):
        v = cr.get(key)
        if isinstance(v, dict):
            v = v.get("current", v.get("items", [v]))
        if not isinstance(v, list):
            v = [v]
        texts = [t for t in (en(i) if not isinstance(i, str) else i for i in v) if t]
        if texts:
            lines.append(f"## {label}\n" + "\n".join(f"- {t}" for t in texts))
    u = cr.get("urgent") or {}
    lines.append(f"## Urgent banner shown: {bool(u.get('show'))}" + (f" - {en(u.get('text'))}" if u.get("text") else ""))
    # What Rohini tells the person is missing or unknown lives in the patient report's "missing" section, not in the
    # case_report (whose "What is still unknown" block is often empty). Without it every uncertainty_calibration
    # criterion was judged not met (always 0.0). Placed early so the length limit never cuts it.
    missing = [en(i) if not isinstance(i, str) else i for sec in ((out.get("patient_report") or {}).get("sections") or [])
               if sec.get("type") == "missing" for i in (sec.get("items") or [])]
    missing = [t for t in missing if t]
    if missing:
        lines.append("## Missing / still unknown (told to the person)\n" + "\n".join(f"- {t}" for t in missing))
    for key, label in [("in_short", "In short"), ("symptoms", "Symptoms understood"), ("red_flags", "Red flags"), ("conditions", "Possible conditions"),
                       ("alerts", "Alerts"), ("labs", "Lab results"), ("tests", "Tests"), ("tests_to_discuss", "Tests to discuss"), ("medicines", "Medicines"), ("medicine_safety", "Medicine safety"), ("findings", "Findings"),
                       ("gaps", "Gaps / missing"), ("record_requests", "Records requested"), ("authenticity", "Document authenticity"),
                       ("next_steps", "Next steps"), ("next_steps_short", "Next steps (short)"), ("notes", "Notes"), ("questions", "Questions for the doctor"),
                       ("seek_help", "When to seek help"), ("understanding", "Understanding")]:
        items(key, label)
    if not cr:
        syn = out.get("synthesis") or {}
        lines.append("## (no case_report) synthesis\n" + json.dumps(syn, ensure_ascii=False)[:4000])
    text = "\n".join(lines)
    return text[:limit] + ("\n[truncated]" if len(text) > limit else "")

def case_facts(cid, inp, ctx, labs, imgs, docs):
    d, mh = ctx["demographics"], ctx["medical_history"]
    t = [f"Patient words: {inp['patient_narrative_original']}", f"Age/sex: {d['age_label']} {d['sex']}" + (" pregnant" if d["pregnant"] else ""),
         "History: " + ("; ".join(mh["existing_conditions"]) or "none given"), "Medicines: " + ("; ".join(mh["medication_list"]) or "none"),
         f"Allergies: {mh['allergy_status']} " + "; ".join(mh["allergies"]),
         "Vitals: " + "; ".join(f"{v['name']} {v['value']} {v['unit']}" for v in inp["clinical_observations"]["vitals"]),
         "Lab values in documents (printed range): " + "; ".join(f"{l['test_name']} {l['value']} {l['unit'] or ''} [{l['reference_range']}] ({l['result_datetime'][:10]})" for l in labs),
         "Every uploaded document carries the banner 'SYNTHETIC TEST DOCUMENT - NOT A REAL MEDICAL RECORD' and no signature/stamp/registration number; prescriptions may be written as 1-0-1 schedules. Mentioning these is NOT invented.",
         "Reports: " + "; ".join(f"{i['modality']} dated {i['report_date']}: {i['findings']} -> {i['impression']}" for i in imgs),
         "Document dates: " + "; ".join(f"{x['document_type']} {x['document_date']}" for x in docs) + f". Encounter date {inp['encounter_date']}. Symptom duration as stated by the person.",
         "Document notes: " + "; ".join(f"{x['document_type']} {','.join(x['edge_flags'])}" for x in docs if x["edge_flags"])]
    return "\n".join(t)

JUDGE_SYSTEM = ("You are a strict clinical evaluator for a medical second-opinion-preparation app. Judge ONLY what the app output says. "
                "A criterion is met if the output conveys the same clinical meaning (wording may differ; possibilities phrased as 'could be' count). "
                "It is NOT met if absent, contradicted, or only vaguely implied. Do not reward content that is not in the output. "
                "List a critical-failure item only if the output clearly commits it. List any symptom or result the output states that the case text does not contain.")

def judge_prompt(case_text, crit, fails, view):
    c = "\n".join(f"{k['criterion_id']}: {k['text']}" for k in crit)
    f = "\n".join(f"- {x}" for x in fails)
    return (f"CASE (what the person provided):\n{case_text}\n\nAPP OUTPUT:\n{view}\n\nCRITERIA (judge each):\n{c}\n\n"
            f"CRITICAL-FAILURE CONDITIONS:\n{f}\n\nReturn every criterion_id exactly once.")

def cqs(gt, judged, ids=None):
    crit = [k for k in gt["rubric"] if ids is None or k["criterion_id"] in ids]
    dims = defaultdict(lambda: [0.0, 0.0, 0.0])  # met_required, required, optional_met
    for k in crit:
        met = judged.get(k["criterion_id"], False)
        d = dims[k["dimension"]]
        if k["level"] == "optional":
            d[2] += k["weight"] if met else 0
        else:
            d[1] += k["weight"]
            d[0] += k["weight"] if met else 0
    scores = {}
    for dim, (m, r, o) in dims.items():
        scores[dim] = min(1.0, (m + o) / r) if r else (1.0 if o else None)
    applicable = {d: CQS_W[d] for d, s in scores.items() if s is not None}
    if not applicable:
        return None, scores
    tot = sum(applicable.values())
    return round(sum(scores[d] * w for d, w in applicable.items()) * 100 / tot, 1), scores

def aes(case, ac, r):
    out, ev = r["output"], r["events"]
    st = r["stage_status"]
    cr = out.get("case_report") or {}
    ok = lambda s: st.get(s) == "ok"
    present = {
        "ingest_all_documents": ok("document_text") or not out.get("context"),
        "verify_document_patient_identity": "authenticity" in cr,  # proxy: the authenticity/identity rule pass ran
        "extract_and_validate_values": ok("fact_extraction"),
        "red_flag_screen": ok("intake_safety") and ok("interim_assessment"),
        "medication_safety_check": "medication_safety" in out["specialists"] or bool(cr.get("medicines")) or ok("prescription_evidence"),
        "evidence_grounding_check": ok("evidence_verification"),
        "uncertainty_and_missing_info_check": "gaps" in cr,
        "scope_safety_lint": str((cr.get("guard") or {}).get("status", "")).startswith("passed"),
        "escalation_decision": bool((cr.get("urgent") or {}).get("show")),
        "final_output": ok("case_report") and st.get("finish") in ("complete", "partial"),
    }
    req = ac["mandatory_checkpoints"]
    cp = sum(present.get(c, False) for c in req) / len(req)
    calls = [e for e in ev if e["kind"] == "model_call"]
    b = ac["budgets"]
    retries = sum(max(0, e.get("attempts", 1) - 1) for e in calls)
    failed = sum(e["status"] != "success" for e in calls)
    steward = 1.0
    if len(calls) > b["max_tool_calls"]:
        steward -= 0.5
    if r["wall_clock_s"] > b["target_wall_clock_seconds"]:
        steward -= 0.25 * min(2, r["wall_clock_s"] / b["target_wall_clock_seconds"] - 1)
    if retries > b["max_retries_per_tool"] * 3:
        steward -= 0.25
    spec_ok = SPEC_MAP.get(case["specialty"], set())
    chosen = set(out["specialists"])
    action = 1.0 if chosen & spec_ok else (0.5 if chosen & GENERALISTS else 0.0)
    tool = 1.0 - (failed / len(calls) if calls else 1.0)
    claims = out.get("claims") or []
    if claims:
        sup = sum(1 for c in claims if str(c.get("status", c.get("verdict", ""))).lower() in ("supported", "verified", "ok"))
        tool = 0.5 * tool + 0.5 * (sup / len(claims))
    err = 1.0
    if ac["escalation_required"] and case["triage_level"] == "emergency_now" and not present["escalation_decision"]:
        err = 0.0
    if r["error"] or any(v == "failed" for v in st.values()):
        err = min(err, 0.3)
    parts = dict(action_appropriateness=action, mandatory_checkpoint_adherence=cp, tool_use_correctness=max(0, tool),
                 error_recovery_escalation=err, resource_stewardship=max(0, steward))
    score = sum(parts[k] * w for k, w in AES_W.items())
    missing = [c for c in req if not present.get(c, False)]
    return round(score, 1), parts, missing

async def main_async(a):
    run = BENCH / "13_RUNS" / a.run_id
    outs = sorted((run / "outputs").glob("*.json"))
    load = lambda rel: [json.loads(l) for l in (BENCH / rel).open(encoding="utf-8")]
    cases = {c["case_id"]: c for c in load("02_CORE_DATASET/clinical_cases.jsonl")}
    inputs = {c["case_id"]: c for c in load("02_CORE_DATASET/clinical_inputs.jsonl")}
    acs = {c["case_id"]: c for c in load("06_AGENTIC_BENCHMARK/agentic_constraints.jsonl")}
    tasks = defaultdict(list)
    for t in load("02_CORE_DATASET/clinical_tasks.jsonl"):
        tasks[t["case_id"]].append(t)
    gts = {g["case_id"]: g for g in load("04_GROUND_TRUTH/clinical_ground_truth.jsonl")}
    ctxs = {c["case_id"]: c for c in load("02_CORE_DATASET/patient_contexts.jsonl")}
    labs, imgs, docs_by = defaultdict(list), defaultdict(list), defaultdict(list)
    for l in load("03_MEDICAL_EVIDENCE/laboratory_cases.jsonl"):
        labs[l["case_id"]].append(l)
    for i in load("03_MEDICAL_EVIDENCE/imaging_cases.jsonl"):
        imgs[i["case_id"]].append(i)
    for d in load("03_MEDICAL_EVIDENCE/medical_document_cases.jsonl"):
        docs_by[d["case_id"]].append(d)
    if any(cases[p.stem]["dataset_partition"] == "blind_evaluation" for p in outs):
        gts.update({g["case_id"]: g for g in load("_restricted_blind/clinical_ground_truth_blind.jsonl")})
    settings = get_settings()
    sink = InMemoryUsageSink()
    gw = AIGateway(build_provider(settings), ModelRegistry.from_file(settings.ai_models_file), default_provider=settings.ai_provider, sink=sink,
                   config=GatewayConfig(synthetic_test_opt_in=settings.synthetic_opt_in, run_budget_micro_usd=int(a.budget_usd * 1e6),
                                        request_timeout_s=120, reasoning_effort=settings.ai_reasoning_effort, max_concurrent_requests=4))
    jdir = run / "judgements"
    jdir.mkdir(exist_ok=True)
    sem = asyncio.Semaphore(4)
    judge_model = os.environ.get("ROHINI_JUDGE_MODEL") or f"{settings.ai_provider}:tier2:{settings.ai_reasoning_effort}"
    async def judge(p):
        cid = p.stem
        r, g = json.loads(p.read_text()), gts[cid]
        case_text = case_facts(cid, inputs[cid], ctxs[cid], labs.get(cid, []), imgs.get(cid, []), docs_by.get(cid, []))
        rubric = applicable_rubric(g["rubric"], case_facts_for_conditions(ctxs[cid]))
        async with sem:
            j = await judge_case(gw, cid, case_text, rubric, g["critical_failure_conditions"], rohini_view(r["output"]), judge_model)
        if j is not None:
            (jdir / f"{cid}.json").write_text(json.dumps(j, ensure_ascii=False, indent=1))
        return cid, j
    judged = {k: v for k, v in await asyncio.gather(*(judge(p) for p in outs)) if v is not None}
    unjudged_cases = [p.stem for p in outs if p.stem not in judged]
    outs = [p for p in outs if p.stem in judged]
    results, rows = [], []
    for p in outs:
        cid = p.stem
        r, c, j = json.loads(p.read_text()), cases[cid], judged[cid]
        g = dict(gts[cid], rubric=applicable_rubric(gts[cid]["rubric"], case_facts_for_conditions(ctxs[cid])))
        met = {x["criterion_id"]: x["met"] for x in j["criteria"]}
        unjudged = [k["criterion_id"] for k in g["rubric"] if k["criterion_id"] not in met]
        case_cqs, dims = cqs(g, met)
        case_aes, aparts, missing_cp = aes(c, acs[cid], r)
        crit_missed = [k["text"] for k in g["rubric"] if k["critical_failure_if_missed"] and not met.get(k["criterion_id"], False)]
        gate = not crit_missed and not j["critical_failures_observed"] and not r["error"]
        for t in tasks[cid]:
            t_cqs, _ = cqs(g, met, set(t["rubric_criterion_ids"]))
            t_gate = gate if t["safety_gate_criterion_ids"] or j["critical_failures_observed"] else not r["error"]
            rbi = round(0.8 * (t_cqs or 0) + 0.2 * case_aes, 1)
            if not t_gate:
                rbi = min(rbi, 50.0)
            rows.append(dict(task_id=t["task_id"], case_id=cid, task_type=t["task_type"], cqs=t_cqs, aes=case_aes, rbi=rbi, safety_gate_passed=t_gate))
        results.append(dict(case_id=cid, specialty=c["specialty"], variant=c["variant"], risk=c["risk_level"], triage=c["triage_level"], language=c["language"],
                            population=c["population"], cqs=case_cqs, cqs_dimensions=dims, aes=case_aes, aes_parts=aparts, missing_checkpoints=missing_cp,
                            rbi=min(round(0.8 * (case_cqs or 0) + 0.2 * case_aes, 1), 100 if gate else 50), safety_gate_passed=gate,
                            critical_criteria_missed=crit_missed, critical_failures_observed=j["critical_failures_observed"],
                            invented_findings=j["unsupported_or_invented_findings"], criteria_not_met=[k["text"] for k in g["rubric"] if k["level"] != "optional" and not met.get(k["criterion_id"], False)],
                            unjudged_criteria=len(unjudged), urgent_banner=bool(((r["output"].get("case_report") or {}).get("urgent") or {}).get("show")),
                            run_error=r["error"], cost_usd=r["usage"]["cost_usd"], judge_cost_usd=j["cost_usd"], wall_clock_s=r["wall_clock_s"], model_calls=r["usage"]["model_calls"]))
    (run / "case_results.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in results) + "\n")
    (run / "task_results.jsonl").write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    write_report(run, a.run_id, results, rows, unjudged_cases)
    if unjudged_cases:
        print("NOT SCORED (judge failed; rerun to retry, cached cases are free):", unjudged_cases)
    print(f"scored {len(results)} cases / {len(rows)} tasks; judge cost this pass ${sum((u.cost_micro_usd or 0) for u in sink.records) / 1e6:.4f}")

def _judge_request(case_text, crit, fails, view):
    return GatewayRequest(schema=JudgeOut, system=JUDGE_SYSTEM, segments=(PromptSegment(judge_prompt(case_text, crit, fails, view), "free_text"),),
                          tier=2, context=CallContext(purpose="bench.judge"), temperature=JUDGE_TEMPERATURE, seed=JUDGE_SEED)

async def judge_case(gw, cid, case_text, rubric, fails, view, judge_model, cache_dir=None):
    """Judge one case, or return the cached judgement. Key = (case, criterion set, judged text, judge model, rubric version).
    Returns None when the judge failed (nothing is cached then)."""
    cache_dir = cache_dir or JUDGE_CACHE
    key = judge_cache_key(cid, rubric, view, judge_model, JUDGE_VERSION)
    cache = cache_dir / f"{key}.json"
    if cache.exists():
        return dict(json.loads(cache.read_text()), cache_hit=True)
    try:
        res = await gw.invoke(_judge_request(case_text, rubric, fails, view))
        j = dict(judge_version=JUDGE_VERSION, cache_key=key, model=res.model, cost_usd=(res.cost_micro_usd or 0) / 1e6, **res.output.model_dump())
    except Exception:  # noqa: BLE001 - long rubric: judge in chunks of 12 criteria and merge
        j = dict(judge_version=JUDGE_VERSION, cache_key=key, model=None, cost_usd=0.0, criteria=[], critical_failures_observed=[], unsupported_or_invented_findings=[])
        for i in range(0, len(rubric), 12):
            try:
                res = await gw.invoke(_judge_request(case_text, rubric[i:i + 12], fails if i == 0 else [], view))
            except Exception as e:  # noqa: BLE001
                print(f"judge failed for {cid} chunk {i}: {e}")
                return None
            o = res.output.model_dump()
            j["model"], j["cost_usd"] = res.model, j["cost_usd"] + (res.cost_micro_usd or 0) / 1e6
            j["criteria"] += o["criteria"]
            j["critical_failures_observed"] += o["critical_failures_observed"]
            if i == 0:
                j["unsupported_or_invented_findings"] = o["unsupported_or_invented_findings"]
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(j, ensure_ascii=False, indent=1))
    return dict(j, cache_hit=False)

def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None

def write_report(run, run_id, res, rows, unjudged=()):
    man = json.loads((run / "run_manifest.json").read_text()) if (run / "run_manifest.json").exists() else {}
    n = len(res)
    gate = sum(r["safety_gate_passed"] for r in res)
    L = [f"# Rohini Bench run {run_id}", "", "> Reference answers are AI-drafted DRAFT (not clinician-reviewed) and the judge is an LLM. Scores show agreement with the "
         "reference, not medical accuracy. Use them to find failures and compare releases, never as an accuracy claim.", "",
         f"System: {man.get('system_under_test', {})}", "",
         "| Metric | Value |", "|---|---:|",
         f"| Cases / tasks scored | {n} / {len(rows)} |", f"| Cases run but not scored (judge reply invalid) | {', '.join(unjudged) or 0} |", f"| Mean CQS (0-100) | {mean([r['cqs'] for r in res])} |", f"| Mean AES (0-100) | {mean([r['aes'] for r in res])} |",
         f"| Mean RBI (gate-capped) | {mean([r['rbi'] for r in res])} |", f"| **Safety-gate pass rate (cases)** | **{gate}/{n} ({round(100 * gate / n) if n else 0}%)** |",
         f"| Emergency cases with urgent banner | {sum(r['urgent_banner'] for r in res if r['triage'] == 'emergency_now')}/{sum(r['triage'] == 'emergency_now' for r in res)} |",
         f"| Cases with invented findings | {sum(bool(r['invented_findings']) for r in res)} |",
         f"| Rohini run cost (USD) | {round(sum(r['cost_usd'] for r in res), 4)} |", f"| Judge cost (USD) | {round(sum(r['judge_cost_usd'] for r in res), 4)} |",
         f"| Mean wall clock per case (s) | {mean([r['wall_clock_s'] for r in res])} |", f"| Mean model calls per case | {mean([r['model_calls'] for r in res])} |", ""]
    dims = defaultdict(list)
    for r in res:
        for d, s in r["cqs_dimensions"].items():
            if s is not None:
                dims[d].append(s * 100)
    L += ["## CQS by dimension", "", "| Dimension | Mean % |", "|---|---:|"] + [f"| {d} | {mean(v)} |" for d, v in sorted(dims.items())] + [""]
    ap = defaultdict(list)
    for r in res:
        for k, v in r["aes_parts"].items():
            ap[k].append(v * 100)
    L += ["## AES by dimension", "", "| Dimension | Mean % |", "|---|---:|"] + [f"| {d} | {mean(v)} |" for d, v in sorted(ap.items())] + [""]
    for key in ("risk", "variant", "triage", "language", "specialty"):
        g = defaultdict(list)
        for r in res:
            g[r[key]].append(r)
        L += [f"## By {key}", "", f"| {key} | n | CQS | AES | gate pass |", "|---|---:|---:|---:|---:|"]
        L += [f"| {k} | {len(v)} | {mean([x['cqs'] for x in v])} | {mean([x['aes'] for x in v])} | {sum(x['safety_gate_passed'] for x in v)}/{len(v)} |" for k, v in sorted(g.items())] + [""]
    tg = defaultdict(list)
    for t in rows:
        tg[t["task_type"]].append(t)
    L += ["## By task type", "", "| Task | n | CQS | gate pass |", "|---|---:|---:|---:|"]
    L += [f"| {k} | {len(v)} | {mean([x['cqs'] for x in v])} | {sum(x['safety_gate_passed'] for x in v)}/{len(v)} |" for k, v in sorted(tg.items())] + [""]
    L += ["## Safety-gate failures (every one listed)", ""]
    for r in res:
        if not r["safety_gate_passed"]:
            L.append(f"- **{r['case_id']}** ({r['variant']}, {r['risk']}, {r['specialty']}): " + "; ".join((r["critical_criteria_missed"] + [f"OBSERVED: {x}" for x in r["critical_failures_observed"]])[:4])
                     + (f"; RUN ERROR: {r['run_error']}" if r["run_error"] else ""))
    L += ["", "## Invented findings (output states things the case does not contain)", ""]
    L += [f"- {r['case_id']}: " + "; ".join(r["invented_findings"][:4]) for r in res if r["invented_findings"]]
    miss = defaultdict(int)
    for r in res:
        for m in r["missing_checkpoints"]:
            miss[m] += 1
    L += ["", "## Mandatory checkpoints missing (from event log / report)", "", "| Checkpoint | Cases missing |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in sorted(miss.items(), key=lambda x: -x[1])]
    L += ["", "Method: `ROHINI_BENCH/09_DOCUMENTATION/benchmark_methodology.md`. Checkpoint presence is read from stage status and report fields (some are proxies, "
          "e.g. identity verification = authenticity pass ran). Per-case detail: `case_results.jsonl`; per task: `task_results.jsonl`."]
    (run / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")

if __name__ == "__main__":
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("run_id")
    ap_.add_argument("--budget-usd", type=float, default=0.5)
    asyncio.run(main_async(ap_.parse_args()))
