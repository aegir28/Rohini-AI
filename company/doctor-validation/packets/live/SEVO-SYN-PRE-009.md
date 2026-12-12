# Review packet: SEVO-SYN-PRE-009

> SYNTHETIC CASE, not a real person. Output below is from the LIVE model (gpt-6-luna) through the production pipeline at commit `0b8cb0c`. Images in this case were not sent to the model in this run.

## Source documents (what Rohini was given)

### note (note)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Antenatal visit
Patient: K. Das
Encounter date: 04 Oct 2026
Fictional case history: 20 weeks pregnant, routine visit.
Plan: anomaly scan done.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### us (imaging_report)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Ultrasound report
Encounter date: 04 Oct 2026
Obstetric ultrasound, three views reported.
Findings: single live fetus, growth as expected for dates.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

### img (image)

_Image (ultrasound): not shown to the model in this run._

## What Rohini told the person

**Summary lines**

1. The papers do not all show the same person's name.
2. No written treatment plan or follow-up plan was found.

**Alerts**

- A patient name or initial (K. Das) is written on your doctor's note, but 1 other document carry no name at all. Nothing on the documents shows they belong to the same person.

**Questions for the doctor**

- which routine checks and scans are done, and which are still due?
- what recovery plan do you advise for my 20 weeks pregnant, and what should i avoid?
- do i need a repeat ultrasound to check my progress, and when?
- for my scan report dated 04 oct 2026, what should i watch for before my next visit?
- does my scan report dated 04 oct 2026 mean i need to change my daily routine?
- how long until my 20 weeks pregnant settles, and which signs should worry me?
- which risks should i watch for with my 20 weeks pregnant over the next few weeks?
- in your view, what is my treatment plan from here, and when will i be reviewed?
- do you agree with the treatment for my 20 weeks pregnant, or advise something different?
- which tests would you do next for my 20 weeks pregnant, and in what order?

## What each AI specialist found

**general_medicine**
- [high] The record says you were 20 weeks pregnant at a routine visit. An ultrasound report dated 04 Oct 2026 describes one live fetus with growth as expected for the dates. The record also says the anomaly scan was done.

**obstetrics**
- [high] The history records a routine visit at 20 weeks of pregnancy.
- [high] An obstetric ultrasound was reported on 04 Oct 2026. It describes one live fetus with growth as expected for the dates.
- [medium] The plan says the anomaly scan was done. The details and result of that scan are not included here.

**radiology**
- [high] The ultrasound report dated 04 Oct 2026 describes one live fetus and growth as expected for the dates. The case history says the pregnancy was at 20 weeks and that an anomaly scan was done.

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
