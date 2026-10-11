# Final medical-reasoning, report-quality and performance correction (2026-10-11)

Status: software behaviour verified with scripted, offline model answers on the fictional fracture packet, plus a read of
the sanitised production logs of the live run that exposed the problems. **No live model call was made for this change,
and nothing here is clinical validation.** A passing test shows what SevoAI does with the records it is given, not that
a model's medical reasoning is right.

## What the live run showed (production run on the fictional packet, read from stage logs and stored artifacts)

| Finding | Evidence | Cause | Fix |
|---|---|---|---|
| 50 of 51 specialists completed (Anesthesiology) | artifact `reason_code=unsafe_output`; log `violations=1:definitive_diagnosis@text#1` | The output-safety lint rejected one sentence and the specialist ended at once, with no re-ask (every other check had one bounded re-ask) | The lint is now part of the same bounded re-ask (`max_validation_retries`). The lint itself is unchanged and strict; a rewrite that still trips it is `unsafe_output`, not counted as a review |
| The Interim Doctor's reconciliation never happened | `interim_comparison` `unavailable`, `comparison_schema_validation_failed`, 136.6 s | One call had to return a stance for every synthesis item (55+) at HIGH effort; the output budget was spent and the truncated answer was rejected three times | Reconciliation is asked in chunks of 12 items (3 at a time), same model, same HIGH effort, same assessment and execution record in each chunk; a chunk that cannot be answered is reported (`items_unreconciled`, "compared all but N"), never papered over. The gateway now logs why an answer was rejected (finish reason, output tokens, budget; no content) |
| 17 questions, symptoms repeated inside one question | `questions` artifact | `questions.combine` merged the journey's questions with up to 14 + 12 model questions | The journey builds 3-5 questions once; the model is a top-up only below 3 |
| Report and Questions screen worded differently | `report.simplify` rewrote section 9 for reading level | Questions were treated as report prose | Sections 9 and 10 are exempt from simplification and reading grading; every screen reads the one `questions` artifact |

### Stage timings of that live run (seconds, from `stage_timing` logs; one run, one machine)

intake_safety 20 · document_text 109 · fact_extraction 161 · case_structuring 29 · evidence_retrieval 42 ·
interim_assessment 58 · routing 21 · specialist_fanout 21 · specialist_collect 65 · evidence_verification 24 ·
cross_review 24 · interim_review 76 · interim_comparison 137 (failed) · personalized_questions 47 · final_report 119.
End to end: about 22 minutes (16:26:08 to 16:48:12 UTC); the 51 specialist items ran between the fan-out and collect
stages (about six minutes).

### What changed for speed (and what has NOT been measured)

* Facts are extracted from the uploaded documents at the same time (3 at once) instead of one after another.
* The personalised-questions model call is skipped when the journey already produced 3 or more questions.
* The reconciliation runs its chunks 3 at a time and no longer fails whole.
* `limits.max_parallel_agents` 4 -> 6 (and `ADVISORAI_AI_MAX_CONCURRENT_REQUESTS` 4 -> 6 in `render.yaml`): 51 items in 9 waves
  instead of 13. The gateway's own rate limiter and the transient-retry backoff still bound it. **The OpenAI account's
  real rate limits are not verified from this repository; raise the Render variable only to match them.**
* Every specialist item logs `specialist_timing` (status, reason code, duration), alongside the existing `stage_timing`.
* No agent was skipped and no reasoning effort was lowered. No latency figure is promised: the live effect has not been
  measured, because this change was not deployed.

## Model routing (verified from the real call path, with a recording provider)

`tests/unit/test_luna_end_to_end_routing.py` runs the golden case through the shipped registry (`openai` provider),
the real gateway and the real orchestration service and records the `ModelRequest` of every call
(`python backend/scripts/golden_report_dump.py --routing` prints it):

```
AssessmentModelOutput   gpt-6-luna  high    1     (Interim Doctor, independent first pass, before any specialist)
SpecialistModelOutput   gpt-6-luna  medium  51    (all 51 specialists)
ReviewModelOutput       gpt-6-luna  medium  1
ComparisonModelOutput   gpt-6-luna  high    1     (Interim Doctor reconciliation, after every specialist)
FactsModelOutput        gpt-6-luna  medium  2
ImageAnalysisOutput     gpt-6-luna  medium  1
```

Not verified: that the real endpoint accepts these parameters. The adapter sends `reasoning_effort` with a JSON-schema
output format and no tools; the live run's startup log reads `reasoning effort: main=medium api=chat
interim_reconciliation=high critical_floor=medium`. The provider was a recording fake; this is not a live-provider test.

## The golden fixture: before and after (same fictional records, scripted specialists)

`backend/tests/golden_fracture.py` is the fictional motorcycle-accident packet (right index-finger fracture, a blood
count and metabolic panel that are normal and unrelated, an X-ray image, no prescription, no original X-ray, no treatment
plan). Scripted answers are test data.

### Before (code at `644cafa`)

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
 - The short explanations of what a test is for come from SevoAI's general background list. They are not findings about you.

## 12 What cannot be determined, and safety
 - SevoAI can only work from the records and the description you gave. Where they are silent, this report says so and does not fill the gap. It cannot say whether a medicine or a dose is right for you.
 - An image is described only as it appears. A photograph or a scan cannot show what causes what is visible, and SevoAI cannot make a diagnosis from one.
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
TOTAL_SECONDS_OFFLINE 0.86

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
 - You say a doctor prescribed medicines. No prescription is in your records. So we cannot tell which medicines, doses or directions you were given. Their safety, interactions and effect cannot be judged yet. Your prescriber or pharmacist can confirm what you were given.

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
 - The original X-ray, for comparison is not in your records.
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
 - The short explanations of what a test is for come from SevoAI's general background list. They are not findings about you.

## 12 What cannot be determined, and safety
 - SevoAI can only work from the records and the description you gave. Where they are silent, this report says so and does not fill the gap. It cannot say whether a medicine or a dose is right for you.
 - An image is described only as it appears. A photograph or a scan cannot show what causes what is visible, and SevoAI cannot make a diagnosis from one.
 - IMG-001: An X-ray image needs formal reading by a doctor who reads such images.
 - 2 items are missing from your records. They are listed in the section on missing information, with the question to ask for each.
 - This report helps you prepare for a conversation with a doctor. It was made by AI from the information you shared. It is not a diagnosis and not medical advice, and it is not a doctor's opinion. Do not start, stop or change any medicine because of this report. Talk to a doctor who knows you.
 - This report has been marked for review: some of its wording is harder to read than we aim for. A person should check it with you before you rely on it.

## QUESTIONS
 [current_doctor] It has been about two weeks since my motorcycle accident, but my right index finger is still painful and swollen, and I cannot fully bend or straighten it. The latest X-ray report describes a displaced, angulated fracture of the middle phalanx of the right index finger. Could you compare it with the original X-ray, explain what it means for how my right index finger will heal and move, and clarify whether my current treatment and follow-up plan are appropriate?
 [current_doctor] I was prescribed medicines after my motorcycle accident, but their names and doses are not in my records. Could you confirm what I was prescribed, what each medicine is for and for how long, and which side effects or interactions I should watch for?
 [second_opinion_doctor] My records describe a displaced, angulated fracture of the middle phalanx of the right index finger, ongoing pain, swelling and restricted movement. The available X-ray report notes that the degree of interval healing cannot be reliably established without comparison to the original study. The records I have do not show what treatment was given or planned. Could you independently assess the fracture alignment, stability and likely effect on my hand function, advise what assessment should come next, and explain whether the current management or any reasonable alternative should be discussed?
```
