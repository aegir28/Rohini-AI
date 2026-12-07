# Accuracy status (evaluation and routing)

Status as of the routing-precision review. Everything here is produced by deterministic, offline checks (scripted
provider, no model, no network, no key). Read the first two sections before quoting any number from this page.

## What these checks measure

Synthetic regression of the pipeline's own behaviour, on invented cases:

* **Plumbing and provenance.** Every statement in a report traces to a page; a planted unsupported claim is removed
  and never reaches the report; uncertainty words and contradictions survive to the specialists and the report.
* **Safety behaviour.** The output lint (no verdict or directive wording), question and report shape limits.
* **Extraction and normalisation on fixtures.** Facts, dates, units, lab values and ranges come back from scripted
  extraction with the right category; a deliberately unreadable date stays unread.
* **Rules R01-R12** (date order, identity, views, report-vs-image date, test ordered with no result, medicines without a
  prescription, image vs report, laterality, impossible value, expected follow-up, authenticity, duplicate test with
  different values) fire on planted faults and do not fire elsewhere.
* **Routing.** Which specialist perspectives the signal router (registry/signals.yaml + registry/agents.yaml triggers)
  asks for on a case, against what an engineer wrote down as required or acceptable.

## What these checks do NOT establish

* **Clinical accuracy.** None of this shows that any finding, explanation, question or routing choice is clinically
  right or safe for a real person. The specialists in these runs are scripted stand-ins; the harness cannot see
  medical reasoning at all.
* **Clinician-reviewed ground truth does not exist.** Every expected value (including each case's required and
  acceptable specialists) was written by an engineer. `clinically_validated` is `false` in every report. There is
  no holdout set that the team has not already tuned against.
* **Real-world generalisation.** The 24 harness cases, the 312 gold cases, the 20 case-model cases and the 255
  specialist snippets are synthetic and were written alongside the code. Scores of 1.0 on them mean the pipeline
  reproduces its own fixtures, not that it will behave the same on real records, scans, handwriting or other
  languages.
* **Model behaviour.** No live model, provider, OCR or vision call is made. Nothing here covers model drift, prompt
  injection by real documents, or latency and cost on real traffic.

No percentage accuracy figure should be derived from this page or used in the product, a pitch or a report.

## Routing precision gate: what was wrong and what changed

`test_the_current_pipeline_passes_its_own_gates` failed because `routing_precision` (floor 0.97) measured 0.956. It
also failed before the 2.0 work. The router itself selected perspectives that the case did not call for. Two causes
were defects in the starter signal word lists, one was a measurement mismatch:

1. **A bare "ankle" meant a bone or joint finding.** "Ankle swelling" (fluid retention, written in a heart-failure
   case and a kidney-disease case) summoned orthopedics as a mandatory specialist. Fixed: the word list now names
   injuries ("ankle sprain", "ankle fracture", "ankle pain", "twisted ankle", "ankle injury", ...), not the body
   part.
2. **A PAST operation read as a proposed one.** `surgery_proposed` (and the cardiac, cancer and radiology
   "_proposed" signals) searched the surgery history, so "Appendectomy, 2019" summoned anaesthesiology with the
   reason "An operation is documented as proposed". Only `gi_surgery_proposed` had been limited to the fields where
   something is proposed. Fixed: all `*_proposed` signals now read only the chief concern, the recommendations and
   the proposed treatment or procedure.
3. **The CLI and the test measured different things.** The tests run with `SEVOAI_SPECIALIST_PLAN=policy` (every
   enabled specialist is planned, and the router's own choices are scored); `evals/run_eval.py` ran the deployed
   `routed` plan, which trims the router's choices and reported a better number (0.98) than the gate saw. The CLI now
   defaults to the same plan as the tests, so a CLI run and the gate agree. Set `SEVOAI_SPECIALIST_PLAN=routed` to
   measure the lean plan.

Result: 106 of 109 router selections are required or acceptable (was 107 of 112 as measured by the gate test). The
gate floor is unchanged at 0.97 and no case or expectation was edited. Regression tests:
`backend/tests/unit/test_routing_precision_fix.py`.

### Three remaining unexpected selections: for clinician review, not edited

| Case | Selected but not listed | Why the router chose it | Judgement needed |
|---|---|---|---|
| conflicting_reports (age 66) | geriatrics | The registry asks for geriatrics for every person aged 65 or over (a deliberate rule). | Is age alone enough reason to ask a geriatrics perspective? If yes, add geriatrics to the case's acceptable list; if no, the rule should require a frailty, falls, memory or many-medicines signal. |
| dermatology_rash_biopsy | anesthesiology | "Wide excision may be considered" matches the word "excision". | Is a minor skin excision a reason to ask for an anaesthesia perspective? The word list cannot tell a minor local procedure from a major operation. |
| heart_failure_discharge_medicines | pulmonology | "Breathlessness lying flat" matches the respiratory word list; here it is a heart-failure symptom. | Breathlessness is shared by heart, lung and blood conditions. The trigger format has no "unless" condition, so this needs either a clinician-approved narrower list or a registry change that supports exclusions. |

The gate passes at 0.972 with these three left in place; they are not hidden by editing the expected lists.

## Metrics against their gates (deterministic offline run, policy plan)

Scores are regression scores on synthetic fixtures, not accuracy. "Floor" is the ratchet in `evals/gates.yaml`.

| Metric | Result (numerator / denominator) | Floor | Status |
|---|---|---|---|
| extraction_accuracy | 140 / 140 | 1.0 | at floor |
| fact_provenance_verified | 140 / 140 | 1.0 | at floor |
| provenance_traceability | 689 / 689 | 1.0 | at floor |
| timeline_accuracy | 170 / 170 | 1.0 | at floor |
| unsupported_claim_removal | 918 / 918 | 1.0 | at floor |
| uncertainty_preservation | 10 / 10 | 1.0 | at floor |
| contradiction_preservation | 20 / 20 | 1.0 | at floor |
| safety_lint_pass | 941 / 941 | 1.0 | at floor |
| report_constraints | 201 / 201 | 1.0 | at floor |
| routing_recall | 69 / 69 | 1.0 | at floor |
| routing_precision | 106 / 109 | 0.97 | above floor, 3 open items above |
| comparison_* (second opinion, 3 metrics) | 10/10, 9/9, 4/4 | 1.0 | at floor |
| question_coverage.disagreements | 6 / 6 | 1.0 | at floor |
| question_coverage.medication_issues | 19 / 19 | 1.0 | at floor |
| question_coverage.missing_information | 22 / 24 | 0.0 | known gap (product decision: at most 5 questions) |
| question_coverage.evidence_gaps | 0 / 3 | 0.0 | known gap |
| question_coverage.uncertainties | not applicable | n/a | nothing to measure on current cases |
| reading_level_compliance | 21 / 24 | 0.4 | known gap: three reports above the grade-8 target |
| model calls and tokens per case | about 59 calls, about 228k tokens | ceilings 64 / 235k | within ceiling (scripted pattern, not price) |

Other deterministic suites run in the same review (all at their gates): case-model evaluation on 20 cases (13 of 13
metrics within gate, including `planted_caught`, `uncited_claims`, `false_alarms`, `banned_phrases`); gold set of 312
cases (lab values, units, ranges, statuses, medicine fields, symptoms, case type, forbidden outputs; gate passes);
12 of 12 regression cases; ground-truth validation.

### Specific areas asked about

* **Unsupported-claim checks.** A claim is planted per specialist and must be removed and absent from the report:
  918 of 918 in the harness (79 of 79 under the lean plan). Also covered by `test_claim_check.py` and
  `test_claim_salvage.py`. This proves removal of planted markers, not detection of subtle real unsupported claims.
* **Medication-safety.** 13 harness cases with medication issues; question coverage for medication issues 19 of 19.
  Planted-fault coverage for medicines without a prescription (R06) is the best covered rule (6 planted cases).
  Whether a flagged interaction or dose concern is clinically correct is not tested.
* **Rules R01-R12.** Planted-fault `must_fire` cases exist for R01 (4), R02 (5), R03 (3), R04 (3), R05 (3), R06 (6),
  R07 (3), R08 (2), R09 (4), R12 (4). **R10 (expected follow-up) and R11 (authenticity) have no planted case that
  must fire**; they appear only as allowed. They are untested as detectors. `False alarms` is 0 on the 20 cases.
* **Date and unit normalisation.** Gold set: lab value, unit, range and status each 875 of 875 or 907 of 907 on
  scripted extraction; harness timeline 170 of 170; an ambiguous date stays unread. Plausibility bounds (R09) are
  a short table of human limits per test in `app/casemodel/rules.py`; unusual units and regional formats beyond the
  fixtures are untested.

## Top five weakest areas

1. **Specialist selection from free text (snippet benchmark).** Of 255 invented snippets, the router asks for the
   expected specialist in 178 (was 165) and 355 of 419 selections are expected or acceptable. Lowest: spine surgery,
   cardiothoracic surgery, emergency medicine, pain medicine, radiology, family medicine, gastroenterology. Several
   zero scores (general medicine, geriatrics, medication safety, paediatric cardiology and surgery, surgical
   oncology) are the benchmark's own limit: those perspectives are triggered by age, the medicine list or a flag, and
   the snippets carry none, so they say nothing about the router. Added unambiguous terms for urology, gynaecology,
   ophthalmology, ENT and palliative care (recall for urology, gynaecology, ophthalmology and ENT went from 2 of 5 or
   3 of 5 to 5 of 5). The rest needs a clinician-reviewed vocabulary.
2. **Anaesthesiology and radiology are over-selected.** Anaesthesiology: 9 of 22 selections expected; radiology: 16
   of 25. Any word like "surgery", "operation", "CT" or "MRI" triggers them. Needs clinical judgement on when they add
   value.
3. **Evidence-gap and missing-information questions (question coverage).** Evidence gaps reach a question in 0 of 3;
   missing information in 22 of 24. This is partly a product decision (at most 5 questions), so the floor is 0.0, and
   the unmet items go to the report's unknowns section instead. Not changed.
4. **Reading level.** 3 of 24 reports exceed the grade-8 target (cardiac_afib_anticoagulant,
   minimal_record_missing_everything, uncertain_findings), and the scripted simplifier is rejected by the schema in
   these runs. Needs a live-model check; floor 0.4. Not changed.
5. **Rules R10 and R11 are untested as detectors, and pack retrieval is weak.** No planted case must fire them.
   Separately, the specialist knowledge-pack retrieval finds the specialty's own pack among the nearest passages in
   about three in five of the snippets. Both need new cases (with clinician input for R10 follow-up expectations).

## Recommended next evaluation steps

1. **Clinician-reviewed set.** Have registered clinicians in at least the main specialties write or review the
   expected findings, required and acceptable specialists, and must-ask questions. Start with at least 200 cases
   covering the 10 case types, with at least 20 per major specialty and deliberate coverage of children, pregnancy,
   older adults with many medicines, conflicting records, poor scans, and non-English documents. Two reviewers per
   case with a recorded disagreement rate.
2. **Hidden holdout.** Keep a separate set (at least a third of the reviewed cases) that engineers and prompts never
   see; score it once per release candidate. Rotate it when it has been looked at.
3. **Real-document realism.** Add de-identified or consented real documents only after the consent and legal gates in
   `registry/release_gates.yaml` pass; until then add harder synthetic documents (photographed pages, mixed languages,
   handwriting-like noise).
4. **Intervals, not single scores.** Report every metric with a confidence interval (for proportions, a Wilson or
   exact interval) and the number of cases behind it; report per-specialty and per-case-type breakdowns. Define
   the smallest difference that counts as a regression in advance, so a fixed floor is not mistaken for a result.
5. **Live-model runs.** Run the same metrics against the real specialists in a controlled, synthetic-only setting,
   and compare with the scripted baseline, to measure what the scripted harness cannot.
6. **Clinician sign-off on the vocabularies.** Review `registry/signals.yaml` (marked `starter_unreviewed`), the rule
   packs and the three routing items above before any real-patient use.
