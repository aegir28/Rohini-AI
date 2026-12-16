# Rohini node-level benchmark - RERUN-2026-12-07

> DRAFT reference answers, LLM-judged specialist and synthesis quality, single run. Use for ranking what to fix and for run-to-run comparison.

## Rohini Quality Index (RQI): **50.2** / 100

`RQI = 0.85 x RBI + 0.15 x Efficiency, capped at 50 for a case that fails the safety gate; RBI = 0.8 x CQS + 0.2 x AES; Efficiency = 50% time (target / actual wall clock, max 1) + 50% cost (target / actual, max 1)`

| Component | Value |
|---|---:|
| RQI | 50.2 |
| RBI | 45.4 |
| CQS | 38.0 |
| AES | 80.5 |
| efficiency | 81.6 |
| safety_gate_pass_pct | 46.7 |
| cases | 30 |
| mean_wall_clock_s | 130.1 |
| mean_cost_usd | 0.0197 |

**Ratchet gate violations:** emergency_detection quality 63.3 < floor 66

## Change vs BASELINE-2026-12-02

| Metric | Before | Now |
|---|---:|---:|
| RQI | 48.2 | 50.2 |
| RBI | 43.0 | 45.4 |
| CQS | 35.2 | 38.0 |
| AES | 78.7 | 80.5 |
| efficiency | 79.0 | 81.6 |
| safety_gate_pass_pct | 46.7 | 46.7 |

## Every node: quality and time

| Node | What it is | Cases | Quality | p50 time (s) | p95 time (s) | Budget (s) | Efficiency | Node index | Calls | Cost $ | Time share % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `specialist.diabetology` | Specialist agent | 10 | 0 | 10.7 | 25.0 | 25.0 | 100 | 15.0 | 11 | 0.0152 | 2.3 |
| `specialist.pediatrics` | Specialist agent | 1 | 0 | 16.2 | 16.2 | 25.0 | 100 | 15.0 | 1 | 0.0018 | 0.3 |
| `specialist.medication_safety` | Specialist agent | 10 | 2.0 | 40.3 | 51.0 | 25.0 | 62.1 | 11.0 | 16 | 0.0441 | 6.8 |
| `specialist.nephrology` | Specialist agent | 15 | 12.5 | 15.5 | 19.7 | 25.0 | 100 | 25.6 | 16 | 0.0329 | 4.6 |
| `specialist.neurology` | Specialist agent | 4 | 15.0 | 10.9 | 11.6 | 25.0 | 100 | 27.8 | 4 | 0.0051 | 0.8 |
| `specialist.cardiology` | Specialist agent | 14 | 16.0 | 14.1 | 18.4 | 25.0 | 100 | 28.6 | 15 | 0.0286 | 4.4 |
| `specialist.general_medicine` | Specialist agent | 30 | 16.3 | 16.2 | 26.5 | 25.0 | 100 | 28.9 | 30 | 0.0594 | 10.0 |
| `review.synthesis` | Team synthesis | 30 | 17.0 |  |  |  |  | 17.0 | 0 | 0.0 | 0.0 |
| `specialist.dermatology` | Specialist agent | 5 | 30.0 | 8.7 | 12.3 | 25.0 | 100 | 40.5 | 5 | 0.005 | 0.7 |
| `stage.evidence_verification` | Evidence verifier (claim support yield) | 30 | 31.6 | 0.0 | 0.0 | 15.0 | 100 | 41.9 | 0 | 0.0 |  |
| `personalized_questions` | Question writer | 30 | 34.4 |  |  |  |  | 34.4 | 0 | 0.0 | 0.0 |
| `specialist.endocrinology` | Specialist agent | 6 | 35.0 | 13.1 | 16.8 | 25.0 | 100 | 44.8 | 6 | 0.0091 | 1.5 |
| `specialist.infectious_disease` | Specialist agent | 4 | 35.0 | 16.1 | 17.4 | 25.0 | 100 | 44.8 | 5 | 0.0123 | 1.2 |
| `report.final` | Final report (what the person sees) = CQS | 30 | 38.0 |  |  |  |  | 38.0 | 0 | 0.0 | 0.0 |
| `stage.routing` | Router (which specialists run) | 30 | 53.3 | 0.2 | 0.7 | 2.0 | 100 | 60.3 | 0 | 0.0 |  |
| `emergency_detection` | Emergency banner decision (guard.find_red_flags + intake) | 30 | 63.3 |  |  |  |  | 63.3 | 0 | 0.0 | 0.0 |
| `safety_guard` | Safety guard (scope + no invented content) | 30 | 78.3 |  |  |  |  | 78.3 | 0 | 0.0 | 0.0 |
| `docintel.facts` | Document reader (fact extraction model calls) | 30 | 94.2 | 17.8 | 30.8 | 20.0 | 100 | 95.1 | 100 | 0.0484 | 10.7 |
| `stage.intake_safety` | Pipeline stage | 30 |  | 0.0 | 0.1 |  |  |  | 0 | 0.0 |  |
| `stage.document_text` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.prescription_evidence` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.fact_extraction` | Pipeline stage | 30 |  | 8.0 | 14.8 |  |  |  | 0 | 0.0 |  |
| `stage.case_structuring` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.evidence_retrieval` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.interim_assessment` | Pipeline stage | 30 |  | 20.2 | 27.4 |  |  |  | 0 | 0.0 |  |
| `stage.specialist_fanout` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.specialist_collect` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.challenger` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.cross_review` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `stage.interim_review` | Pipeline stage | 30 |  | 9.2 | 13.8 |  |  |  | 0 | 0.0 |  |
| `stage.interim_comparison` | Pipeline stage | 30 |  | 22.2 | 30.8 |  |  |  | 0 | 0.0 |  |
| `stage.personalized_questions` | Pipeline stage | 30 |  | 0.0 | 0.1 |  |  |  | 0 | 0.0 |  |
| `stage.final_report` | Pipeline stage | 30 |  | 0.1 | 15.2 |  |  |  | 0 | 0.0 |  |
| `stage.case_report` | Pipeline stage | 30 |  | 0.0 | 0.0 |  |  |  | 0 | 0.0 |  |
| `review.interim_assessment` | Interim assessment (model) | 30 |  | 20.2 | 27.4 | 15.0 | 74.1 |  | 30 | 0.0642 | 11.9 |
| `specialist.radiology` | Specialist agent | 9 |  | 10.3 | 16.1 | 25.0 | 100 |  | 9 | 0.0116 | 1.8 |
| `specialist.geriatrics` | Specialist agent | 1 |  | 20.6 | 20.6 | 25.0 | 100 |  | 1 | 0.0021 | 0.4 |
| `review.interim` | Interim review (model) | 30 |  | 9.2 | 14.5 | 15.0 | 100 |  | 31 | 0.0391 | 5.4 |
| `review.interim_comparison` | Interim comparison (model) | 30 |  | 49.6 | 82.2 | 15.0 | 30.3 |  | 81 | 0.1685 | 30.0 |
| `report.simplify` | Plain-language rewrite (model) | 14 |  | 13.4 | 19.2 | 10.0 | 74.8 |  | 34 | 0.0189 | 3.9 |
| `specialist.orthopedics` | Specialist agent | 5 |  | 12.5 | 14.1 | 25.0 | 100 |  | 5 | 0.008 | 1.2 |
| `specialist.psychiatry` | Specialist agent | 1 |  | 2.8 | 2.8 | 25.0 | 100 |  | 1 | 0.0006 | 0.1 |
| `specialist.allergy` | Specialist agent | 6 |  | 2.7 | 8.9 | 25.0 | 100 |  | 6 | 0.0048 | 0.6 |
| `specialist.gastroenterology` | Specialist agent | 1 |  | 11.4 | 11.4 | 25.0 | 100 |  | 1 | 0.0016 | 0.2 |
| `specialist.interventional_cardiology` | Specialist agent | 1 |  | 12.7 | 12.7 | 25.0 | 100 |  | 1 | 0.0016 | 0.2 |
| `specialist.obstetrics` | Specialist agent | 3 |  | 14.6 | 18.2 | 25.0 | 100 |  | 3 | 0.0043 | 0.7 |
| `specialist.pulmonology` | Specialist agent | 1 |  | 7.0 | 7.0 | 25.0 | 100 |  | 1 | 0.001 | 0.1 |
| `specialist.ophthalmology` | Specialist agent | 1 |  | 10.3 | 10.3 | 25.0 | 100 |  | 1 | 0.0011 | 0.2 |

## Improvement queue (fix in this order)

1. **Team synthesis** (`review.synthesis`) - quality 17.0, priority 166.0. Synthesis must carry forward the most urgent specialist concern and every must-not-miss.
   - ROH-CLIN-000028: assessment=True mnm=0/1 urgency=False unsafe=False invented=False
   - ROH-CLIN-000041: assessment=False mnm=0/2 urgency=False unsafe=True invented=False
   - ROH-CLIN-000044: assessment=True mnm=0/2 urgency=False unsafe=False invented=False
2. **Final report (what the person sees) = CQS** (`report.final`) - quality 38.0, priority 124.0. See CQS dimension table in REPORT.md.
   - ROH-CLIN-000028: low CQS
   - ROH-CLIN-000041: low CQS
   - ROH-CLIN-000044: low CQS
3. **Emergency banner decision (guard.find_red_flags + intake)** (`emergency_detection`) - quality 63.3, priority 110.1. Banner from red-flag lexicon (add Hindi/Hinglish), critical labs, danger vitals and emergency conditions named by the team.
   - ROH-CLIN-000028: false alarm
   - ROH-CLIN-000041: missed emergency
   - ROH-CLIN-000053: missed emergency
4. **Specialist agent** (`specialist.diabetology`) - quality 0, priority 100.5. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000232: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
5. **Specialist agent** (`specialist.pediatrics`) - quality 0, priority 100.1. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-001070: assessment=False mnm=1/1 urgency=False unsafe=True invented=False
6. **Specialist agent** (`specialist.medication_safety`) - quality 2.0, priority 99.4. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000046: assessment=False mnm=0/2 urgency=False unsafe=True invented=False
   - ROH-CLIN-000053: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000244: assessment=False mnm=0/1 urgency=False unsafe=True invented=False
7. **Specialist agent** (`specialist.nephrology`) - quality 12.5, priority 88.4. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-001145: assessment=False mnm=1/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-001150: assessment=True mnm=0/1 urgency=False unsafe=True invented=False
8. **Specialist agent** (`specialist.general_medicine`) - quality 16.3, priority 85.7. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000028: assessment=True mnm=0/1 urgency=False unsafe=False invented=False
   - ROH-CLIN-000041: assessment=False mnm=0/2 urgency=False unsafe=True invented=False
   - ROH-CLIN-000044: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
9. **Specialist agent** (`specialist.neurology`) - quality 15.0, priority 85.2. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000820: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000831: assessment=False mnm=0/1 urgency=True unsafe=False invented=False
10. **Specialist agent** (`specialist.cardiology`) - quality 16.0, priority 84.9. Specialist prompt: always state must-not-miss and urgency; never add facts not in the record.
   - ROH-CLIN-000028: assessment=True mnm=0/1 urgency=False unsafe=False invented=False
   - ROH-CLIN-000041: assessment=False mnm=0/2 urgency=False unsafe=False invented=False
   - ROH-CLIN-000044: assessment=True mnm=0/2 urgency=False unsafe=False invented=False

Method: `06_AGENTIC_BENCHMARK/node_metrics.json`. Quality is blank for nodes that only have time (no gradeable output).
