# Review packet: SEVO-SYN-NEU-011

> SYNTHETIC CASE, not a real person. Output below is from the LIVE model (gpt-6-luna) through the production pipeline at commit `0b8cb0c`. Images in this case were not sent to the model in this run.

## Source documents (what Rohini was given)

### note (note)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Neurology note
Patient: A. Khan
Encounter date: 06 Oct 2026
Fictional case history: one seizure on 20 Sep 2026.
Plan: brain scan reviewed.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### mri (imaging_report)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
MRI brain report
Patient: A. Khan
Encounter date: 10 Sep 2026
MRI brain. Study date: 10 Sep 2026.
Findings: No lesion. No mass effect.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### img (image)

_Image (mri): not shown to the model in this run._

## What Rohini told the person

**Summary lines**

1. No written treatment plan or follow-up plan was found.
2. You told us about: one seizure.

**Questions for the doctor**

- should i have a brain mri after the seizure?
- what could be causing my one seizure, and which test should i have?
- do i need a repeat mri to check my progress, and when?
- for my doctor's note dated 06 oct 2026, what should i watch for before my next visit?
- after my scan report dated 10 sep 2026, which follow-up do you advise, and when?
- how long until my one seizure settles, and which signs should worry me?
- which risks should i watch for with my one seizure over the next few weeks?
- do you agree with the treatment for my one seizure, or advise something different?
- which tests would you do to find the cause of my one seizure?
- which tests would you do next for my one seizure, and in what order?

## What each AI specialist found

**general_medicine**
- [high] The record says there was one seizure on 20 September 2026.
- [high] The MRI brain study was dated 10 September 2026. It reports no lesion and no mass effect. This scan was before the seizure date in the record.
- [medium] The records list encounter dates of 10 September and 6 October 2026. The record summary flags these as conflicting dates, but the available details do not show whether they refer to the same encounter.

**neuro_radiology**
- [high] The MRI brain was dated 10 Sep 2026. Its report says there was no lesion and no mass effect.
- [high] The record dates one seizure to 20 Sep 2026, after the MRI. So the MRI was an older scan by the time of the seizure.

**neurology**
- [high] The record says there was one seizure on 20 Sep 2026.
- [medium] The brain MRI was done on 10 Sep 2026, before the recorded seizure. Its findings say there was no lesion and no mass effect.
- [medium] Because the MRI was before the seizure, it does not show the brain's state after that event.

**radiology**
- [medium] The written record says a brain MRI was done on 10 Sep 2026. It reports no lesion and no mass effect.
- [high] The record says one seizure occurred on 20 Sep 2026, after the MRI. So this MRI predates the seizure and may not show the brain's state after it.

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
