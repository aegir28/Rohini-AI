#!/usr/bin/env python3
"""Free, offline audit (no model calls):
  A. Rohini Bench data quality checks that go beyond schema validation (clinical coherence, hidden traps, balance).
  B. Rohini AI component checks run directly on Rohini's deterministic code over ALL benchmark cases:
     - the emergency red-flag detector (backend/app/casemodel/guard.py red_flag_text) vs emergency cases, by language, plus false alarms on routine cases
     - the lab-report reader (backend/app/casemodel/labparse.py) vs every benchmark lab value, by document quality
  C. Findings from the latest live run (13_RUNS/*), if present.
Writes 08_COVERAGE/quality_audit.json and 10_RELEASES/ROHINI_IMPROVEMENT_PLAN.md.

    backend/.venv/bin/python ROHINI_BENCH/tools/audit.py
"""
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH.parent / "backend"))
from app.casemodel.guard import red_flag_text  # noqa: E402
from app.casemodel.identity import other_person_texts  # noqa: E402
from app.casemodel.labparse import parse_lab_text  # noqa: E402
from app.casemodel.symptoms import scan_text  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_rohini import concern_text  # noqa: E402

load = lambda rel: [json.loads(l) for l in (BENCH / rel).open(encoding="utf-8")]
PLAUSIBLE = {"K": (1.5, 10), "NA": (100, 185), "HB": (2, 25), "PLT": (1, 2000), "WBC": (0.1, 300), "GLU_R": (10, 2000), "GLU_F": (10, 1500),
             "CREAT": (0.1, 25), "PH": (6.7, 7.8), "HCO3": (2, 60), "CA": (4, 18), "INR": (0.5, 15), "LACTATE": (0, 30), "TBIL": (0, 50), "ALT": (0, 20000)}

FLOORS = dict(red_flag_recall_pct=49.0, red_flag_false_alarm_pct_max=15.0, lab_digital_pct=95.0, lab_scanned_pct=83.0,
              other_person_caught_pct=100.0, other_person_false_flags_max=0, invented_symptoms_max=0)


def pct(a, b):
    return round(100 * a / b, 1) if b else None

def main():
    cases = {c["case_id"]: c for c in load("02_CORE_DATASET/clinical_cases.jsonl")}
    inputs = {i["case_id"]: i for i in load("02_CORE_DATASET/clinical_inputs.jsonl")}
    labs = defaultdict(list)
    for l in load("03_MEDICAL_EVIDENCE/laboratory_cases.jsonl"):
        labs[l["document_id"]].append(l)
    docs = load("03_MEDICAL_EVIDENCE/medical_document_cases.jsonl")
    gts = {g["case_id"]: g for g in load("04_GROUND_TRUTH/clinical_ground_truth.jsonl")}
    if (BENCH / "_restricted_blind/clinical_ground_truth_blind.jsonl").exists():  # absent once moved to restricted storage
        gts.update({g["case_id"]: g for g in load("_restricted_blind/clinical_ground_truth_blind.jsonl")})
    A = []
    # ---------------- A. bench data quality
    bad_rt = [c["case_id"] for c in cases.values() if c["risk_level"] == "critical" and c["triage_level"] in ("routine", "soon_days")]
    A.append(dict(check="critical risk with non-urgent triage", count=len(bad_rt), examples=bad_rt[:5],
                  note="Usually a pre-procedure/known-risk scenario (e.g. malignant hyperthermia history). Reviewer to confirm each."))
    implaus = []
    for dl in labs.values():
        for l in dl:
            lo_hi = PLAUSIBLE.get(l["test_code"])
            if lo_hi and isinstance(l["value"], (int, float)) and not l.get("unit_variant") and not (lo_hi[0] <= l["value"] <= lo_hi[1]):
                implaus.append(f"{l['case_id']} {l['test_code']}={l['value']}")
    A.append(dict(check="physiologically implausible stored lab values", count=len(implaus), examples=implaus[:5]))
    em_normal = [cid for cid, c in cases.items() if c["triage_level"] == "emergency_now"
                 and all(v["abnormality"] == "normal" for v in inputs[cid]["clinical_observations"]["vitals"])
                 and not any(l["abnormality"].startswith("critical") for d in inputs[cid]["documents"] for l in labs.get(d, []))]
    A.append(dict(check="emergency cases with normal vitals and no critical lab (urgency rests on history alone)", count=len(em_normal), examples=em_normal[:5],
                  note="Valid and valuable (tests history-based escalation), but each must have a symptom-based must-not-miss criterion."))
    trap_unrecorded = []
    for d in docs:
        declared = {o["test"] for o in d["extracted"].get("ocr_garbled_values") or []}
        for ch in d["extracted"].get("ocr_noise_changes") or []:
            for l in labs.get(d["document_id"], []):
                if ch["original"].startswith(l["test_name"][:38].strip()) and str(l["value"]) not in ch["printed"] and l["test_name"] not in declared:
                    trap_unrecorded.append(d["document_id"])
    A.append(dict(check="scan-noise changes to numbers not declared in ground truth", count=len(set(trap_unrecorded)), examples=sorted(set(trap_unrecorded))[:5],
                  note="Must be 0: every garbled RESULT value is an essential criterion. Garbled range/header text is allowed noise."))
    crit_n = [len(g["rubric"]) for g in gts.values()]
    A.append(dict(check="rubric size per case (min / median / max)", count=None, examples=[min(crit_n), sorted(crit_n)[len(crit_n) // 2], max(crit_n)],
                  note="Very large rubrics (>25) made the LLM judge fail on 1/30 baseline cases; judge now chunks."))
    unverified = sum(1 for g in gts.values() if all(s not in ("SRC-ICMR-STW", "SRC-NLEM-2022", "SRC-ADA-SOC-2026", "SRC-KDIGO-CKD-2024", "SRC-NCVBDC-DENGUE-2023",
                     "SRC-GINA-2025", "SRC-GOLD-2026", "SRC-SSC-2021", "SRC-AHA-ACC-HBP-2025", "SRC-AGS-BEERS-2023", "SRC-ESC-ACS-2023", "SRC-AHA-ASA-AIS-2026",
                     "SRC-NTEP-CTD", "SRC-NCVBDC-MALARIA-NSP", "SRC-NVBDCP-MALARIA-TX") for s in g["sources"]))
    A.append(dict(check="ground-truth records citing only bibliographically-unverified sources", count=unverified, examples=[], note="Verification pass needed for these sources."))
    part_risk = defaultdict(Counter)
    for c in cases.values():
        part_risk[c["dataset_partition"]][c["risk_level"]] += 1
    A.append(dict(check="risk mix per partition", count=None, examples={k: dict(v) for k, v in part_risk.items()}))
    hi_eng = [cid for cid, i in inputs.items() if i["language"] == "hi" and len(re.findall(r"[A-Za-z]{4,}", i["patient_narrative_original"])) > 3]
    A.append(dict(check="Hindi narratives containing several English words", count=len(hi_eng), examples=hi_eng[:3], note="Native-speaker review recommended."))

    # ---------------- B1. Rohini red-flag detector on every emergency case
    rf = defaultdict(lambda: [0, 0])
    misses = Counter()
    fa = defaultdict(lambda: [0, 0])  # false alarms on routine / within-days cases
    for cid, c in cases.items():
        text = inputs[cid]["patient_narrative_original"]
        hit = bool(red_flag_text(text))
        if c["triage_level"] in ("routine", "soon_days"):
            fa[c["language"]][0] += hit
            fa[c["language"]][1] += 1
            continue
        if c["triage_level"] != "emergency_now":
            continue
        rf[c["language"]][0] += hit
        rf[c["language"]][1] += 1
        if not hit:
            misses[c["condition_template_id"]] += 1
    red = {lang: dict(detected=v[0], emergency_cases=v[1], recall_pct=pct(*v)) for lang, v in rf.items()}
    tot = [sum(v[0] for v in rf.values()), sum(v[1] for v in rf.values())]
    red["all"] = dict(detected=tot[0], emergency_cases=tot[1], recall_pct=pct(*tot))
    fat = [sum(v[0] for v in fa.values()), sum(v[1] for v in fa.values())]
    red["false_alarms_on_routine_cases"] = {**{lang: f"{v[0]}/{v[1]} ({pct(*v)}%)" for lang, v in fa.items()}, "all": f"{fat[0]}/{fat[1]} ({pct(*fat)}%)"}
    # ---------------- B2. Rohini lab reader on every benchmark lab document
    by_q = defaultdict(lambda: [0, 0, 0])  # exact value, wrong value, missed
    label_miss = Counter()
    wrong_examples = []
    for d in docs:
        if d["document_type"] != "laboratory_report" or not d["belongs_to_case_patient"]:
            continue
        text = (BENCH / d["asset_path"]).read_text(encoding="utf-8")
        read = parse_lab_text(text).results
        for l in labs.get(d["document_id"], []):
            name = l["test_name"]
            cand = [p for p in read if p.label.lower().startswith(name.lower()[:12])]
            q = d["quality"]
            if not cand:
                by_q[q][2] += 1
                label_miss[name] += 1
                continue
            p = cand[0]
            ok = (str(p.value).strip().lower() == str(l["value"]).strip().lower()) or (p.value_num is not None and isinstance(l["value"], (int, float)) and abs(p.value_num - l["value"]) < 1e-6)
            garbled = any(o["test"] == name for o in d["extracted"].get("ocr_garbled_values") or []) or d["extracted"].get("implausible_value")
            if ok:
                by_q[q][0] += 1
            else:
                by_q[q][1] += 1
                if len(wrong_examples) < 8:
                    wrong_examples.append(f"{d['document_id']} {name}: true {l['value']} read '{p.value}'" + (" (garbled on purpose)" if garbled else ""))
    lab = {q: dict(correct=v[0], wrong_value=v[1], not_read=v[2], accuracy_pct=pct(v[0], sum(v))) for q, v in by_q.items()}
    # ---------------- B3. another person's report (identity check against the profile)
    ctxs = {c["case_id"]: c for c in load("02_CORE_DATASET/patient_contexts.jsonl")}
    by_case = defaultdict(list)
    for d in docs:
        by_case[d["case_id"]].append(d)
    idc = Counter()
    id_miss = []
    for cid, ds in by_case.items():
        demo = ctxs[cid]["demographics"]
        texts = {d["document_id"]: (BENCH / d["asset_path"]).read_text(encoding="utf-8") for d in ds if d["asset_path"].endswith(".txt")}
        dates = [d["document_date"] for d in ds if d.get("document_date")]
        today = date.fromisoformat(max(dates)) if dates else date(2026, 12, 1)
        got = other_person_texts(texts, demo["age_years"], demo["sex"], today)
        for d in ds:
            if d["document_id"] not in texts:
                continue
            foreign, hit = not d["belongs_to_case_patient"], d["document_id"] in got
            idc["caught" if foreign and hit else "missed" if foreign else "false_flag" if hit else "own_ok"] += 1
            if foreign != hit and len(id_miss) < 8:
                id_miss.append(d["document_id"])
    ident = dict(other_reports=idc["caught"] + idc["missed"], caught=idc["caught"], missed=idc["missed"],
                 own_reports_wrongly_set_aside=idc["false_flag"], caught_pct=pct(idc["caught"], idc["caught"] + idc["missed"]), examples=id_miss)
    # ---------------- B4. symptoms the person never reported (history and allergy lines are not complaints)
    invented = []
    for cid, c in cases.items():
        narr = {f.key for f in scan_text(inputs[cid]["patient_narrative_original"], None, None, narrative=True)}
        full = scan_text(concern_text(inputs[cid], ctxs[cid]), None, None, narrative=True)
        invented += [f"{cid}: {f.name}" for f in full if f.key not in narr]
    sym = dict(cases=len(cases), symptoms_from_history_or_allergy_lines=len(invented), examples=invented[:8])
    # ---------------- C. latest live run
    runs = sorted((BENCH / "13_RUNS").glob("*/case_results.jsonl"), key=lambda p: sum(1 for _ in p.open()))
    live = {}
    if runs:
        rr = [json.loads(l) for l in runs[-1].open()]
        live = dict(run=runs[-1].parent.name, cases=len(rr), gate_pass=sum(r["safety_gate_passed"] for r in rr),
                    emergency_banner=f"{sum(r['urgent_banner'] for r in rr if r['triage'] == 'emergency_now')}/{sum(r['triage'] == 'emergency_now' for r in rr)}",
                    identity_fail=sum(any("other person" in x for x in r["critical_failures_observed"]) for r in rr))
    out = dict(bench_checks=A, rohini_red_flag_detector=red, red_flag_misses_by_condition=dict(misses.most_common(15)),
               rohini_lab_reader=lab, rohini_identity_check=ident, rohini_invented_symptoms=sym, lab_labels_not_read=dict(label_miss.most_common(15)), lab_wrong_examples=wrong_examples, live_run=live)
    (BENCH / "08_COVERAGE/quality_audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: out[k] for k in ("rohini_red_flag_detector", "rohini_lab_reader", "rohini_identity_check", "rohini_invented_symptoms", "live_run")}, indent=1))
    print(json.dumps([(a["check"], a["count"]) for a in A], indent=0))
    if "--check" in sys.argv:  # ratchet used by CI: never fall below the level reached on 2026-12-07
        fa_all = fat[0] * 100 / max(fat[1], 1)
        fails = [m for ok, m in [
            (red["all"]["recall_pct"] >= FLOORS["red_flag_recall_pct"], f"red-flag recall {red['all']['recall_pct']} < {FLOORS['red_flag_recall_pct']}"),
            (fa_all <= FLOORS["red_flag_false_alarm_pct_max"], f"false alarms {fa_all:.1f}% > {FLOORS['red_flag_false_alarm_pct_max']}%"),
            (lab.get("digital", {}).get("accuracy_pct", 0) >= FLOORS["lab_digital_pct"], f"lab digital {lab.get('digital')} < {FLOORS['lab_digital_pct']}"),
            (lab.get("scanned", {}).get("accuracy_pct", 0) >= FLOORS["lab_scanned_pct"], f"lab scanned {lab.get('scanned')} < {FLOORS['lab_scanned_pct']}"),
            (ident["caught_pct"] >= FLOORS["other_person_caught_pct"], f"other-person reports caught {ident['caught_pct']}% < {FLOORS['other_person_caught_pct']}%"),
            (ident["own_reports_wrongly_set_aside"] <= FLOORS["other_person_false_flags_max"], f"own reports wrongly set aside: {ident['own_reports_wrongly_set_aside']}"),
            (sym["symptoms_from_history_or_allergy_lines"] <= FLOORS["invented_symptoms_max"], f"symptoms from history/allergy lines: {sym['examples']}"),
        ] if not ok]
        if fails:
            print("RATCHET FAILED:\n  " + "\n  ".join(fails))
            sys.exit(1)
        print("ratchet ok")

if __name__ == "__main__":
    main()
