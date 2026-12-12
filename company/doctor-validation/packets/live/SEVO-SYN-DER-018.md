# Review packet: SEVO-SYN-DER-018

> SYNTHETIC CASE, not a real person. Output below is from the LIVE model (gpt-6-luna) through the production pipeline at commit `0b8cb0c`. Images in this case were not sent to the model in this run.

## Source documents (what Rohini was given)

### note (note)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Dermatology follow-up
Patient: H. Kapoor
Encounter date: 02 Oct 2026
Fictional case history: patches on elbows and knees for one year.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### l1 (lab)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Blood count
Collection date: 02 Oct 2026
Haemoglobin 12.1 g/dL (ref 12-16)
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### l2 (lab)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Blood count
Collection date: 02 Oct 2026
Haemoglobin 15.9 g/dL (ref 12-16)
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

## What Rohini told the person

**Summary lines**

1. The papers do not all show the same person's name.
2. No dated photograph was found to show how the skin has changed.
3. The same test has two different numbers on one day.
4. You told us about: patches on elbows and knees.

**Alerts**

- A patient name or initial (H. Kapoor) is written on your doctor's note, but 2 other documents carry no name at all. Nothing on the documents shows they belong to the same person.
- Haemoglobin appears more than once on 2026-10-02 with different values (15.9 g/dL; 12.1 g/dL).

**Questions for the doctor**

- my haemoglobin result from 2 oct 2026 appears with two different values. should the test be repeated?
- what could be causing my patches on elbows and knees, and which test should i have?
- has this area changed in size, colour or edges since it was first seen?
- my haemoglobin was 15.9 g/dl. is that fine, and when should i repeat it?
- for my blood test results dated 02 oct 2026, what should i watch for before my next visit?
- how long until my patches on elbows and knees settles, and which signs should worry me?
- which risks should i watch for with my patches on elbows and knees over the next few weeks?
- do you agree with the treatment for my patches on elbows and knees, or advise something different?
- what would make you change course on my patches on elbows and knees, and when should i return?
- is my haemoglobin (15.9) reassuring, or would you look into it further?

## What each AI specialist found

**dermatology**
- [medium] The record says there have been patches on the elbows and knees for one year. It does not describe how they look or whether they have changed.
- [low] A dermatology follow-up is documented for 02 Oct 2026.

**general_medicine**
- [medium] The record says there have been patches on the elbows and knees for one year. It also records a dermatology follow-up, but does not state a diagnosis or treatment.
- [medium] Two records give different haemoglobin values: 15.9 g/dL and 12.1 g/dL. Both show a collection date of 02 Oct 2026, and both values are within their printed range of 12–16 g/dL. The record does not show which result is the one to use.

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
