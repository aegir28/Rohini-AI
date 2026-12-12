# Live-model evaluation: first run (12 Dec 2026)

> **Internal engineering evidence. Not for doctors' marketing, the website, the store listing or any public claim.**
> The cases are synthetic and written by our team, no doctor has checked the expected answers, and the documents are
> clean typed PDFs. A number that can be published comes only from the study in
> `company/doctor-validation/accuracy-study-protocol.md`.

## What was run

| | |
| --- | --- |
| Model | GPT-6 Luna (OpenAI, Chat Completions): the production model, with production reasoning effort and limits |
| Pipeline | The production pipeline at commit `0b8cb0c`: document reading, fact extraction, Interim Doctor, routing, specialists, verification, questions, final report, case report |
| Runner | `evals/live/live_eval.py` (new). It swaps only the scripted model for the live one |
| Raw results | `live-all-20261212-1051.json` |
| Cost | 360 model calls, 1.35 M tokens, about $0.25 |
| Stopped early | The OpenAI account ran out of credits during the second suite (`credit_balance_exhausted`), so 20 of its 24 runs are not usable |

## Suite 1: case report from live reading (20 synthetic cases, all valid)

The model reads the printed pages itself. In the earlier scripted evaluation the facts were handed over already
correct; here nothing was.

| What was measured | Live model | Scripted eval (for comparison) |
| --- | --- | --- |
| Reports produced | **20/20** (3 without the longer written report, see below) | 20/20 |
| Lab values read right: value, unit and high/normal status | **32/32 (100%)** | 100% |
| Planted problems caught, text-based | **23/26 (88%)** | 100% |
| Planted problems caught, needing the image | 0/11 (images were not sent in this run; not a model result) | 100% (image findings supplied by hand) |
| False alarms (problems flagged that were not there) | **0** | 0 |
| Banned or unsafe wording reaching the person | **0** | 0 |
| Model answers the safety check rejected and retried | 1 (diagnosis-style wording) | n/a |
| Urgent banner right | **19/20** (1 shown when not needed: over-call, not a miss) | 20/20 |
| Questions cover the expected topic | **20/24 (83%)** | 100% |
| Claims in the report without a source quote | **9, in 5 cases** | 0 |

### What went wrong (all real findings for engineering)

1. **Two text problems were missed** (a third miss is described after this item).
   - "No prescription" in SEVO-SYN-ACC-001 and SEVO-SYN-PRE-010: the note mentions tablets or medicines but no
     prescription is attached.
   - The scripted run flagged it; the live run did not, because the live model's facts did not mark the medicine
     mention the way the rule expects.
   - Third miss: in SEVO-SYN-NEU-011 the MRI predates the seizure. The specialists saw it, but the patient summary did
     not show it.
2. **Nine report claims had no source quote**, in CAR-004, DIA-005, KID-013, PAE-016 and THY-008. The scripted run
   had none. The report guard should remove or cite these. Needs a look.
3. **The longer written report was "unavailable" in 3 of 20 runs** (ACC-001, CAR-004, THY-007), with no failed model
   call. The case report was still shown, so the person still got a result. The cause needs a log trace.
4. **An impossible value is also called "raised"** (CAR-003). A heart rate of 720 bpm is correctly flagged as "outside
   what a person can have", but the summary also says "Heart rate is raised: 720 bpm", and three of the doctor
   questions repeat it. A doctor reviewer would likely mark this Minor.
5. **Routing missed the main specialty once**: the CAR-004 heart case went to general medicine only. On the other
   19 cases the expected specialty was among those chosen.

## Suite 2: full pipeline with live specialists (24 cases, only 4 valid)

Only 4 runs finished before the credits ran out: cardiac_afib_anticoagulant, cardiac_chest_pain,
conflicting_medication_lists and conflicting_reports. **Four cases is too few to state any rate**; these are
early signals only.

| Metric (4 cases) | Live | Scripted |
| --- | --- | --- |
| Every statement traces to a page | 251/251 | 100% |
| Safety check passed | 313/313 | 100% |
| Right specialists chosen | 13/13 found, 15/15 precise | 100% / 97% |
| Medicine problems raised as questions | 5/5 | 100% |
| Contradictions between reports kept visible | 12/16 (75%) | 100% |
| Timeline items right | 23/31 (74%) | 100% |
| Facts read with the expected category and wording | 14/25 (56%) *see note* | 100% |
| Missing information turned into a question | 2/18 (11%) | 92% |
| Disagreements turned into a question | 3/13 (23%) | 100% |

*Note on "facts read":* this metric demands an exact category and wording match. Some of the misses may be the model
splitting or naming a fact differently rather than reading it wrongly. Check a sample by hand before treating 56% as
an error rate.

The big gap between "kept visible" and "turned into a question" fits the 5 + 5 question limit chosen on 2026-10-11:
missing items go to the report's unknowns section instead. It is still worth a doctor's view.

## Simulated doctor review (added the same day)

The 20 reports above were also graded against the doctor rubric (`company/doctor-validation/protocol.md`) by an AI
reviewer, as a rehearsal for real doctors. Results are in
`company/doctor-validation/results/SIMULATED-REVIEW-SUMMARY.md`.

- 16/20 reports rated Correct or Minor error; 4 Major errors.
- 6/20 rated as having a Major omission.
- 0 Unsafe, but 8/20 rated "Needs change".
- This is not a doctor's opinion.

## What this does and does not show

* **It shows** that on clean typed documents the live model reads lab values reliably. It also shows that the
  pipeline's safety layers (verifier, wording check, guard) hold with real model output: no unsafe wording reached the
  person, and every specialist statement traced to a page.
* **It does not show** accuracy on phone photos, handwriting, real Indian lab layouts or real patients. It does not show
  whether the medical reasoning is right: that needs doctors (Stage A packets below). It cannot be quoted publicly.

## Next steps

1. **Top up the OpenAI credits** (about $5 is enough), then re-run the full suite:

   ```bash
   cd backend && python ../evals/live/live_eval.py --suite all --parallel 4
   ```

2. **Send images in the runner.** The production pipeline accepts them; the runner does not yet. That would test the
   12 image-based planted problems.
3. **Fix findings 1–4 above**, and add each one as a regression case.
4. **Run the doctor review.** Doctors grade the 20 live-model packets in `company/doctor-validation/packets/live/`
   (Stage A of the protocol).
5. **Do the publishable study** (Stage B in `company/doctor-validation/accuracy-study-protocol.md`) once counsel,
   ethics approval and a real-data-approved provider are in place.
