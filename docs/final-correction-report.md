# Final medical-reasoning, report-quality and performance correction (2026-10-11)

**Read this first.** Software behaviour was verified with scripted, offline model answers on the fictional fracture
packet, and the live run that exposed the problems was read from sanitised production logs and stored artifacts. **No
live model call was made for this change, nothing was deployed, and nothing here is clinical validation.** A passing
test shows what Agent Jenny does with the records it is given, not that a model's medical reasoning is right.

## 1. What the live run showed (fictional packet, stage logs and stored artifacts)

| Finding | Evidence | Cause | Fix |
|---|---|---|---|
| 50 of 51 specialists completed (Anesthesiology) | artifact `reason_code=unsafe_output`; log `violations=1:definitive_diagnosis@text#1` | The output-safety lint rejected one sentence and the specialist ended at once; every other check had one bounded re-ask | The lint joins the same bounded re-ask (`max_validation_retries`). The lint is unchanged and strict; a rewrite that still trips it is `unsafe_output` and is not counted as a review |
| The Interim Doctor's reconciliation never happened | `interim_comparison` `unavailable`, `comparison_schema_validation_failed`, 136.6 s | One call had to give a stance for every synthesis item (55+) at HIGH effort; the output budget was spent and the cut-off answer was rejected three times | Asked in chunks of 12 items, 3 at a time, same model and HIGH effort, each chunk with the same independent assessment and the execution record of all 51 specialists. A chunk that cannot be answered is reported (`items_unreconciled`; the report says "compared all but N"), never papered over. The gateway now logs why an answer was rejected (finish reason, output tokens, budget; no content) |
| 17 questions, symptoms repeated inside one question | `questions` artifact | `questions.combine` merged the journey's questions with up to 14 + 12 model questions | The journey writes 3-5 questions once; the question model is a top-up only below 3 |
| Report and Questions screen worded differently | `report.simplify` rewrote section 9 for reading level | Questions were treated as report prose | Sections 9 and 10 are exempt from simplification and reading grading; every screen reads the one `questions` artifact |

### Stage timings of that live run (seconds, `stage_timing` logs; one run)

intake_safety 20 · document_text 109 · fact_extraction 161 · case_structuring 29 · evidence_retrieval 42 ·
interim_assessment 58 · routing 21 · specialist_fanout 21 · specialist_collect 65 · evidence_verification 24 ·
cross_review 24 · interim_review 76 · interim_comparison 137 (failed) · personalized_questions 47 · final_report 119.
End to end about 22 minutes (16:26:08 to 16:48:12 UTC); the 51 specialist items ran between fan-out and collect
(about six minutes).

## 2. Speed: what changed, what was measured

Changed (none of it skips an agent or lowers an effort level):

* Facts are extracted from the uploaded documents 3 at a time instead of one after another.
* The personalised-questions model call is skipped when the journey already produced 3 or more questions.
* Reconciliation chunks run 3 at a time and no longer fail whole.
* `limits.max_parallel_agents` 4 -> 6, with `ADVISORAI_AI_MAX_CONCURRENT_REQUESTS` 4 -> 6 in `render.yaml` (51 items in 9
  waves instead of 13). The gateway rate limiter and the transient-retry backoff still bound it. `render.yaml` does not
  change a running service: the Render variable must be raised by hand, and **the OpenAI account's real limits are not
  verified from this repository**.
* Each specialist item now logs `specialist_timing` (status, reason code, duration) beside `stage_timing`.

**Measured (offline, scripted fake provider, 5 runs on this machine, quiet):** the golden fixture completes end to end in
**0.70-0.74 s (median 0.71 s)**. Stage times (ms): document_text 6, fact_extraction 6, case_structuring 4,
interim_assessment 4, routing 4, evidence_verification 1, cross_review 1, interim_review 3, interim_comparison 5,
personalized_questions 11, final_report 41; the 51 specialist items took a median of 7 ms (max 86 ms). This is Agent Jenny's
own processing overhead only. **It says nothing about provider latency, and no live latency figure is claimed or
promised: the effect of the changes above on the real 22-minute run has not been measured, because this was not deployed.**

## 3. Model routing

`backend/tests/unit/test_luna_end_to_end_routing.py` runs the golden case through the shipped registry (`openai`
provider), the real gateway and the real orchestration service, with a **recording fake provider** that records every
`ModelRequest`. `python backend/scripts/golden_report_dump.py --routing` prints it:

```
AssessmentModelOutput        gpt-6-luna     high    1
 ComparisonModelOutput        gpt-6-luna     high    1
 FactsModelOutput             gpt-6-luna     medium  2
 ImageAnalysisOutput          gpt-6-luna     medium  1
 ReviewModelOutput            gpt-6-luna     medium  1
 SimplifiedModelOutput        gpt-6-luna     medium  2
 SpecialistModelOutput        gpt-6-luna     medium  51
```

(`SimplifiedModelOutput` is the reading-level rewrite, 2 attempts at one section; the Interim Doctor's independent
assessment is requested before the first specialist and its reconciliation after the last, asserted by the test.)

**Not verified:** that the real endpoint accepts these parameters, or that Luna returns what the schemas need. The
adapter sends `reasoning_effort` with a JSON-schema output format and no tools; the live service's startup log reads
`reasoning effort: main=medium api=chat interim_reconciliation=high critical_floor=medium`. This is a recording-fake
result, not a live-provider result.

## 4. Test results (this branch, final run)

| Check | Result |
|---|---|
| Backend unit, contract, smoke, n8n harness (pytest) | **3087 passed**, 24 skipped (live n8n smoke needs a running n8n), **0 failed** |
| Backend integration against a real Postgres 17 (`supabase/postgres:17.11.0.004` + `storage-api`, all 24 migrations applied) | **226 passed**, 2 skipped (storage tests need the Supabase REST URL), 0 failed |
| pgTAP (13 files, run with `psql` against the same database; the Supabase CLI stack could not start here, see below) | **405 ok, 0 not ok** |
| `ruff check`, `ruff format --check`, `mypy` (338 files) | clean |
| Frontend `vitest` | **488 passed** (39 files) |
| Frontend `tsc --noEmit`, `eslint --max-warnings=0`, `npm run build` | clean / clean / succeeds |
| `python scripts/repo_guards.py` | ok |

New tests: 14 golden-fixture tests (`test_golden_fracture.py`), 8 orchestration tests (`test_correction_orchestration.py`:
lint re-ask, unsafe-after-reask, log hygiene, chunk coverage, merge, large-case reconciliation, partial and total chunk
failure), 5 routing tests, 3 frontend test groups (key findings, medication panel, report groups).

The Supabase CLI stack (`supabase start`) could not be used in this sandbox: `public.ecr.aws/supabase/kong` returned
"Data limit exceeded". Only the Postgres and storage images were pulled; `supabase db lint` and `supabase test db` were
therefore not run, and the pgTAP files were run directly. CI runs the real commands.

### The nine failures after the first full run, classified

| Test | Class | Action |
|---|---|---|
| `test_specialist_resilience::test_a_safety_lint_failure_is_final_and_never_retried` | intentional change | One bounded re-ask is the new, required behaviour. The test now asserts exactly two calls, no pause, and `unsafe_output` when the rewrite is still unsafe |
| `test_report_repetition_and_dates::...question_list_is_asked_for_with_room...` | intentional change | The question model is only a top-up now; the test forces the call (`MIN_QUESTIONS`) so the token-room assertion is kept |
| `test_journey_reports::test_symptom_heavy_case...` | intentional wording change | Asserted the phrase "explain the symptoms"; now "could explain". The marked-result question also now asks whether the result could explain the symptoms |
| `test_image_crosscheck_soft::...asks_to_look_in_person` | **regression** | The soft and reinforcement image-vs-description questions had been dropped; restored in code |
| `test_journey_reports::test_questions_are_real_questions...[insufficient]` and `test_insufficient_data_is_stated_not_filled` | **regression** | A case with almost no data produced no treating-doctor question; the highest-priority gap questions now top the set up to the minimum |
| `test_journey_reports::test_diabetes_case_the_production_demo` | **regression** | Hiding symptom-linked normal labs also hid a haemoglobin for a person reporting tiredness. The suppression now applies only when the symptoms have a documented injury behind them |
| `test_five_case_regression::test_case1_text_only...` | **regression** | Same family (a minimal case lost its questions); fixed by the gap top-up, test unchanged |
| `test_specialist_pipeline[oncology_breast]` | **regression** | Removing a duplicated diagnosis line moved section 2's reading grade over the test policy's ceiling. Fixed in code: "Proposed treatment:" is no longer printed twice, and statements quoted from the person's own records (imaging findings, procedures, recommendations) are not graded, like medicine and test names. The policy file and the test are unchanged |

## 5. The golden fixture, before and after

`backend/tests/golden_fracture.py` is the fictional motorcycle-accident packet: a right index-finger fracture, a normal
blood count and metabolic panel that are unrelated, an X-ray image, no prescription, no original X-ray, no treatment
plan. The scripted specialist answers are test data. The offline fixture does not include the wound photograph.

### Before (code at `644cafa`, same fixture)

```
DURATION_S 0.73

## 1 Your case summary
 - Your records mention: finger pain.
 - Your records mention: swelling.
 - Your records mention: reduced ability to bend and straighten the finger fully.
 - You describe: pain in the right index finger.
 - You describe: difficulty bending and straightening the finger.
 - You describe: swelling in the finger.
 - Your records document right index-finger fracture.
 - You describe: right index finger fractured.
 - You uploaded an image: IMG-001 (X-ray image).

## 2 What your records actually show
 - Your records mention: motorcycle accident.
 - IMG-001 is an X-ray image. Image quality is adequate.
 - IMG-001 (X-ray image): Near the middle joint of the index finger, the bone outlines appear interrupted, with several separated-appearing bony fragments visible.
 - The report states that interval healing cannot be reliably established without the original study.

## 3 Your medicines: what the records say
 - No medicine details were available in your records or your description, so whether a medicine is safe or helping cannot be assessed yet.

## 4 Tests already in your records
 - Creatinine: 0.9 mg/dL.
 - Displaced, angulated fracture of the middle phalanx of the right index finger: No result is written in the record.
 - Surrounding soft-tissue swelling is present: No result is written in the record.
 - The degree of interval healing cannot be reliably established without comparison to the original study: No result is written in the record.

## 5 What is missing, and why it matters
 - The original X-ray, for comparison: not found in your records.
 - A documented treatment and follow-up plan: not found in your records.
 - Dates for 8 documented findings.

## 6 Your symptoms and your current treatment
 - Your symptoms, in your records or your own description: finger pain, swelling, reduced ability to bend and straighten the finger fully, pain in the right index finger, difficulty bending and straightening the finger and swelling in the finger.
 - No medicine is listed in your records, so there is no treatment here to compare your symptoms with. A doctor needs to look at what could explain them.
 - Creatinine (0.9 mg/dL) is a result doctors look at when a person has swelling. This is general background; the records do not say how it relates to your symptoms.
 - The plan in your records is prescribed some medicines.

## 7 What the specialist reviews found
 - 51 reviews were asked and 51 completed. 1 raised a material concern, 0 raised a point to discuss, 0 needed more information, 50 found nothing to raise and 0 could not be completed.
 - Alignment of a displaced, angulated finger fracture can affect how well the finger bends and straightens once it heals.
 - 50 reviews found nothing to raise from the information available.

## 8 Important issues to talk about with a doctor
 - Alignment of a displaced, angulated finger fracture can affect how well the finger bends and straightens once it heals.
 - The original X-ray, for comparison is not in your records.
 - A documented treatment and follow-up plan is not in your records.

## 9 Questions for your current doctor
 - What could explain the symptoms I describe (finger pain, swelling, reduced ability to bend and straighten the finger fully, pain in the right index finger, difficulty bending and straightening the finger and swelling in the finger), and what should be checked first?
 - IMG-001 (X-ray image): Near the middle joint of the index finger, the bone outlines appear interrupted, with several separated-appearing bony fragments visible. Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?
 - I could not find the original X-ray, for comparison in my records. Is it available, and what does it show?

## 10 Questions for a second-opinion doctor
 - I could not find the original X-ray, for comparison and a documented treatment and follow-up plan in my records. Are any important results missing before my treatment is judged?
 - I uploaded IMG-001. Could you look at it together with my records and my description, and tell me which parts matter for my care?

## 11 Where this report comes from
 - Your own description of your case (page 1).
 - Your uploaded document 1 (pages 1, 2 and 3).
 - Your uploaded image IMG-001 (page 1).
 - The short explanations of what a test is for come from Agent Jenny's general background list. They are not findings about you.

## 12 What cannot be determined, and safety
 - Agent Jenny can only work from the records and the description you gave. Where they are silent, this report says so and does not fill the gap. It cannot say whether a medicine or a dose is right for you.
 - An image is described only as it appears. A photograph or a scan cannot show what causes what is visible, and Agent Jenny cannot make a diagnosis from one.
 - IMG-001: An X-ray image needs formal reading by a doctor who reads such images.
 - 3 items are missing from your records. They are listed in the section on missing information, with the question to ask for each.
 - This report helps you prepare for a conversation with a doctor. It was made by AI from the information you shared. It is not a diagnosis and not medical advice, and it is not a doctor's opinion. Do not start, stop or change any medicine because of this report. Talk to a doctor who knows you.
 - This report has been marked for review: some of its wording is harder to read than we aim for. A person should check it with you before you rely on it.

## QUESTIONS
 [current_doctor] What could explain the symptoms I describe (finger pain, swelling, reduced ability to bend and straighten the finger fully, pain in the right index finger, difficulty bending and straightening the finger and swelling in the finger), and what should be checked first?
 [second_opinion_doctor] I could not find the original X-ray, for comparison and a documented treatment and follow-up plan in my records. Are any important results missing before my treatment is judged?
 [second_opinion_doctor] I uploaded IMG-001. Could you look at it together with my records and my description, and tell me which parts matter for my care?
 [current_doctor] IMG-001 (X-ray image): Near the middle joint of the index finger, the bone outlines appear interrupted, with several separated-appearing bony fragments visible. Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?
 [current_doctor] I could not find the original X-ray, for comparison in my records. Is it available, and what does it show?
```

### After

```
TOTAL_SECONDS_OFFLINE 1.15

## 1 Your case summary
 - Your records and your own words both mention: pain in the right index finger.
 - Your records and your own words both mention: swelling in the finger.
 - Your records and your own words both mention: difficulty bending and straightening the finger.
 - Your records document right index-finger fracture, and you describe it too.
 - The X-ray report describes a displaced, angulated fracture of the middle phalanx of the right index finger.
 - You uploaded an image: IMG-001 (X-ray image).

## 2 What your records actually show
 - Your records mention: motorcycle accident.
 - Your imaging report states: surrounding soft-tissue swelling is present.
 - Your imaging report states: the degree of interval healing cannot be reliably established without comparison to the original study.
 - IMG-001 is an X-ray image. Image quality is adequate.
 - IMG-001 (X-ray image): Near the middle joint of the index finger, the bone outlines appear interrupted, with several separated-appearing bony fragments visible.

## 3 Your medicines: what the records say
 - You say a doctor prescribed medicines. No prescription is in your records, so the medicines and doses cannot be identified. Their safety, interactions and effect cannot be assessed yet. Your prescriber or pharmacist can confirm what you were given.

## 4 Tests already in your records
 - 4 other test results in your records are not marked by the document as outside the usual range and are not linked to your current problem, so they are not explained here. The documents are still part of your records.

## 5 What is missing, and why it matters
 - The original X-ray, for comparison: not found in your records.
 - A documented treatment and follow-up plan: not found in your records.

## 6 Your symptoms and your current treatment
 - Your symptoms, in your records or your own description: pain in the right index finger, swelling in the finger and difficulty bending and straightening the finger.
 - You say a doctor prescribed medicines after the injury. The prescription is not in your records. So we cannot tell which medicines you were given, or whether they suit you or help, until it is available.
 - You say that treatment was given: prescribed some medicines.

## 7 What the specialist reviews found
 - 51 reviews were asked and 51 completed. 1 raised a material concern, 0 raised a point to discuss, 0 needed more information, 50 found nothing to raise and 0 could not be completed.
 - Alignment of a displaced, angulated finger fracture can affect how well the finger bends and straightens once it heals.
 - 50 reviews found nothing to raise from the information available.

## 8 Important issues to talk about with a doctor
 - Alignment of a displaced, angulated finger fracture can affect how well the finger bends and straightens once it heals.
 - The medicines you were prescribed are not identified in your records.
 - Not in your records: the original X-ray, for comparison.
 - A documented treatment and follow-up plan is not in your records.

## 9 Questions for your current doctor
 - It has been about two weeks since my motorcycle accident, but my right index finger is still painful and swollen, and I cannot fully bend or straighten it. The latest X-ray report describes a displaced, angulated fracture of the middle phalanx of the right index finger. Could you compare it with the original X-ray, explain what it means for how my right index finger will heal and move, and clarify whether my current treatment and follow-up plan are appropriate?
 - I was prescribed medicines after my motorcycle accident, but their names and doses are not in my records. Could you confirm what I was prescribed, what each medicine is for and for how long, and which side effects or interactions I should watch for?

## 10 Questions for a second-opinion doctor
 - Presenting problem: right index-finger fracture after a motorcycle accident (about two weeks ago). Recorded symptoms: pain in the right index finger, swelling in the finger and difficulty bending and straightening the finger. Documented finding (X-ray report): displaced, angulated fracture of the middle phalanx of the right index finger. The report notes that the degree of interval healing cannot be reliably established without comparison to the original study. Medicines were prescribed according to the patient, but no readable prescription is available, so the medicines and doses are not identified. The supplied records do not establish what treatment was given or what follow-up is planned; it should not be assumed.
 - My records describe a displaced, angulated fracture of the middle phalanx of the right index finger, ongoing pain, swelling and restricted movement. The available X-ray report notes that the degree of interval healing cannot be reliably established without comparison to the original study. The records I have do not show what treatment was given or planned. Could you independently assess the fracture alignment, stability and likely effect on my hand function, advise what assessment should come next, and explain whether the current management or any reasonable alternative should be discussed?

## 11 Where this report comes from
 - Your own description of your case (page 1).
 - Your uploaded document 1 (pages 1, 2 and 3).
 - Your uploaded image IMG-001 (page 1).
 - The short explanations of what a test is for come from Agent Jenny's general background list. They are not findings about you.

## 12 What cannot be determined, and safety
 - Agent Jenny can only work from the records and the description you gave. Where they are silent, this report says so and does not fill the gap. It cannot say whether a medicine or a dose is right for you.
 - An image is described only as it appears. A photograph or a scan cannot show what causes what is visible, and Agent Jenny cannot make a diagnosis from one.
 - IMG-001: An X-ray image needs formal reading by a doctor who reads such images.
 - 2 items are missing from your records. They are listed in the section on missing information, with the question to ask for each.
 - This report helps you prepare for a conversation with a doctor. It was made by AI from the information you shared. It is not a diagnosis and not medical advice, and it is not a doctor's opinion. Do not start, stop or change any medicine because of this report. Talk to a doctor who knows you.
 - This report has been marked for review: some of its wording is harder to read than we aim for. A person should check it with you before you rely on it.

## QUESTIONS
 [current_doctor] It has been about two weeks since my motorcycle accident, but my right index finger is still painful and swollen, and I cannot fully bend or straighten it. The latest X-ray report describes a displaced, angulated fracture of the middle phalanx of the right index finger. Could you compare it with the original X-ray, explain what it means for how my right index finger will heal and move, and clarify whether my current treatment and follow-up plan are appropriate?
 [current_doctor] I was prescribed medicines after my motorcycle accident, but their names and doses are not in my records. Could you confirm what I was prescribed, what each medicine is for and for how long, and which side effects or interactions I should watch for?
 [second_opinion_doctor] My records describe a displaced, angulated fracture of the middle phalanx of the right index finger, ongoing pain, swelling and restricted movement. The available X-ray report notes that the degree of interval healing cannot be reliably established without comparison to the original study. The records I have do not show what treatment was given or planned. Could you independently assess the fracture alignment, stability and likely effect on my hand function, advise what assessment should come next, and explain whether the current management or any reasonable alternative should be discussed?
```

Reading the "after" against the requirements:

* Summary: the fracture finding leads; each symptom is stated once (records and own words merged).
* Medication: the report says the medicines were prescribed but cannot be identified, that safety and effect cannot yet
  be assessed, and never that none were prescribed. A readable prescription goes through the unchanged medication-safety
  specialist and the strict medication-review contract (covered by existing fixtures, for example the diabetes case).
* Questions: 3 in total (2 for the treating doctor, 1 for a second-opinion doctor), none repeating a symptom.
* Second opinion: a neutral case summary (also shown above the second-opinion tab on the Questions screen), then one
  request for an independent assessment, stating that the earlier treatment is not established by the records.
* Specialists: 51 asked, 51 completed. With one specialist scripted to never validate, the report says 50 of 51 and
  names it (`test_a_specialist_that_never_validates_is_not_counted_as_completed`).

## 6. Screens

The Report, the Questions screen and the chat all read the one `questions` artifact written by the questions stage, and
the question sections are no longer rewritten by the reading-level pass, so wording cannot differ between screens.
Question status and notes use the existing question-state storage, unchanged. The report is grouped as A what Agent Jenny
found, B what needs attention and why, C medication review, D what remains unclear, E what to discuss next, with the
processing detail in a closed group. New: a "where things stand" board (documented, needs attention, still unclear, and
an honest "N of 51 reviews completed" with a "run the review again" action when some did not finish), a medication
panel (a table only when medicines are actually named, otherwise a plain statement), and a note saying why no chart is
drawn when the records have no repeated, dated results. The timeline, test-trend chart and evidence chips already existed
and are unchanged. **None of the screens was opened in a browser** (you said you will test the UI); they are verified by
unit tests, `tsc`, `eslint` and the production build.

## 7. Unresolved limitations

* No live-provider run: Luna's acceptance of the reasoning parameters, real latency, real cost and the quality of the
  medical reasoning are unverified. The offline fixture cannot show whether High-effort reconciliation chunks of 12 items
  fit in the 8192-token output cap; the rejection log now records the finish reason so a truncation would be visible.
* Recovery for incomplete reviews is a fresh analysis (the existing `startAnalysis`); there is no retry of only the failed
  specialists.
* Question wording is composed deterministically from verified facts. It is specific to the case, but its fracture and
  body-site vocabulary is limited, other cases get plainer phrasing, and no clinician has reviewed the wording.
* In the offline fixture the scripted reading-level simplifier returns nothing, so section 2 (the vision model's long image
  sentence) stays above the reading limit and the report carries the "marked for review" note; the live simplifier pass
  rewrites such sections.
* `max_parallel_agents` 6 needs the Render variable changed by hand and the OpenAI limits confirmed.
* The Supabase CLI stack could not start here (registry rate limit), so `supabase db lint` and `supabase test db` were not
  run; the same SQL ran against a real Postgres instead.
* The vision-model observation in the fixture is a single X-ray image; the wound photograph of the live packet is not part
  of the offline fixture.
