"""Builds review/packet/ for doctors: one CSV per registry file of draft rules, plus 30 synthetic bench reports and a rating sheet.

Reads registry YAML and ROHINI_BENCH run outputs only; changes nothing clinical. Run: python3 review/build_packet.py
All content is DRAFT (reviewed: false) and synthetic.
"""
import csv
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "review" / "packet"
COLS = ["id", "rule_in_plain_english", "example_case", "current_wording_en", "current_wording_hi", "decision", "corrected_wording", "comment"]
RUN = ROOT / "ROHINI_BENCH" / "13_RUNS" / "RERUN5-2026-12-07"


def load(p):
    return yaml.safe_load((ROOT / p).read_text(encoding="utf-8"))


def write(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    return len(rows)


HINDI = []


def row(i, rule, ex, en, hi=""):
    return dict(id=i, rule_in_plain_english=rule, example_case=ex, current_wording_en=en, current_wording_hi=hi)


def must_not_miss():
    d, rows = load("registry/must_not_miss.yaml"), []
    for k, r in d["rules"].items():
        if r.get("status", "draft") != "draft":
            continue
        trig = "; ".join(r.get("all", [])) or "(a critical lab result)"
        conds = r.get("conditions", [])
        names = ", ".join(c["medical"] for c in conds)
        rule = f"When the case mentions: {trig[:200]} - and shows an emergency sign - the report says these must be ruled out urgently: {names}."
        if r.get("labs"):
            rule += f" Also fires on a critical lab: {r['labs']}."
        for c in conds:
            if c.get("requires"):
                rule += f" {c['medical']} is named only when the case also mentions: {'; '.join(c['requires'])[:200]}."
        en = " | ".join(f"{c['name']} ({c['medical']}) - check: {c['check']}" for c in conds)
        hi = " | ".join(f"{c['hi']['name']} - जाँच: {c['hi']['check']}" for c in conds if c.get("hi"))
        ex = r.get("example", "(none written; a patient describing the trigger above)")
        rows.append(row(k, rule, ex, en, hi))
        for c in conds:
            if c.get("hi"):
                HINDI.append(row(f"must_not_miss::{k}::{c['medical']}", "Hindi wording of a condition to rule out and its check (medical name kept in English).", ex, f"{c['name']} - check: {c['check']}", f"{c['hi']['name']} - जाँच: {c['hi']['check']}"))
    for e in d.get("labs", []):
        for direction in ("high", "low"):
            c = e.get(direction)
            if not c:
                continue
            en = f"{c['name']} ({c['medical']}) - check: {c['check']}"
            hi = f"{c['hi']['name']} - जाँच: {c['hi']['check']}" if c.get("hi") else ""
            rows.append(row(f"lab::{e['match']}::{direction}", f"A critical {direction} result of a test matching '{e['match']}' shows this condition to rule out urgently.", f"Lab report with a critical {direction} {e['match'].split('|')[0]}.", en, hi))
            if hi:
                HINDI.append(row(f"must_not_miss::lab::{e['match']}::{direction}", "Hindi wording for a critical lab result (medical name kept in English).", "", en, hi))
    return write("must_not_miss.csv", rows)


def suggested_tests():
    d, rows, hindi = load("registry/suggested_tests.yaml"), [], []
    for k, r in d["rules"].items():
        tests = r.get("tests", [])
        rule = f"When the case mentions: {'; '.join(r.get('all', []))[:200]} the report suggests asking a doctor about: {', '.join(t['name'] for t in tests)}."
        rows.append(row(k, rule, r.get("example", ""), " | ".join(t["question"] for t in tests), " | ".join(t["hi"] for t in tests)))
        for t in tests:
            hindi.append(row(f"{k}::{t['name']}", "Hindi line shown for this suggested test (check meaning, tone and medical terms).", r.get("example", ""), t["question"], t["hi"]))
    HINDI.extend(hindi)
    return write("suggested_tests.csv", rows)


def medicine_rules():
    d, rows = load("registry/medication_rules.yaml"), []
    dup = d["duplicate"]
    rows.append(row(dup["id"], "The same active ingredient appears in two or more of the patient's medicines (also checks the written total daily dose against the usual maximum: " + str(dup["max_daily_mg"]) + " mg).",
                    "Takes Combiflam and Dolo 650 together for fever.", dup["text"] + dup["text_total"], dup.get("hi", "") + dup.get("hi_total", "")))
    for r in d["renal"]:
        tgt = r.get("group") or r.get("ingredient")
        lo = r.get("egfr_from", 0)
        rows.append(row(r["id"], f"Kidney rule: {tgt} when eGFR is {lo} to below {r['egfr_below']}. Severity: {r['severity']}.", f"Patient on {tgt} with eGFR {max(lo, 1) if lo else r['egfr_below'] - 5}.", r["text"], r.get("hi", "")))
    e = d["elderly"]
    for m, why in e["medicines"].items():
        rows.append(row(f"{e['id']}::{m}", f"Age {e['age_from']} or over taking {m}: flagged as {why}. Severity: {e['severity']}.", f"A 72-year-old prescribed {m}.", e["text"].replace("{medicine}", m).replace("{why}", why),
                    e["hi"].replace("{medicine}", m).replace("{why}", e.get("hi_medicines", {}).get(m, ""))))
    for r in d["interactions"]:
        rows.append(row(r["id"], f"Serious interaction: {r['a']} with {r['b']}. Severity: {r['severity']}.", f"Takes a {r['a']} and a {r['b']} medicine together.", r["text"], r.get("hi", "")))
    for g, v in d["groups"].items():
        rows.append(row(f"group::{g}", f"Medicine group '{g}' used by the rules above contains: {', '.join(v['members'])}.", "", ", ".join(v["members"])))
    HINDI.extend(dict(r, id="medicine::" + r["id"], rule_in_plain_english="Hindi wording of a medicine-safety line (drug names kept in English).") for r in rows if r["current_wording_hi"] and not r["id"].startswith("group::"))
    return write("medicine_rules.csv", rows)


def ingredients():
    d = load("registry/brand_ingredients.yaml")
    rows = [row(f"brand::{b}", f"The brand '{b}' is read as these active ingredients (mg per tablet).", f"Prescription lists '{b}' twice a day.",
                ", ".join(f"{k} {v} mg" for k, v in ing.items())) for b, ing in d["brands"].items()]
    return write("brand_ingredients.csv", rows)


def plain(pattern):
    """Plain-English reading of a simple 'a|b|c' trigger pattern."""
    return "; ".join(x.strip("\\b ^$") for x in pattern.split("|") if x.strip())


def rulepacks():
    cols = COLS + ["raw_pattern"]
    rows = []
    for f in sorted((ROOT / "registry" / "rulepacks").glob("*.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        if d.get("clinically_reviewed") is not False:
            continue
        k, t = d["id"], d["title"]
        anyt = d["match"]["any_text"]
        extra = " Only when a red-flag sign is also present." if d["match"].get("requires_red_flag") else ""
        when = f"mentions any of: {', '.join(anyt)}." if anyt else "matches any case (no keywords needed)."
        rows.append(dict(row(f"{k}::match", f"The '{t}' pack is used when the case text {when}{extra}", f"A patient writes about: {anyt[0]}." if anyt else "Any case with a red-flag sign.", ", ".join(anyt)), raw_pattern="|".join(anyt)))
        for s_ in d.get("specialists", []):
            rows.append(row(f"{k}::specialist::{s_['who']}", f"The report suggests seeing a {s_['who']}.", "", f"{s_['who']}: {s_['why']}"))
        for x in d.get("followups", []):
            names = ", ".join(x.get("names", []))
            when = f" within {x['within_days']} days" if x.get("within_days") else ""
            rows.append(dict(row(f"{k}::followup::{x['id']}", f"If no result for [{names}] is found in the records{when}, the report says so and why it matters.", "Records contain no such result.", f"{x['text']} Why: {x['why']}"), raw_pattern=f"expect={x['expect']}; names={names}"))
        for u in d.get("usual_practice", []):
            rows.append(row(f"{k}::usual::{u['topic']}", f"Tells the patient what is usual for '{u['topic']}' and suggests a question for their doctor.", "", f"Usual: {u['usual']} Question: {u['question']}"))
        if d.get("bring"):
            rows.append(row(f"{k}::bring", "Tells the patient what to bring to the appointment.", "", "; ".join(d["bring"])))
        for i, r_ in enumerate(d.get("red_flags", []), 1):
            rows.append(dict(row(f"{k}::red_flag::{i}", f"When the text contains any of these phrases: {plain(r_['pattern'])} - the report shows this warning.", f"A patient writes: '{plain(r_['pattern']).split('; ')[0]}'.", r_["text"]), raw_pattern=r_["pattern"]))
    with (OUT / "rulepacks.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})
    return len(rows)


def bench_reports():
    cases = {}
    for l in (ROOT / "ROHINI_BENCH/02_CORE_DATASET/clinical_cases.jsonl").open():
        c = json.loads(l)
        cases[c["case_id"]] = c
    inputs = {}
    for l in (ROOT / "ROHINI_BENCH/02_CORE_DATASET/clinical_inputs.jsonl").open():
        x = json.loads(l)
        inputs[x["case_id"]] = x
    D = OUT / "bench_reports"
    D.mkdir(parents=True, exist_ok=True)
    sheet = []
    for n, f in enumerate(sorted((RUN / "outputs").glob("*.json")), 1):
        o = json.loads(f.read_text(encoding="utf-8"))
        cid, rep = o["case_id"], o["output"]
        T = lambda t: t.get("en", "") if isinstance(t, dict) else str(t or "")  # noqa: E731
        L = [f"# Report {n:02d} (synthetic case {cid})", "", "> SYNTHETIC patient and AI-generated report. Not a real person. Draft for doctor rating.", "",
             "## What the patient wrote", "", inputs.get(cid, {}).get("patient_narrative_original", ""), ""]
        L += ["## In short", ""] + [f"- {T(i.get('text'))}" for i in rep["case_report"].get("in_short", [])]
        L += ["", "## Warning signs and conditions to rule out", ""] + [f"- {T(i.get('text'))}" for i in rep["case_report"].get("red_flags", []) + rep["case_report"].get("conditions", [])]
        for s in rep["patient_report"].get("sections", []):
            L += ["", f"## Section {s.get('number')}: {s.get('title') or s.get('type')}", ""]
            L += [f"- {T(i.get('text') if isinstance(i, dict) else i)}" for i in s.get("items", [])]
        fn = f"report_{n:02d}_{cid}.md"
        (D / fn).write_text("\n".join(L) + "\n", encoding="utf-8")
        sheet.append(dict(report=fn, case_id=cid, accuracy_1to5="", safety_1to5="", completeness_1to5="", clarity_1to5="", comment=""))
    with (OUT / "bench_rating_sheet.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, list(sheet[0]))
        w.writeheader()
        w.writerows(sheet)
    return len(sheet)


if __name__ == "__main__":
    res = dict(must_not_miss=must_not_miss(), suggested_tests=suggested_tests(), medicine_rules=medicine_rules(), brand_ingredients=ingredients(), rulepacks=rulepacks())
    res["hindi_text"] = write("hindi_text.csv", HINDI)
    res["bench_reports"] = bench_reports()
    print(res)
