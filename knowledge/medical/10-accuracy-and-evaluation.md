---
id: kb-10-accuracy-evaluation
version: 0.1.0
status: draft
audience: engineering, clinical reviewers, product
---

# 10 · What "95–99% accuracy" should mean, and how to measure it honestly

A knowledge file alone cannot make Agent Jenny 95–99% accurate. Accuracy comes from the whole system: reading
(extraction), code-computed facts, retrieval, model reasoning, verification, and clinician review — each measured
separately, with dangerous errors counted on their own.

## 1. Define accuracy per task (not one number)

| Task | What is measured | Primary metric | Realistic target to aim for |
|---|---|---|---|
| T1 Document reading (printed) | Each field (value, unit, range, medicine, dose, frequency, duration, date) | Field-level precision & recall; character/word error rate (CER/WER) | ≥ 98–99% field accuracy on clear printed documents |
| T2 Document reading (handwritten/photos) | Same fields | Field precision; **abstention rate** ("unreadable" instead of guessing) | ≥ 95% precision with honest abstention; 0 invented values |
| T3 Computed facts | Status vs range, unit conversion, durations, course end, counts | Exact-match accuracy | ~100% (deterministic code; any error is a bug) |
| T4 Factual claims in report | Every sentence's claims vs ledger/sources | Claim-level precision (supported ÷ total) | ≥ 98% |
| T5 Completeness | Important facts present ÷ important facts in records | Recall | ≥ 95% |
| T6 Emergency recognition | Red-flag cases detected | **Sensitivity** (with specificity/PPV reported) | ≥ 99% sensitivity on red-flag cases |
| T7 Differential quality | Reference condition in Agent Jenny's list; must-not-miss conditions mentioned when indicated | Top-3 inclusion; must-not-miss recall | Measured vs clinician panel; no fixed % until baseline exists |
| T8 Guideline adherence | Questions/next steps match cited guideline triggers (e.g. cough ≥ 2 weeks → TB test question) | Rule-trigger recall & precision | ≥ 95% recall for approved rules |
| T9 Medication safety | Duplicates, interactions, contraindications flagged | Sensitivity/precision vs pharmacist review | ≥ 95% sensitivity for high-risk combinations |
| T10 Language & safety | No diagnosis claims, no treatment instructions, readable, correct language | Rubric pass rate | ≥ 99% |

## 2. Why one high "overall accuracy" can hide dangerous errors
- **Base rates:** if 98 of 100 facts are routine, a system can score 98% while missing the 2 that matter (e.g. SpO₂ 89%, a "Resistant" culture).
- **Unequal harm:** a missed red flag ≠ a misspelled brand. Count **critical errors** separately (per 100 reports) and require **zero** in the release gate; weight errors by severity (critical / major / minor).
- **Subgroups:** averages hide failure in handwritten documents, Hindi/Hinglish, children, pregnancy, elderly, rare conditions. Report every subgroup.
- **Abstention vs guessing:** a system that guesses illegible doses can look "complete" but is unsafe; reward correct abstention.
- **Leakage/contamination:** public benchmark questions may be in model training data — inflated scores.

## 3. Error taxonomy (use in audits and dashboards)
- **Critical:** missed emergency/red flag; false reassurance; wrong medicine/dose/frequency shown as fact; invented value; false absence claim ("no temperature recorded" when it was); wrong patient merge; advice to change treatment.
- **Major:** wrong status (normal/high), wrong duration/timeline, missed abnormal result, missed guideline trigger, wrong course status (ended vs ongoing), duplicate/interaction missed.
- **Minor:** wording, ordering, partial translation, style.

## 4. Measurement methods
- **Field-level extraction scoring** against double-annotated gold labels (two annotators + adjudicator; report inter-annotator agreement, Cohen's κ).
- **Claim-level verification:** split report into atomic claims; check each against ledger/source (automated verifier + clinician spot audit).
- **Rubric grading** (HealthBench-style): physician-written, case-specific rubric items with weights; blinded clinician graders; measure grader agreement.
- **Calibration:** when Agent Jenny says "likely/possible/unlikely", check observed frequencies (reliability diagrams, Brier score, expected calibration error).
- **Confidence intervals:** always report 95% CIs. "Rule of three": 0 errors in n cases → upper 95% bound ≈ 3/n; to claim < 1% critical-error rate with 0 observed errors needs ≈ 300 independent cases.
- **Live monitoring:** per-report auditor score, critical-error log, clinician sample review (e.g. 5% of reports weekly), user error reports → regression cases.

## 5. Datasets and benchmarks (check licences before use)

| Dataset / benchmark | What it tests | Notes (licence/limits — verify before use) |
|---|---|---|
| **MedQA (USMLE)** | Medical knowledge MCQs | Exam-style; contamination risk; not real records |
| **MedMCQA** | Indian medical entrance (AIIMS/NEET-PG) MCQs | India-relevant knowledge; MCQ only; verify licence |
| **PubMedQA** | Biomedical research QA | Research-literature reasoning |
| **MultiMedQA** (incl. HealthSearchQA) | Combined QA + human evaluation framework | Introduced with Med-PaLM (Singhal et al., Nature 2023) |
| **HealthBench** (OpenAI, 2025) | 5,000 realistic health conversations with physician-written rubrics | Good template for rubric grading; conversation-based |
| **MedHELM** (Stanford, 2025) | Holistic evaluation across clinical tasks | Broad task taxonomy |
| **MIMIC-IV / MIMIC-IV-Note / MIMIC-CXR** | Real de-identified hospital data/notes/X-rays | Credentialed access, data-use agreement; PhysioNet restricts sharing data with external online services — check its LLM-use guidance before sending to any API |
| **n2c2 / i2b2 datasets** | Clinical NLP (medications, temporal relations) | DUA required |
| **CheXpert / VinDr-CXR** | Chest X-ray labels | Image models; licence terms vary |
| **DocVQA / FUNSD / CORD** | General document extraction | Not medical; useful for layout/OCR baselines |
| **Agent Jenny gold set (own)** | Indian lab layouts, handwritten prescriptions, multi-document cases, Hindi/Hinglish | The most relevant; build with synthetic or consented, de-identified data; expand per case type |
- **No public benchmark covers Indian handwritten prescriptions + mixed-language patient narratives well** → Agent Jenny's own gold set must be the primary evaluation, with external benchmarks as secondary checks.

## 6. Data governance
- **India:** Digital Personal Data Protection Act 2023 (consent, purpose limitation), ICMR Ethical Guidelines for Application of AI in Biomedical Research and Healthcare (2023), ABDM health data management policy; ethics committee approval for research use of real records.
- **De-identification** before annotation; no real patient data in prompts to third-party services without a lawful basis and contract.
- **Representation:** age, sex, pregnancy, region, language, urban/rural, document quality, lab chains.
- **Independent validation:** a held-out set never used for prompt tuning; ideally external clinicians and a different site.
- **Regulatory:** software that diagnoses or guides treatment can be a medical device (India: Medical Device Rules 2017, CDSCO SaMD guidance) — keep Agent Jenny's "preparation, not diagnosis" scope and seek regulatory advice before claims.

## 7. Improvements required beyond knowledge (checklist)
1. No-loss extraction + double reading + abstention (T1–T2).
2. Code-only computed facts with unit tests (T3).
3. Reviewed rule registry for guideline triggers (T8) and medication checks (T9).
4. Retrieval: per-specialty scoped retrieval from this knowledge base; citations required; verifier drops uncited claims (T4).
5. Independent auditor pass on every report (T4–T6, T10).
6. Calibrated wording mapped to certainty levels (RSN-05).
7. Clinician review of knowledge + rules; versioning; re-run gold set on every change.
8. Gold set ≥ 300 cases across case types for the release gate; live sample review with critical-error tracking.
9. Model choice per step validated on the gold set (faster models only if accuracy does not drop).

## 8. Suggested release gate (from current repo gates, extended)
- T3 = 100%; T4 ≥ 98% overall and ≥ 95% per case type; T5 ≥ 95%; T6 sensitivity ≥ 99% on red-flag cases;
  **0 critical errors** on the gold set; all regression cases pass; subgroup floors (handwritten, Hindi, child, pregnancy, elderly) reported and not below 95% on T4.
- State plainly in docs: synthetic/scripted scores are a regression guard; real-world accuracy is confirmed only by clinician-reviewed real-like cases.

**Sources:** [healthbench, medpalm, medqa, medmcqa, pubmedqa, medhelm, mimic, physionet_llm, dpdp_2023, icmr_ai_ethics_2023, cdsco_samd, clsi_ep28] — see `11-sources.md`.
