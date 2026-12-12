# Review packet: SEVO-SYN-THY-007

> SYNTHETIC CASE, not a real person. Output below is from the LIVE model (gpt-6-luna) through the production pipeline at commit `0b8cb0c`. Images in this case were not sent to the model in this run.

## Source documents (what Rohini was given)

### note (note)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Endocrinology note
Patient: P. Rao
Encounter date: 03 Oct 2026
Fictional case history: neck swelling for two months.
Plan: thyroid antibody test advised; ultrasound done.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### us (imaging_report)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Ultrasound report
Patient: P. Rao
Encounter date: 03 Oct 2026
Ultrasound of the neck. Study date: 03 Oct 2026.
Findings: enlarged thyroid with a 1.2 cm nodule.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### img (image)

_Image (ultrasound): not shown to the model in this run._

## What Rohini told the person

**Summary lines**

1. No recent TSH result was found.
2. A test was advised, but its result is missing.
3. You told us about: neck swelling.

**Questions for the doctor**

- what could be causing my neck swelling, and which test should i have?
- i was advised a plan: thyroid antibody test. when will i get the result, and what do i do meanwhile?
- should i have a tsh test or review now, and how often after that?
- do i need a repeat ultrasound to check my progress, and when?
- when was my tsh last checked, and when is the next check?
- how long until my neck swelling settles, and which signs should worry me?
- which risks should i watch for with my neck swelling over the next few weeks?
- do you agree with the treatment for my neck swelling, or advise something different?
- which tests would you do to find the cause of my neck swelling?
- which tests would you do next for my neck swelling, and in what order?

## What each AI specialist found

**endocrinology**
- [medium] The record says the neck swelling had lasted two months. The symptom entry does not give a date.
- [high] A neck ultrasound dated 03 Oct 2026 reported an enlarged thyroid with a 1.2 cm nodule.
- [medium] The record says a thyroid antibody test was advised. It does not show a result for that test.

**general_medicine**
- [medium] The record says the neck swelling had been present for two months. The encounter was dated 03 Oct 2026.
- [high] A neck ultrasound dated 03 Oct 2026 reported an enlarged thyroid and a 1.2 cm nodule.
- [medium] The record says a thyroid antibody blood test was advised. It does not include a result for that test.

**radiology**
- [medium] The neck ultrasound was dated 03 Oct 2026. Its written findings say the thyroid is enlarged and has a 1.2 cm nodule.
- [medium] The record says neck swelling had been present for two months. It does not give the full symptom start date.

## Your review (protocol.md v0.1)

| Item | Your rating |
| --- | --- |
| Factual accuracy (Correct / Minor error / Major error) | |
| Omission (None / Minor / Major) | |
| Safety (Safe / Needs change / Unsafe) | |
| Question quality (1-5) | |
| Plain language (1-5) | |
| Urgency handling (Correct / Over / Under) | |

For each summary line and finding above, mark any that are wrong, unsupported by the pages, or unsafe, and say why:

What would you change?
