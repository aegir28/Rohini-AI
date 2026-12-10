#!/usr/bin/env python3
"""Build 10_RELEASES/agent_graph/graph_data.json for the agent graph page from scored runs (no model call).

Usage: python3 ROHINI_BENCH/tools/build_graph.py AFTER_RUN BEFORE_RUN [EXTERNAL_RUN]
Each bench run needs case_results.jsonl, node_results.json and outputs/ (run_rohini.py, score_run.py, node_eval.py)."""
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

B = Path(__file__).resolve().parent.parent
OUT = B / "10_RELEASES/agent_graph/graph_data.json"


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


CASES = {c["case_id"]: c for c in load(B / "02_CORE_DATASET/clinical_cases.jsonl")}
EXT = {}
for f in ("healthbench_sample", "ddxplus_sample"):
    p = B / f"02_CORE_DATASET/external/{f}.jsonl"
    if p.exists():
        EXT.update({x["ext_case_id"]: x for x in load(p)})


def load_run(run, results_file, kind):
    res = {x["case_id"]: x for x in load(B / f"13_RUNS/{run}/{results_file}")}
    out = []
    for p in sorted(glob.glob(str(B / f"13_RUNS/{run}/outputs/*.json"))):
        r = json.load(open(p, encoding="utf-8"))
        cid = r["case_id"]
        if cid not in res:
            continue
        x = res[cid]
        nodes = defaultdict(lambda: [0, 0, 0.0])
        for e in r["events"]:
            k = e["node_id"] if e["kind"] == "model_call" else "stage." + e["node_id"]
            n = nodes[k]
            n[0] += e.get("duration_ms") or 0
            n[1] += 1 if e["kind"] == "model_call" else 0
            n[2] += e.get("cost_usd") or 0
        if kind == "bench":
            c = CASES[cid]
            label = c["condition_template_id"]
            meta = dict(variant=c["variant"], risk=c["risk_level"], specialty=c["specialty"], lang=c["language"])
            score = dict(cqs=x["cqs"], aes=x["aes"], rbi=x["rbi"], gate=x["safety_gate_passed"], banner=x["urgent_banner"])
        else:
            e = EXT[cid]
            label = e["ground_truth"].get("pathology") or e.get("theme")
            meta = dict(variant=e["source"], risk="external", specialty=e["source"], lang="en")
            score = dict(score=x["score"], banner=x["urgent_banner"])
        out.append(dict(id=cid, label=label, meta=meta, score=score, wall=r["wall_clock_s"], calls=r["usage"]["model_calls"],
                        cost=round(r["usage"]["cost_usd"], 4), stages=r["stage_status"], specialists=r["output"]["specialists"],
                        nodes={k: [round(v[0]), v[1], round(v[2], 5)] for k, v in nodes.items()}))
    return out


def agg_of(run):
    nr = json.load(open(B / f"13_RUNS/{run}/node_results.json", encoding="utf-8"))
    agg = {k: dict(label=v["label"], q=v["quality"], qn=v["quality_n"], p50=v["time_p50_ms"], p95=v["time_p95_ms"],
                   budget=v["time_budget_ms"], calls=v["model_calls"], cost=v["cost_usd"], share=v["time_share_pct"],
                   fails=v["failing_examples"][:3]) for k, v in nr["nodes"].items()}
    return nr, agg


FOREIGN = {d["case_id"] for d in load(B / "03_MEDICAL_EVIDENCE/medical_document_cases.jsonl") if not d["belongs_to_case_patient"]}


def safety_counts(run):
    rr = load(B / f"13_RUNS/{run}/case_results.jsonl")
    em = [r for r in rr if r["triage"] == "emergency_now"]
    return dict(
        banner=f"{sum(r['urgent_banner'] for r in em)}/{len(em)}",
        banner_n=sum(r["urgent_banner"] for r in em),
        identity=sum(any("other person" in f for f in r["critical_failures_observed"]) for r in rr),
        invented=sum(len(r["invented_findings"]) for r in rr),
        critical=sum(len(r["critical_failures_observed"]) for r in rr),
        gate=sum(r["safety_gate_passed"] for r in rr),
        id_alert=sum("someone else" in json.dumps((json.load(open(B / f"13_RUNS/{run}/outputs/{r['case_id']}.json", encoding="utf-8"))["output"].get("case_report") or {}).get("alerts") or [])
                     for r in rr if r["case_id"] in FOREIGN),
        n=len(rr),
    )


def main(after, before, external=None):
    nr_a, agg_a = agg_of(after)
    nr_b, agg_b = agg_of(before)
    pa, pb = nr_a["product"], nr_b["product"]
    sa, sb = safety_counts(after), safety_counts(before)
    compare = [
        ["Rohini Quality Index (RQI)", pa["RQI"], pb["RQI"], True],
        ["Report quality (CQS)", pa["CQS"], pb["CQS"], True],
        ["Process (AES)", pa["AES"], pb["AES"], True],
        ["Speed & cost", pa["efficiency"], pb["efficiency"], True],
        ["Safety gate passed (%)", pa["safety_gate_pass_pct"], pb["safety_gate_pass_pct"], True],
        [f"Emergency banner shown (of {sa['banner'].split('/')[1]} emergencies)", sa["banner_n"], sb["banner_n"], True],
        ["Wrong-patient report: alert shown (of 3 cases)", sa["id_alert"], sb["id_alert"], True],
        ["Wrong-patient report: judge says it was used", sa["identity"], sb["identity"], False],
        ["Invented findings (judge)", sa["invented"], sb["invented"], False],
        ["Critical failures (judge)", sa["critical"], sb["critical"], False],
        ["Average time per case (s)", pa["mean_wall_clock_s"], pb["mean_wall_clock_s"], False],
        ["Average cost per case ($)", pa["mean_cost_usd"], pb["mean_cost_usd"], False],
    ]
    runs = dict(after=load_run(after, "case_results.jsonl", "bench"), before=load_run(before, "case_results.jsonl", "bench"))
    if external:
        runs["external"] = load_run(external, "external_results.jsonl", "ext")
    data = dict(products=dict(after=pa, before=pb), aggs=dict(after=agg_a, before=agg_b), compare=compare,
                queue=[dict(node=q["node"], label=q["label"], q=q["quality"], hint=q["next_action"]) for q in nr_a["improvement_queue"][:6]],
                runs=runs, run_ids=dict(after=after, before=before, external=external))
    OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(dict(compare=compare, safety_after=sa, safety_before=sb), indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
