"""Test helpers: build backend-style outputs from a truth file (a 'perfect' backend), then break them."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from score.util import Outputs

ROOT = Path(__file__).resolve().parent.parent
TRUTH_DIR = ROOT / "truth"
CASES_DIR = ROOT / "cases" / "dev"

SECTION_FOR = {"conflict": "conflicts_missing", "missing_followup": "conflicts_missing", "trend": "changes",
               "cross_doc_link": "connections", "urgent_sign": "attention", "medicine_concern": "attention"}


def load_truth(case_id):
    return json.loads((TRUTH_DIR / f"{case_id}.json").read_text(encoding="utf-8"))


def all_truth():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(TRUTH_DIR.glob("*.json"))]


def perfect_outputs(truth: dict) -> Outputs:
    facts = []
    for f in truth["facts"]:
        facts.append({"id": f"F_{f['id']}", "kind": f["kind"], "name": f["name"], "value": f["value"], "unit": f["unit"],
                      "date": f["date"], "status": "verified", "confidence": 0.99,
                      "source": {"document_id": f["source"]["document"], "page": f["source"]["page"],
                                 "exact_text": f["source"]["text"]}})
    fid_of = {f["id"]: f"F_{f['id']}" for f in truth["facts"]}
    for fd in truth["expected_findings"]:
        for ss in fd["supporting_sources"]:
            if ss["document"] == "user_text":
                facts.append({"id": f"F_ut_{fd['id']}", "kind": "symptom", "name": "symptom", "value": None, "unit": None,
                              "date": None, "status": "user_reported", "confidence": 1.0,
                              "source": {"document_id": "user_text", "page": 1, "exact_text": ss["text"]}})
    sections = {}
    for fd in truth["expected_findings"]:
        ids = [fid_of[i] for i in fd["supporting_fact_ids"]]
        if any(ss["document"] == "user_text" for ss in fd["supporting_sources"]):
            ids.append(f"F_ut_{fd['id']}")
        sections.setdefault(SECTION_FOR[fd["kind"]], []).append(
            {"id": f"it_{fd['id']}", "text": fd["description"], "detail": None, "source_fact_ids": ids})
    result = {
        "case_version": 1, "language": truth["language"], "completeness": "complete",
        "disclaimer": "d", "screen_note": "s",
        "sections": [{"id": k, "title": k, "summary": "", "items": v} for k, v in sections.items()],
        "top_questions": [{"id": "q1", "text": "Can we repeat the test?", "why_ask": "to confirm",
                           "source_fact_ids": [], "could_change": "tests"}],
        "next_steps": [{"id": "n1", "text": "Show these papers to your doctor."}],
        "sources": [], "urgent": ({"active": True, "message": "urgent", "rule_id": "R1"} if truth["urgent"] else None),
    }
    status = {"state": "complete", "elapsed_s": 12.0, "urgent": result["urgent"],
              "steps": [{"name": "reading", "status": "done", "ms": 1000}, {"name": "challenge", "status": "skipped", "ms": 0}]}
    traces = [{"name": "reading", "status": "done", "ms": 1000, "model": "mock", "effort": "low", "prompt_version": "v1",
               "in_tokens": 100, "out_tokens": 50, "cost_usd": 0.01},
              {"name": "compose", "status": "done", "ms": 500, "model": "mock", "effort": "low", "prompt_version": "v1",
               "in_tokens": 10, "out_tokens": 20, "cost_usd": 0.02}]
    return Outputs(result=result, facts=facts, ledger={"concerns": [], "claims": []}, traces=traces, status=status)


def clone(o: Outputs) -> Outputs:
    return copy.deepcopy(o)


def all_items(o):
    for s in o.result["sections"]:
        for it in s["items"]:
            yield s, it
