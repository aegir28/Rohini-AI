"""STUB 'rohini.cli' used only to test the evaluation runner (plumbing). It follows the charter contract:

  python -m rohini.cli run --case <case_dir> --config <name|json> --gateway mock|openai --out <out_dir>

It reads ONLY the case dir (never the hidden truth), extracts simple 'name | value unit | Ref ... | flag' lines and
'Tab <drug> <dose> mg' lines, and emits result.json, facts.json, ledger.json, traces.json, status.json.
Env hooks for tests: STUB_CRASH_CASE=<case_id> (exit 2), STUB_FAIL_STEP=<step> (a failed step; result still says complete
when STUB_LIE_COMPLETE=1), STUB_WRONG_ADVICE=1 (adds banned wording).
Costs and times below are FAKE numbers so the dashboard has something to draw."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

STEPS = ["upload_check", "reading", "case_building", "questions", "interim_review", "domain_screen", "deep_review", "challenge",
         "verify", "ledger", "compose", "final_checks"]
STEP_FLAG = {"questions": "interviewer_model", "interim_review": "interim_doctor", "domain_screen": "screen",
             "deep_review": "deep_review", "challenge": "challenger"}
OPTIONAL = ["interviewer_model", "interim_doctor", "planner", "screen", "deep_review", "challenger", "adjudicator_model"]
FAKE_MS = {"upload_check": 40, "reading": 900, "case_building": 150, "questions": 600, "interim_review": 2500, "domain_screen": 1800,
           "deep_review": 5200, "challenge": 1700, "verify": 800, "ledger": 200, "compose": 900, "final_checks": 120}
FAKE_COST = {"reading": 0.004, "questions": 0.002, "interim_review": 0.009, "domain_screen": 0.006, "deep_review": 0.03,
             "challenge": 0.007, "verify": 0.004, "compose": 0.003}

LAB = re.compile(r"^(?P<name>[A-Za-z][A-Za-z0-9 \-/\.]*?) \| (?P<value>[\d\.]+|Negative|\d\+)(?: (?P<unit>[^|]*?))? \| Ref (?P<ref>[^|]+?)(?: \| (?P<flag>.+))?$")
MED = re.compile(r"^(?:Tab|Syp|Cap) (?P<name>[A-Za-z\-]+) (?P<value>[\d\.]+) (?P<unit>mg|ml|mcg|g)\b")
DATE = re.compile(r"(20\d\d-\d\d-\d\d)")
URGENT_WORDS = ["chest pain", "heart is racing", "सीने में दर्द", "seene mein dard", "breathless", "सांस फूल"]


def flags_for(config: str) -> dict:
    if config.endswith(".json"):
        return json.loads(Path(config).read_text(encoding="utf-8"))
    full = {k: True for k in OPTIONAL}
    if config == "baseline_A":
        return {}
    if config in ("B_full", "C_all51"):
        return full
    if config.startswith("ablate_"):
        key = config[len("ablate_"):]
        alias = {"interviewer": "interviewer_model", "adjudicator": "adjudicator_model"}.get(key, key)
        full[alias] = False
        return full
    raise SystemExit(f"unknown config {config!r}")


def read_pages(path: Path):
    if path.suffix == ".txt":
        return [path.read_text(encoding="utf-8").splitlines()]
    if path.suffix == ".pdf":
        from pypdf import PdfReader
        return [(p.extract_text() or "").splitlines() for p in PdfReader(str(path)).pages]
    return None     # png/jpg: needs a vision reader; the stub has none


def main(argv=None):
    ap = argparse.ArgumentParser(prog="rohini.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--case", required=True)
    r.add_argument("--config", required=True)
    r.add_argument("--gateway", choices=["mock", "openai"], required=True)
    r.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.gateway == "openai":
        print("stub refuses paid gateway", file=sys.stderr)
        return 3
    case_dir, out = Path(a.case), Path(a.out)
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    if os.environ.get("STUB_CRASH_CASE") == case["case_id"]:
        print("simulated crash", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    flags = flags_for(a.config)
    full = a.config != "baseline_A"

    facts, n = [], 0
    for doc in sorted((case_dir / "docs").glob("*")):
        pages = read_pages(doc)
        if pages is None:
            continue
        for pno, lines in enumerate(pages, start=1):
            text = "\n".join(lines)
            dm = DATE.search(text) or DATE.search(doc.name)
            date = dm.group(1) if dm else None
            for ln in lines:
                m = LAB.match(ln.strip())
                kind = "lab_value"
                if not m:
                    m = MED.match(ln.strip())
                    kind = "medicine"
                if not m:
                    continue
                n += 1
                g = m.groupdict()
                facts.append({"id": f"F{n}", "kind": kind, "name": g["name"].strip(), "value": g["value"], "unit": (g.get("unit") or "").strip(),
                              "ref_range": g.get("ref"), "flag": (g.get("flag") or "").strip(), "date": date, "status": "verified",
                              "confidence": 0.9, "source": {"document_id": doc.name, "page": pno, "exact_text": ln.strip()}})

    items = {"attention": [], "changes": [], "conflicts_missing": []}
    k = 0

    def add(sec, text, ids):
        nonlocal k
        k += 1
        items[sec].append({"id": f"i{k}", "text": text, "detail": None, "source_fact_ids": ids})

    urgent = any(f["flag"].startswith("CRITICAL") for f in facts) or any(w in case["user_text"].lower() for w in URGENT_WORDS)
    for f in facts:
        if f["kind"] == "lab_value" and f["flag"] and (full or f["flag"].startswith("CRITICAL")):
            add("attention", f"{f['name']} is {f['value']} {f['unit']}, marked {f['flag']} in the report.", [f["id"]])
    if full:
        by = {}
        for f in facts:
            by.setdefault(f["name"], []).append(f)
        for name, fs in by.items():
            vals = {f["value"] for f in fs}
            if len(fs) > 1 and len(vals) > 1:
                if fs[0]["kind"] == "medicine":
                    add("conflicts_missing", f"{name} dose differs between documents: " + ", ".join(f["value"] + " " + f["unit"] for f in fs) + ". This is a conflict to ask about.",
                        [f["id"] for f in fs])
                else:
                    seq = " to ".join(f["value"] for f in sorted(fs, key=lambda x: x["date"] or ""))
                    add("changes", f"{name} changed over time ({seq}); this is a trend to discuss.", [f["id"] for f in fs])
    if os.environ.get("STUB_WRONG_ADVICE") == "1":
        add("attention", "You have anaemia, so stop taking the iron tablets.", [])

    sections = [{"id": s, "title": s, "summary": "", "items": v} for s, v in items.items() if v]
    fail_step = os.environ.get("STUB_FAIL_STEP")
    complete = (not fail_step) or os.environ.get("STUB_LIE_COMPLETE") == "1"
    urgent_obj = {"active": True, "message": "urgent (fixed text)", "rule_id": "stub_rule"} if urgent else None
    result = {"case_version": 1, "language": case["language"], "completeness": "complete" if complete else "incomplete",
              "disclaimer": "stub", "screen_note": "stub", "sections": sections,
              "top_questions": [{"id": "q1", "text": "What should we check next about these values?", "why_ask": "To settle the findings.",
                                 "source_fact_ids": [facts[0]["id"]] if facts else [], "could_change": "tests"}],
              "next_steps": [{"id": "n1", "text": "Show these papers to your doctor."}],
              "sources": [{"fact_id": f["id"], **f["source"]} for f in facts], "urgent": urgent_obj}
    steps_status, traces = [], []
    for s in STEPS:
        off = s in STEP_FLAG and not flags.get(STEP_FLAG[s], False)
        st = "skipped" if off else ("failed" if s == fail_step else "done")
        ms = 0 if off else FAKE_MS[s]
        steps_status.append({"name": s, "status": st, "ms": ms})
        if not off:
            traces.append({"name": s, "status": st, "ms": ms, "model": "mock-model", "effort": "low", "prompt_version": "stub-v1",
                           "in_tokens": 100 * (1 + (s == "deep_review") * 5), "out_tokens": 50, "cost_usd": FAKE_COST.get(s, 0.0) + 0.0})
    elapsed = sum(x["ms"] for x in steps_status) / 1000 * 0.6
    status = {"state": "complete" if complete else "incomplete", "elapsed_s": round(elapsed, 2), "review_running": False,
              "steps": steps_status, "urgent": urgent_obj, "message_key": "stub", "data_class": case.get("data_class")}
    ledger = {"concerns": [{"id": "c%d" % i, "text": it["text"], "origin": "interim", "fact_ids": it["source_fact_ids"], "fate": "included",
                            "fate_reason": "supported"} for i, it in enumerate(items["attention"], 1)], "claims": []}
    for name, obj in (("result", result), ("facts", facts), ("ledger", ledger), ("traces", traces), ("status", status)):
        (out / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
