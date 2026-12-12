# Review packet: SEVO-SYN-NEU-012

> SYNTHETIC CASE, not a real person. Output below is from the LIVE model (gpt-6-luna) through the production pipeline at commit `0b8cb0c`. Images in this case were not sent to the model in this run.

## Source documents (what Rohini was given)

### note (note)

```
SEVOAI | SYNTHETIC TEST FIXTURE
NOT A REAL MEDICAL RECORD
FICTIONAL TRAINING SAMPLE
For software testing only - not for diagnosis, treatment, insurance, or official use.
Neurology follow-up
Patient: T. Joseph
Encounter date: 05 Oct 2026
Fictional case history: stroke on 01 Sep 2026 with weakness of the right hand.
Examination: grip weak in the left hand.
Plan: physiotherapy.
Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)
```

## What Rohini told the person

**Summary lines**

1. Both the right and the left side are named.
2. You told us about: weakness of the right hand, grip weak in the left hand.

**Alerts**

- The records name both the right and the left hand: they may describe different sides.

**Questions for the doctor**

- what could be causing my grip weak in the left hand, and which test should i have?
- what could be causing my weakness of the right hand, and which test should i have?
- how long will recovery take after my stroke, and what should i avoid?
- for my doctor's note dated 05 oct 2026, what should i watch for before my next visit?
- does my doctor's note dated 05 oct 2026 mean i need to change my daily routine?
- how long until my weakness of the right hand settles, and which signs should worry me?
- which risks should i watch for with my weakness of the right hand over the next few weeks?
- do you agree with the treatment for my weakness of the right hand, or advise something different?
- what would make you change course on my weakness of the right hand, and when should i return?
- looking at my doctor's note dated 05 oct 2026 afresh, do you think i need further tests?

## What each AI specialist found

**general_medicine**
- [high] The record says a stroke occurred on 1 September 2026, with right-hand weakness. The visit was dated 5 October 2026.
- [high] The examination also recorded weak grip in the left hand, but it does not say when this began or whether it was still present at the visit.
- [medium] Physiotherapy was listed in the plan. The record does not state what follow-up was planned.
- [high] Weakness in both hands is documented, but the timing and relationship of the left-hand finding to the stroke are unclear. A neurologic perspective may help assess this alongside the broad medical review.

**neurology**
- [high] The record says a stroke occurred on 01 Sep 2026, with right-hand weakness. The visit was dated 05 Oct 2026.
- [high] The exam also notes weak grip in the left hand, but does not say when this began.
- [high] Weakness is recorded in both hands, but only the right-hand weakness is linked to the stroke date. The record does not explain the left-hand finding.
- [medium] The plan lists physiotherapy.

**rehabilitation**
- [high] The record says a stroke occurred on 1 September 2026, with right-hand weakness. At the 5 October 2026 visit, weak grip in the left hand was also recorded.
- [medium] Physiotherapy is listed in the plan. The record does not say whether sessions have happened.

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
