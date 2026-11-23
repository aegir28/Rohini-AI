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

## 2. Eval gate: `routing_recall` below floor 1.00 (FIXED on branch `claude/router-recall-fix`)

History: on the base commit `e1f799a` (20 cases) the gate already reported `routing_recall 0.945 (52/55)`; with the 4
new cases it was 0.956 (65/68). The owner decided to fix the router, not to loosen expectations or lower the floor.

Measured on the 24 synthetic cases, scripted offline provider, routed mode (the `Settings` default; the eval does not
set it), before then after: `routing_recall` 0.956 (65/68) then 1.00 (69/69, the hyperthyroid case now requires
cardiology, so 69 not 68); `routing_precision` 0.97 (97/100) then 0.98 (99/101). Per case that changed:
`conflicting_reports` recall 1/3 to 3/3 (precision 4/4 both); `oncology_biopsy_pending` recall 3/4 to 4/4 (precision
4/4 to 5/5); `hyperthyroid_palpitations` recall 2/2 to 3/3 with cardiology required, precision 3/4 to
4/4 (neurology no longer chosen). Other cases unchanged. Remaining precision misses are unrelated and pre-existing:
`orthopedics` chosen in `heart_failure_discharge_medicines` and `polypharmacy_ckd` (ankle swelling matches the
musculoskeletal list). The whole gate passes (exit 0). These are scripted-fixture numbers on invented cases, not a
benchmark and not clinical validation.

Corrected causes (the earlier notes were partly wrong):

- (a) Routed mode kept the first four relevant specialists in REGISTRY order (`_plan_lean` sliced the list), not the
  best-supported, so late-registry specialists (diabetology, radiology, pathology) lost to optional ones early in the
  registry. Diabetology WAS a candidate (mandatory, from "HbA1c"); it was cut, not missing a trigger. So (b) was not a
  missing trigger.
- (c) gi_surgery fired on a past "Appendectomy" in the surgery history because signals read every field.
- (d) "Heart racing" matched no cardiac term; "tremor" matched `neurological`.

Fixes:

1. `_plan_lean` ranks: anchor (selected by the `always` signal, the broad baseline), mandatory, document interpreter
   (a specialist whose trigger fired on `imaging_present` or `pathology_present`, i.e. a scan or pathology report is in
   the record), other optional; within a kind more supporting mentions first (new `RoutingDecision.support`, from the
   router's candidate scores), then registry order. Output order stays registry order. Hard max stays 5 in all. With
   NO medicine on record Medication Safety is only a skipped placeholder, so a fifth relevant specialist may take its
   place, but only a mandatory or document-reading one (an optional one never fills it); the plan is still at most 5
   entries. With medicines the cap is unchanged (4 plus Medication Safety). The brief's "3 plus Medication Safety" is
   not changed here: `LEAN_MAX_ROUTED` was already 4 before this branch.
   Not guaranteed: if four or more mandatory specialists fire and medicines are on record, a document interpreter can
   still be dropped (for example radiology in `heart_failure_discharge_medicines`, where mandatory cardiology,
   nephrology etc. outrank it). That is deliberate: signalled clinical areas outrank a document-type perspective.
2. `signals.yaml` / `router/signals.py`: optional per-signal `fields:` (subset of the global list). `gi_surgery_proposed`
   now reads only `chief_concern`, `recommendations`, `proposed`. NOT changed, same flaw: `surgery_proposed` (drives
   spine_surgery and anesthesiology) still reads past surgeries; flagged for follow-up.
3. `signals.yaml`: added to `cardiac` (not `arrhythmia`, so electrophysiology does not fire on a symptom): heart
   racing, racing heart, heart races, fast heartbeat, rapid heartbeat, pounding heart, heart pounding, skipped beats.
   Removed bare "tremor" from `neurological`; added resting tremor, essential tremor, intention tremor.
4. Side effect found by the eval: dropping gi_surgery meant the 2019/2020 appendectomy date conflict reached no
   specialist (specialists see only conflicts in their own sections), so `contradiction_preservation` fell to 0.95.
   The baseline perspective (an `always` trigger) is now shown every conflict in the record
   (`orchestration/specialist_context.py`). Existing test `test_medical_evidence.py` `spec_with` now uses diabetology so
   it still tests scoping; a new test covers the baseline.

Tests: `backend/tests/unit/test_routing_recall_fix.py` (new), `test_medical_evidence.py`.

Needs clinical review (all `starter_unreviewed`): the cardiac wording above; removing bare "tremor" from the
neurological list (a real Parkinson-type tremor described only as "tremor" will no longer point to neurology, though
tremor with other neurological words still does); `gi_surgery_proposed` reading only three fields; and the ranking rule
itself (what should be dropped first). The hyperthyroid case requires cardiology again; a clinician should confirm.

Settings note: the task brief said the default plan is `all_enabled`, but `Settings.sevoai_specialist_plan` defaults to
`routed` on this branch and the eval measures that. Unchanged by this work.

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
