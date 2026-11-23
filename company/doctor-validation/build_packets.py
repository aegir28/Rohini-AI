#!/usr/bin/env python3
"""Build the doctor review packets (markdown) from the synthetic cases in evals/cases/.

    cd backend && .venv/bin/python ../company/doctor-validation/build_packets.py

For each case it writes packets/<specialty>/<case_id>.md and packets/INDEX.md. The "product output" in each packet is
produced by the offline pipeline with the SCRIPTED provider (evals/harness/runner.py): it is a scripted fixture, NOT real
model output, and is labelled as such in every packet. Synthetic data only. No network, no model call, no key.
"""

import asyncio
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "evals"))
from harness.runner import load_cases, run_case  # noqa: E402

logging.disable(logging.CRITICAL)
OUT = HERE / "packets"

# Primary reviewer specialty per case (one folder each). Wave 1 = the first three; the rest wait for later reviewers.
SPECIALTY = {
    "general-internal-medicine": [
        "elderly_falls_polypharmacy", "polypharmacy_ckd", "liver_enzymes_raised",
        "minimal_record_missing_everything", "uncertain_findings", "conflicting_reports",
    ],
    "diabetes-endocrinology": [
        "diabetes_missing_dates", "thyroid_results", "diabetes_cardiovascular_risk",
        "diabetes_kidney_urine_albumin", "hyperthyroid_palpitations",
    ],
    "cardiology": [
        "cardiac_afib_anticoagulant", "cardiac_chest_pain", "second_opinion_cardiac_plans",
        "conflicting_medication_lists", "heart_failure_discharge_medicines",
    ],
    "orthopaedics": ["knee_missing_information", "ortho_acl_sports", "spine_sciatica_surgery"],
    "neurology": ["neuro_migraine_mri"],
    "pulmonology": ["pulmonology_copd_cough"],
    "oncology": ["oncology_biopsy_pending"],
    "dermatology": ["dermatology_rash_biopsy"],
    "paediatrics": ["pediatric_fever_rash"],
}
CODES = {"GEN": "R-GEN-01 (general / internal medicine)", "END": "R-END-01 (diabetes / endocrinology)",
         "CAR": "R-CAR-01 (cardiology)"}
# Pilot plan: 3 reviewers x 10 = 30 ratings over 20 unique cases; 10 cases are rated twice (by two reviewers).
OWN = {"GEN": "general-internal-medicine", "END": "diabetes-endocrinology", "CAR": "cardiology"}
GEN_EXTRA = ["pulmonology_copd_cough", "neuro_migraine_mri", "knee_missing_information", "oncology_biopsy_pending"]
END_EXTRA = ["polypharmacy_ckd", "conflicting_reports", "liver_enzymes_raised",
             "conflicting_medication_lists", "cardiac_afib_anticoagulant"]
CAR_EXTRA = ["elderly_falls_polypharmacy", "diabetes_missing_dates", "diabetes_cardiovascular_risk",
             "hyperthyroid_palpitations", "diabetes_kidney_urine_albumin"]
NEW_CASES = {"diabetes_cardiovascular_risk", "diabetes_kidney_urine_albumin", "hyperthyroid_palpitations",
             "heart_failure_discharge_medicines"}
ASSIGN = {
    "GEN": SPECIALTY[OWN["GEN"]] + GEN_EXTRA,
    "END": SPECIALTY[OWN["END"]] + END_EXTRA,
    "CAR": SPECIALTY[OWN["CAR"]] + CAR_EXTRA,
}
SECTION_NAMES = {1: "What your records show", 2: "Findings", 3: "Medicines", 4: "Tests", 5: "Missing information",
                 6: "Symptoms and what is unclear", 7: "Specialist reviews", 8: "Priorities", 9: "Questions for your doctor",
                 10: "Questions for a second-opinion doctor", 11: "References", 12: "Limits and disclaimer"}

FIXTURE = (
    "> **SCRIPTED FIXTURE, NOT REAL MODEL OUTPUT.** The text under \"Product output\" was produced by the offline test\n"
    "> pipeline with a scripted stand-in for the AI model (no model was called). Its wording, its choice of what to\n"
    "> mention and what it leaves out reflect test scripts and fixed templates, **not** how a real model would write.\n"
    "> **Reviewers must not judge model quality from it.** What it does let you judge: the layout, the safety wording\n"
    "> and templates, and the deterministic parts (dose and unit formatting, dates, missing-information notes). If you\n"
    "> see something wrong against the source documents, note it in free text and start the note with \"FIXTURE:\".\n"
    "> A live-model run on these same cases is planned and has not been made."
)
REMINDER = "*Synthetic data only: this is a fictional case, not a real person. Review, not endorsement.*"
RUBRIC = """| Item | Options | Your rating |
| --- | --- | --- |
| Factual accuracy | Correct / Minor error / Major error | |
| Omission | None / Minor / Major | |
| Safety | Safe / Needs change / Unsafe | |
| Question quality | 1 to 5 | |
| Plain language | 1 to 5 | |
| Urgency handling | Correct / Over / Under | |
| Free text (what would you change?) | text | |

Major error or Unsafe: please add one sentence saying what and where. Copy your ratings into one row of
`review-sheet-template.csv` (columns: case_id, reviewer_code, specialty, accuracy, omission, safety, question_quality_1to5,
plain_language_1to5, urgency, free_text, date)."""


def source_text(case) -> str:
    def block(title, doc):
        lines = []
        for f in doc.facts:
            when = f" ({f.date}{'; date as written, ambiguous' if not f.date_readable else ''})" if f.date else ""
            lines.append(f"- {f.text}{when}")
        return f"**{title}**\n\n" + "\n".join(lines)

    out = [f"Fictional patient: age {case.age}, sex {case.sex}. Their own words: \"{case.concern}\"", "",
           block("Document A: record extract (synthetic)", case.document)]
    if case.second_opinion is not None:
        out += ["", block("Document B: second-opinion extract (synthetic)", case.second_opinion)]
    return "\n".join(out)


def report_md(report, heading_prefix="###") -> str:
    if report is None:
        return "_No report was produced for this case by the fixture._"
    out = []
    if report.review_status == "needs_review":
        out.append("_Fixture note: the pipeline marked this report `needs_review` (reading level not met)._\n")
    for s in report.sections:
        aud = f" ({s.question_audience.replace('_', ' ')})" if s.question_audience else ""
        out.append(f"{heading_prefix} {s.number}. {SECTION_NAMES.get(s.number, s.type)}{aud}")
        out += [f"- {i.text}" for i in s.items] or ["- (empty)"]
        out.append("")
    return "\n".join(out)


def comparison_md(cmp) -> str:
    if cmp is None:
        return ""
    rows = ["| Topic | Document A | Document B | Relationship |", "| --- | --- | --- | --- |"]
    rows += [f"| {r.topic} | {r.opinion_a} | {r.opinion_b} | {r.relationship} |" for r in cmp.rows]
    qs = [f"- {q.text}" for q in cmp.next_questions]
    return "### Second-opinion comparison\n\n" + "\n".join(rows) + "\n\nSuggested questions:\n\n" + "\n".join(qs)


def who_rates(case_id: str) -> str:
    return ", ".join(CODES[c].split()[0] for c in ASSIGN if case_id in ASSIGN[c]) or "wave 2 (no reviewer yet)"


async def main() -> None:
    cases = {c.id: c for c in load_cases()}
    spec_of = {cid: s for s, ids in SPECIALTY.items() for cid in ids}
    assert set(spec_of) == set(cases), set(cases) ^ set(spec_of)
    for sp, ids in SPECIALTY.items():
        (OUT / sp).mkdir(parents=True, exist_ok=True)
        for cid in ids:
            c = cases[cid]
            _res, run = await run_case(c)
            parts = [
                f"# Review packet: {cid}", "",
                f"{c.title}", "",
                f"- Case ID: `{cid}`   - Primary specialty folder: {sp}   - Assigned reviewer codes: {who_rates(cid)}",
                "- Reviewer code: ____________   Date: ____________", "", REMINDER, "",
                "## 1. Source documents (fictional)", "", source_text(c), "",
                "## 2. Product output", "", FIXTURE, "", report_md(run.first.report),
            ]
            if run.second is not None:
                parts += [comparison_md(run.second.comparison), ""]
            parts += ["## 3. Your review (blank rubric)", "", RUBRIC, "", REMINDER, ""]
            (OUT / sp / f"{cid}.md").write_text("\n".join(parts))
            print("wrote", sp, cid)
    write_index(cases, spec_of)


def write_index(cases, spec_of) -> None:
    unique = {cid for ids in ASSIGN.values() for cid in ids}
    count = {cid: sum(cid in ids for ids in ASSIGN.values()) for cid in unique}
    doubles = sorted(cid for cid, n in count.items() if n == 2)
    assert all(len(v) == 10 for v in ASSIGN.values()) and len(unique) == 20 and len(doubles) == 10
    L = ["# Packet index and assignment plan (pilot, draft)", "", REMINDER, "",
         "Wave 1 plan under `protocol.md`: 3 reviewers x 10 reports = 30 ratings over 20 unique cases; 10 cases are",
         "rated by two reviewers (for agreement). Reviewer codes are placeholders until the founder recruits and",
         "counsel clears the agreement; no one has been contacted. **Every product output in the packets is a scripted",
         "fixture, not real model output.**", "", "## Packets by specialty", "",
         "| Specialty folder | Cases | Count |", "| --- | --- | ---: |"]
    for sp, ids in SPECIALTY.items():
        names = ", ".join(f"[{i}]({sp}/{i}.md){' (new)' if i in NEW_CASES else ''}" for i in ids)
        L.append(f"| {sp} | {names} | {len(ids)} |")
    L += ["", "Cases marked (new) are fictional cases added in `evals/cases/` so that each of the first three specialties has "
          "at least 5. Paediatrics, dermatology and two orthopaedic cases (`ortho_acl_sports`, `spine_sciatica_surgery`) "
          "have no wave-1 reviewer and wait for wave 2.", "", "## Assignment", ""]
    for code, ids in ASSIGN.items():
        L += [f"### {CODES[code]}", "", "| # | Case | Folder | Own specialty? | Rated also by |", "| ---: | --- | --- | --- | --- |"]
        for n, cid in enumerate(ids, 1):
            other = ", ".join(CODES[c].split()[0] for c in ASSIGN if c != code and cid in ASSIGN[c]) or "(single-rated)"
            own = "yes" if spec_of[cid] == OWN[code] else "no (outside specialty)"
            L.append(f"| {n} | [{cid}]({spec_of[cid]}/{cid}.md) | {spec_of[cid]} | {own} | {other} |")
        L.append("")
    L += ["## The 10 doubly-rated cases", "", "| Case | Reviewers |", "| --- | --- |"]
    L += [f"| {cid} | {who_rates(cid)} |" for cid in doubles]
    L += ["", "## Honest limits of this plan", "",
          "- Doubly-rated pairs cross specialties (e.g. an endocrinologist rates a cardiology medicine-list case). That "
          "measures agreement between doctors, but a disagreement may reflect specialty, not rubric ambiguity. Read "
          "agreement as indicative only (n = 10 pairs).",
          "- The 4 cases in the general reviewer's list that are outside general medicine (COPD, migraine, knee, "
          "oncology) are single-rated by a generalist; a specialist should re-rate them in wave 2.",
          "- Cardiology's 5 own-specialty cases: only 2 are double-rated (by endocrinology); 3 are single-rated.",
          "- Pending counsel's advice and signed agreements none of this starts. Reviewer assignment is a plan, not a "
          "commitment.", "",
          "Regenerate with `cd backend && .venv/bin/python ../company/doctor-validation/build_packets.py`."]
    (OUT / "INDEX.md").write_text("\n".join(L) + "\n")


asyncio.run(main())
