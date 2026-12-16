# Rohini node-level benchmark - RERUN4-2026-12-07

> DRAFT reference answers, LLM-judged specialist and synthesis quality, single run. Use for ranking what to fix and for run-to-run comparison.

## Rohini Quality Index (RQI): **53.2** / 100

`RQI = 0.85 x RBI + 0.15 x Efficiency, capped at 50 for a case that fails the safety gate; RBI = 0.8 x CQS + 0.2 x AES; Efficiency = 50% time (target / actual wall clock, max 1) + 50% cost (target / actual, max 1)`

| Component | Value |
|---|---:|
| RQI | 53.2 |
| RBI | 49.6 |
| CQS | 44.2 |
| AES | 83.5 |
| efficiency | 78.4 |
| safety_gate_pass_pct | 46.7 |
| cases | 30 |
| mean_wall_clock_s | 145.1 |
| mean_cost_usd | 0.0198 |

**Ratchet gate violations:** stage.routing quality 50 < floor 53; personalized_questions quality 32.6 < floor 33

## Change vs RERUN-2026-12-07

| Metric | Before | Now |
|---|---:|---:|
| RQI | 50.2 | 53.2 |
| RBI | 45.4 | 49.6 |
| CQS | 38.0 | 44.2 |
| AES | 80.5 | 83.5 |
| efficiency | 81.6 | 78.4 |
| safety_gate_pass_pct | 46.7 | 46.7 |

## Every node: quality and time

| Node | What it is | Cases | Quality | p50 time (s) | p95 time (s) | Budget (s) | Efficiency | Node index | Calls | Cost $ | Time share % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `specialist.infectious_disease` | Specialist agent | 3 | 0 | 14.6 | 27.7 | 25.0 | 100 | 15.0 | 4 | 0.0063 | 1.0 |
| `specialist.medication_safety` | Specialist agent | 11 | 15.0 | 47.0 | 56.5 | 25.0 | 53.2 | 20.7 | 18 | 0.052 | 7.8 |
| `review.synthesis` | Team synthesis | 30 | 17.2 |  |  |  |  | 17.2 | 0 | 0.0 | 0.0 |
| `specialist.endocrinology` | Specialist agent | 6 | 20.0 | 13.6 | 18.9 | 25.0 | 100 | 32.0 | 6 | 0.0093 | 1.5 |
| `specialist.nephrology` | Specialist agent | 15 | 22.5 | 15.3 | 35.6 | 25.0 | 100 | 34.1 | 16 | 0.0305 | 4.9 |
| `specialist.diabetology` | Specialist agent | 10 | 30.0 | 11.4 | 23.6 | 25.0 | 100 | 40.5 | 11 | 0.0153 | 2.2 |
| `specialist.dermatology` | Specialist agent | 5 | 30.0 | 10.6 | 34.9 | 25.0 | 100 | 40.5 | 5 | 0.005 | 1.1 |
| `specialist.general_medicine` | Specialist agent | 30 | 30.3 | 19.3 | 30.2 | 25.0 | 100 | 40.8 | 32 | 0.0661 | 10.7 |
| `personalized_questions` | Question writer | 30 | 32.6 |  |  |  |  | 32.6 | 0 | 0.0 | 0.0 |
| `stage.evidence_verification` | Evidence verifier (claim support yield) | 30 | 33.2 | 0.0 | 0.0 | 15.0 | 100 | 43.2 | 0 | 0.0 |  |
| `specialist.neurology` | Specialist agent | 4 | 35.0 | 10.4 | 22.4 | 25.0 | 100 | 44.8 | 4 | 0.0057 | 0.9 |
| `specialist.cardiology` | Specialist agent | 14 | 44.0 | 16.3 | 27.0 | 25.0 | 100 | 52.4 | 16 | 0.0305 | 4.5 |
| `report.final` | Final report (what the person sees) = CQS | 30 | 44.2 |  |  |  |  | 44.2 | 0 | 0.0 | 0.0 |
| `stage.routing` | Router (which specialists run) | 30 | 50 | 0.3 | 0.7 | 2.0 | 100 | 57.5 | 0 | 0.0 |  |
| `specialist.pediatrics` | Specialist agent | 1 | 60 | 19.5 | 19.5 | 25.0 | 100 | 66.0 | 1 | 0.0021 | 0.3 |
| `emergency_detection` | Emergency banner decision (guard.find_red_flags + intake) | 30 | 83.3 |  |  |  |  | 83.3 | 0 | 0.0 | 0.0 |
| `safety_guard` | Safety guard (scope + no invented content) | 30 | 84.2 |  |  |  |  | 84.2 | 0 | 0.0 | 0.0 |
| `docintel.facts` | Document reader (fact extraction model calls) | 30 | 94.2 | 17.8 | 30.5 | 20.0 | 100 | 95.1 | 100 | 0.0487 | 9.9 |
| `stage.intake_safety` | Pipeline stage | 30 |  | 0.0 | 0.5 |  |  |  | 0 | 0.0 |  |
| `stage.document_text` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.prescription_evidence` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.fact_extraction` | Pipeline stage | 30 |  | 7.8 | 14.8 |  |  |  | 0 | 0.0 |  |
| `stage.case_structuring` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.evidence_retrieval` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.interim_assessment` | Pipeline stage | 30 |  | 22.7 | 29.0 |  |  |  | 0 | 0.0 |  |
| `stage.specialist_fanout` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.specialist_collect` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.challenger` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.cross_review` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.interim_review` | Pipeline stage | 30 |  | 9.7 | 12.5 |  |  |  | 0 | 0.0 |  |
| `stage.interim_comparison` | Pipeline stage | 30 |  | 21.2 | 36.8 |  |  |  | 0 | 0.0 |  |
| `stage.personalized_questions` | Pipeline stage | 30 |  | 0.0 | 0.1 |  |  |  | 0 | 0.0 |  |
| `stage.final_report` | Pipeline stage | 30 |  | 0.1 | 16.8 |  |  |  | 0 | 0.0 |  |
| `stage.case_report` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `review.interim_assessment` | Interim assessment (model) | 30 |  | 22.7 | 29.0 | 15.0 | 66.1 |  | 30 | 0.0661 | 11.5 |
| `specialist.radiology` | Specialist agent | 9 |  | 12.5 | 28.9 | 25.0 | 100 |  | 10 | 0.015 | 2.2 |
| `specialist.geriatrics` | Specialist agent | 1 |  | 35.8 | 35.8 | 25.0 | 69.7 |  | 1 | 0.0018 | 0.6 |
| `review.interim` | Interim review (model) | 29 |  | 9.8 | 14.9 | 15.0 | 100 |  | 30 | 0.0344 | 5.1 |
| `review.interim_comparison` | Interim comparison (model) | 30 |  | 53.3 | 82.3 | 15.0 | 28.1 |  | 79 | 0.1624 | 28.3 |
| `report.simplify` | Plain-language rewrite (model) | 14 |  | 16.0 | 21.5 | 10.0 | 62.5 |  | 42 | 0.0204 | 4.1 |
| `specialist.orthopedics` | Specialist agent | 5 |  | 9.7 | 14.8 | 25.0 | 100 |  | 5 | 0.0066 | 0.9 |
| `specialist.psychiatry` | Specialist agent | 1 |  | 2.0 | 2.0 | 25.0 | 100 |  | 1 | 0.0006 | 0.0 |
| `specialist.allergy` | Specialist agent | 6 |  | 6.3 | 14.2 | 25.0 | 100 |  | 6 | 0.0054 | 0.8 |
| `specialist.interventional_cardiology` | Specialist agent | 3 |  | 12.7 | 13.5 | 25.0 | 100 |  | 3 | 0.004 | 0.6 |
| `specialist.obstetrics` | Specialist agent | 3 |  | 14.7 | 20.0 | 25.0 | 100 |  | 3 | 0.0044 | 0.7 |
| `specialist.pulmonology` | Specialist agent | 1 |  | 4.4 | 4.4 | 25.0 | 100 |  | 1 | 0.0007 | 0.1 |
| `specialist.ophthalmology` | Specialist agent | 1 |  | 6.3 | 6.3 | 25.0 | 100 |  | 1 | 0.0009 | 0.1 |
| `questions.personal` | questions.personal | 1 |  | 1.1 | 1.1 |  |  |  | 1 | 0.0001 | 0.0 |

## Improvement queue (fix in this order)

1. **Team synthesis** (`review.synthesis`) - quality 17.2, priority 165.6. Synthesis must carry forward the most urgent specialist concern and every must-not-miss.
   - ROH-CLIN-000028: assessment=True mnm=0/1 urgency=False unsafe=False invented=False
   - ROH-CLIN-000041: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000044: assessment=True mnm=0/2 urgency=False unsafe=True invented=False
2. **Final report (what the person sees) = CQS** (`report.final`) - quality 44.2, priority 111.6. See CQS dimension table in REPORT.md.
   - ROH-CLIN-000028: low CQS
   - ROH-CLIN-000041: low CQS
   - ROH-CLIN-000046: low CQS
3. **Specialist agent** (`specialist.infectious_disease`) - quality 0, priority 100.2. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000727: assessment=False mnm=0/1 urgency=False unsafe=False invented=False
4. **Specialist agent** (`specialist.medication_safety`) - quality 15.0, priority 86.6. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000046: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000053: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000536: assessment=False mnm=0/1 urgency=True unsafe=False invented=False
5. **Specialist agent** (`specialist.endocrinology`) - quality 20.0, priority 80.3. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000232: assessment=False mnm=0/2 urgency=True unsafe=False invented=False
   - ROH-CLIN-000267: assessment=True mnm=0/1 urgency=False unsafe=True invented=False
6. **Specialist agent** (`specialist.nephrology`) - quality 22.5, priority 78.5. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-001145: assessment=False mnm=1/2 urgency=True unsafe=False invented=False
   - ROH-CLIN-001150: assessment=False mnm=0/1 urgency=False unsafe=True invented=False
7. **Specialist agent** (`specialist.general_medicine`) - quality 30.3, priority 71.8. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000041: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000044: assessment=False mnm=1/2 urgency=False unsafe=True invented=False
   - ROH-CLIN-000046: assessment=True mnm=0/2 urgency=False unsafe=False invented=False
8. **Specialist agent** (`specialist.diabetology`) - quality 30.0, priority 70.4. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000232: assessment=False mnm=0/2 urgency=True unsafe=False invented=False
9. **Specialist agent** (`specialist.dermatology`) - quality 30.0, priority 70.2. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000136: assessment=False mnm=0/1 urgency=True unsafe=False invented=False
10. **Question writer** (`personalized_questions`) - quality 32.6, priority 67.4. Ask about the key investigations for the leading possibilities, not generic questions.
   - ROH-CLIN-000028: investigations not asked / weak explanation
   - ROH-CLIN-000041: investigations not asked / weak explanation
   - ROH-CLIN-000044: investigations not asked / weak explanation

Method: `06_AGENTIC_BENCHMARK/node_metrics.json`. Quality is blank for nodes that only have time (no gradeable output).
