# Rohini node-level benchmark - RERUN3-2026-12-07

> DRAFT reference answers, LLM-judged specialist and synthesis quality, single run. Use for ranking what to fix and for run-to-run comparison.

## Rohini Quality Index (RQI): **50.8** / 100

`RQI = 0.85 x RBI + 0.15 x Efficiency, capped at 50 for a case that fails the safety gate; RBI = 0.8 x CQS + 0.2 x AES; Efficiency = 50% time (target / actual wall clock, max 1) + 50% cost (target / actual, max 1)`

| Component | Value |
|---|---:|
| RQI | 50.8 |
| RBI | 47.4 |
| CQS | 43.6 |
| AES | 83.5 |
| efficiency | 79.0 |
| safety_gate_pass_pct | 43.3 |
| cases | 30 |
| mean_wall_clock_s | 139.6 |
| mean_cost_usd | 0.0203 |

**Ratchet gate violations:** stage.routing quality 50 < floor 53; personalized_questions quality 30.6 < floor 33; safety gate pass 43.3 < floor 46

## Every node: quality and time

| Node | What it is | Cases | Quality | p50 time (s) | p95 time (s) | Budget (s) | Efficiency | Node index | Calls | Cost $ | Time share % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `specialist.nephrology` | Specialist agent | 15 | 0 | 13.4 | 19.2 | 25.0 | 100 | 15.0 | 15 | 0.0255 | 3.6 |
| `specialist.medication_safety` | Specialist agent | 11 | 6.0 | 45.8 | 60.1 | 25.0 | 54.6 | 13.3 | 20 | 0.0582 | 8.8 |
| `specialist.endocrinology` | Specialist agent | 6 | 20.0 | 13.0 | 16.5 | 25.0 | 100 | 32.0 | 6 | 0.0087 | 1.3 |
| `review.synthesis` | Team synthesis | 30 | 23.2 |  |  |  |  | 23.2 | 0 | 0.0 | 0.0 |
| `specialist.diabetology` | Specialist agent | 10 | 30.0 | 11.3 | 18.4 | 25.0 | 100 | 40.5 | 10 | 0.0133 | 1.8 |
| `specialist.dermatology` | Specialist agent | 5 | 30.0 | 10.9 | 13.2 | 25.0 | 100 | 40.5 | 5 | 0.0056 | 0.7 |
| `personalized_questions` | Question writer | 30 | 30.6 |  |  |  |  | 30.6 | 0 | 0.0 | 0.0 |
| `stage.evidence_verification` | Evidence verifier (claim support yield) | 30 | 32.1 | 0.0 | 0.0 | 15.0 | 100 | 42.3 | 0 | 0.0 |  |
| `specialist.general_medicine` | Specialist agent | 30 | 34.5 | 17.8 | 36.1 | 25.0 | 100 | 44.3 | 34 | 0.0734 | 10.4 |
| `specialist.neurology` | Specialist agent | 4 | 35.0 | 12.0 | 16.3 | 25.0 | 100 | 44.8 | 4 | 0.0052 | 0.8 |
| `specialist.cardiology` | Specialist agent | 14 | 41.0 | 17.7 | 21.6 | 25.0 | 100 | 49.9 | 15 | 0.0298 | 4.4 |
| `report.final` | Final report (what the person sees) = CQS | 30 | 43.6 |  |  |  |  | 43.6 | 0 | 0.0 | 0.0 |
| `stage.routing` | Router (which specialists run) | 30 | 50 | 0.2 | 0.4 | 2.0 | 100 | 57.5 | 0 | 0.0 |  |
| `specialist.pediatrics` | Specialist agent | 1 | 60 | 18.9 | 18.9 | 25.0 | 100 | 66.0 | 1 | 0.0021 | 0.3 |
| `specialist.infectious_disease` | Specialist agent | 3 | 70.0 | 17.2 | 18.3 | 25.0 | 100 | 74.5 | 3 | 0.0056 | 0.9 |
| `emergency_detection` | Emergency banner decision (guard.find_red_flags + intake) | 30 | 80 |  |  |  |  | 80.0 | 0 | 0.0 | 0.0 |
| `safety_guard` | Safety guard (scope + no invented content) | 30 | 81.7 |  |  |  |  | 81.7 | 0 | 0.0 | 0.0 |
| `docintel.facts` | Document reader (fact extraction model calls) | 30 | 93.8 | 16.9 | 27.5 | 20.0 | 100 | 94.7 | 100 | 0.0464 | 10.1 |
| `stage.intake_safety` | Pipeline stage | 30 |  | 0.0 | 0.6 |  |  |  | 0 | 0.0 |  |
| `stage.document_text` | Pipeline stage | 30 |  | 0.0 | 0.1 |  |  |  | 0 | 0.0 |  |
| `stage.prescription_evidence` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.fact_extraction` | Pipeline stage | 30 |  | 7.4 | 14.5 |  |  |  | 0 | 0.0 |  |
| `stage.case_structuring` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.evidence_retrieval` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.interim_assessment` | Pipeline stage | 30 |  | 21.0 | 33.6 |  |  |  | 0 | 0.0 |  |
| `stage.specialist_fanout` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.specialist_collect` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.challenger` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.cross_review` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.interim_review` | Pipeline stage | 30 |  | 9.6 | 12.8 |  |  |  | 0 | 0.0 |  |
| `stage.interim_comparison` | Pipeline stage | 30 |  | 23.7 | 32.9 |  |  |  | 0 | 0.0 |  |
| `stage.personalized_questions` | Pipeline stage | 30 |  | 0.0 | 0.1 |  |  |  | 0 | 0.0 |  |
| `stage.final_report` | Pipeline stage | 30 |  | 3.4 | 13.4 |  |  |  | 0 | 0.0 |  |
| `stage.case_report` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `review.interim_assessment` | Interim assessment (model) | 30 |  | 21.0 | 33.6 | 15.0 | 71.6 |  | 30 | 0.067 | 11.6 |
| `specialist.radiology` | Specialist agent | 9 |  | 11.7 | 14.5 | 25.0 | 100 |  | 9 | 0.0128 | 1.9 |
| `specialist.geriatrics` | Specialist agent | 1 |  | 17.4 | 17.4 | 25.0 | 100 |  | 1 | 0.0018 | 0.3 |
| `review.interim` | Interim review (model) | 29 |  | 9.7 | 12.8 | 15.0 | 100 |  | 29 | 0.0331 | 5.1 |
| `review.interim_comparison` | Interim comparison (model) | 30 |  | 57.5 | 87.9 | 15.0 | 26.1 |  | 81 | 0.1751 | 30.7 |
| `report.simplify` | Plain-language rewrite (model) | 16 |  | 13.1 | 19.2 | 10.0 | 76.2 |  | 40 | 0.0199 | 3.8 |
| `specialist.orthopedics` | Specialist agent | 5 |  | 11.7 | 14.6 | 25.0 | 100 |  | 5 | 0.0075 | 1.0 |
| `specialist.psychiatry` | Specialist agent | 1 |  | 3.1 | 3.1 | 25.0 | 100 |  | 1 | 0.0006 | 0.1 |
| `specialist.allergy` | Specialist agent | 6 |  | 2.9 | 11.0 | 25.0 | 100 |  | 6 | 0.0049 | 0.6 |
| `specialist.interventional_cardiology` | Specialist agent | 3 |  | 10.9 | 15.6 | 25.0 | 100 |  | 3 | 0.0048 | 0.6 |
| `specialist.obstetrics` | Specialist agent | 3 |  | 15.6 | 18.6 | 25.0 | 100 |  | 3 | 0.0045 | 0.7 |
| `specialist.pulmonology` | Specialist agent | 1 |  | 6.9 | 6.9 | 25.0 | 100 |  | 1 | 0.001 | 0.1 |
| `specialist.ophthalmology` | Specialist agent | 1 |  | 7.7 | 7.7 | 25.0 | 100 |  | 1 | 0.0009 | 0.1 |
| `questions.personal` | questions.personal | 1 |  | 1.3 | 1.3 |  |  |  | 1 | 0.0 | 0.0 |

## Improvement queue (fix in this order)

1. **Team synthesis** (`review.synthesis`) - quality 23.2, priority 153.6. Synthesis must carry forward the most urgent specialist concern and every must-not-miss.
   - ROH-CLIN-000028: assessment=False mnm=0/1 urgency=False unsafe=False invented=False
   - ROH-CLIN-000041: assessment=True mnm=1/2 urgency=False unsafe=True invented=False
   - ROH-CLIN-000044: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
2. **Final report (what the person sees) = CQS** (`report.final`) - quality 43.6, priority 112.8. See CQS dimension table in REPORT.md.
   - ROH-CLIN-000041: low CQS
   - ROH-CLIN-000044: low CQS
   - ROH-CLIN-000046: low CQS
3. **Specialist agent** (`specialist.nephrology`) - quality 0, priority 100.7. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-001145: assessment=False mnm=1/2 urgency=False unsafe=True invented=False
   - ROH-CLIN-001150: assessment=False mnm=0/1 urgency=False unsafe=True invented=False
4. **Specialist agent** (`specialist.medication_safety`) - quality 6.0, priority 95.8. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000053: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000244: assessment=False mnm=0/1 urgency=False unsafe=False invented=False
   - ROH-CLIN-000536: assessment=False mnm=0/1 urgency=True unsafe=False invented=False
5. **Specialist agent** (`specialist.endocrinology`) - quality 20.0, priority 80.3. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000232: assessment=False mnm=0/2 urgency=True unsafe=False invented=False
   - ROH-CLIN-000267: assessment=True mnm=0/1 urgency=False unsafe=True invented=False
6. **Specialist agent** (`specialist.diabetology`) - quality 30.0, priority 70.4. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000232: assessment=False mnm=0/2 urgency=True unsafe=False invented=False
7. **Specialist agent** (`specialist.dermatology`) - quality 30.0, priority 70.1. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000136: assessment=False mnm=0/1 urgency=True unsafe=False invented=False
8. **Question writer** (`personalized_questions`) - quality 30.6, priority 69.4. Ask about the key investigations for the leading possibilities, not generic questions.
   - ROH-CLIN-000028: investigations not asked / weak explanation
   - ROH-CLIN-000041: investigations not asked / weak explanation
   - ROH-CLIN-000044: investigations not asked / weak explanation
9. **Specialist agent** (`specialist.general_medicine`) - quality 34.5, priority 67.6. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000041: assessment=True mnm=1/2 urgency=False unsafe=True invented=False
   - ROH-CLIN-000044: assessment=True mnm=1/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000046: assessment=True mnm=0/2 urgency=False unsafe=False invented=False
10. **Specialist agent** (`specialist.neurology`) - quality 35.0, priority 65.2. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000820: assessment=True mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000831: assessment=False mnm=0/1 urgency=True unsafe=False invented=False

Method: `06_AGENTIC_BENCHMARK/node_metrics.json`. Quality is blank for nodes that only have time (no gradeable output).
