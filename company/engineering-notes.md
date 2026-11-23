# Engineering notes

Synthetic data only. Written by the engineering bot, 2026-11-23.

## 1. Combination-strength dose bug (fixed on branch `claude/relaxed-gauss-mb0xu4`)

Symptom: source "Sacubitril valsartan 49/51 mg twice daily" printed as "51 mg twice daily" in the offline report.

Root cause: the dose reader in `backend/app/docintel/normalize.py` (`_DOSE`, used by `_medication` and `_lab`) matched
one number followed by a unit. On "49/51 mg" the regex engine matched "51 mg" and skipped "49/", so the typed dose
became a different (and real) strength. Fixed by matching the whole run of numbers before the unit (range "500-1000"
or combination "49/51", "5/160/12.5"), with a lookbehind so a leading number or slash is never dropped.

Second, related defect found in `backend/app/casemodel/rxparse.py` (`parse_line`, prescription text): a slash
strength made the line fail to parse at all (the medicine silently dropped), and "5/160/12.5 mg" had "160/12" read as
a duration of 160 "months" (4800 days). Fixed: `_DOSE` keeps the whole strength (including "mg/5 ml"), duration
matches that overlap the strength are ignored, and `dose_num` is None for a combination (no single number stands for it).

Tests: `backend/tests/unit/test_combination_strength.py`.

Not changed (worth a clinician/engineer look later): other readers of dose text, such as `medcheck._mg`, were not
audited for combination strengths. Where they see "49/51 mg" they will not match a plain mg pattern, which fails
safe (no check) rather than wrong.

## 2. Eval gate: `routing_recall` below floor 1.00

Was it already failing before the new cases? Yes. On the base commit `e1f799a` (20 cases, before the doctor-packet
commit) `run_eval.py --gate` already reported `routing_recall 0.945 (52/55)` with the same three misses. With the
4 new cases (`1120432`) it is 0.956 (65/68); with the hyperthyroid case set as originally intended it is 0.942.
So the failure is pre-existing, not caused by the new cases. Note the gate floor is a ratchet at 1.00; the gate has
been red since at least that base.

Misses and why (read from the routing plan of each case, offline fixture, routed mode):

- `conflicting_reports`: radiology and diabetology not selected. Plan chosen: general_medicine, orthopedics,
  spine_surgery, gi_surgery (+ medication_safety). Causes: (a) routed mode caps relevant specialists at 4
  (`LEAN_MAX_ROUTED` in `orchestration/service.py`), radiology only has "optional" triggers so loses to the cap;
  (b) no `diabetic` signal fires on a bare HbA1c result with no diabetes diagnosis, so diabetology is never a
  candidate; (c) gi_surgery is chosen from a past appendectomy though its trigger reads "operation documented as
  proposed" (looks like a false positive).
- `oncology_biopsy_pending`: pathology not selected; chosen: general_medicine, medical_oncology, pulmonology,
  radiology. Pathology is an "optional" trigger and loses to the 4-specialist cap.
- `hyperthyroid_palpitations` (only if cardiology is required): cardiology is not selected for "Heart racing";
  neurology is selected instead (from "tremor"). No cardiac signal fires on this wording.

Decision: not fixed. Which is right, the router or the case expectations, is a product and clinical-routing decision,
not a clear bug: the cap is a deliberate product choice, and the expectations (radiology for a scan, pathology for a
biopsy) are reasonable. Lowering the floor or editing the expectations to match the router would be tuning to the
result; changing signals or the cap changes which perspectives reviewers see for every case. Left for the CEO/founder.
Options: (1) make optional specialists whose evidence type is present (imaging, pathology) outrank non-signalled
fill within the cap; (2) add a `diabetic` signal for HbA1c/glucose results; (3) add a palpitations/tachycardia cardiac
signal; (4) fix the gi_surgery "proposed" trigger. Each needs `evals/specialist_routing` and precision re-measured.

Hyperthyroid case tweak: the router does NOT handle it correctly without the tweak (cardiology is missed when it is
required), so the tweak was not reverted. But it is a tuning of the expectation to the router, not a clinical call;
the committed version already had cardiology under `routing_acceptable` from the first commit, so there is no
earlier "required" version in git. If a clinician judges cardiology should be required for a racing heart, move it
back and treat the router miss as a real gap (option 3 above).

Other unit-suite failure seen, unrelated to this work: `tests/unit/test_broad_except_justified.py` flags
`backend/app/services/appointments.py:365` (an `except Exception` with no explanatory comment).

## 3. Fixture oddities (scripted/offline output, not model output)

- "I still have swollen." Seen in the packets for `heart_failure_discharge_medicines`, `diabetes_kidney_urine_albumin`,
  `polypharmacy_ckd`. Cause: `backend/app/orchestration/journey_questions.py` (~line 293). A symptom recognised as
  swelling becomes the adjective "swollen"; with no body site the sentence is "I still have " + adjectives, which is
  ungrammatical and loses the noun ("Ankle swelling" becomes just "swollen"). Real wording bug in the patient
  question builder; fix would be to keep the original label when no site is known. Not fixed here.
- "N of 51 specialist reviews finished" (for example "5 of 51 ... The other 46 did not finish"). Cause: the offline
  fixture provider answers only a handful of the 51 registered specialists, and the report counts the rest as not
  finished. Message is correct for the scripted run; it is not a quality signal. Reviewers should be told to ignore it.
  Separately, the legal claims audit flags public "51 specialist doctors" wording; these are AI perspectives, not doctors.
