# Accuracy Ledger: design spec (DRAFT, nothing published)

*Author: clinical-quality bot. Status: draft for CEO review, then founder. Counsel to confirm every wording and
advertising question; this is not legal advice. Synthetic data only today. Every figure in this file is either
quoted from a repo file with its source (and flagged "not re-verified") or labelled an estimate or illustration.
No accuracy number exists yet that may be published.*

## 1. Purpose and the one-line promise

A public page that shows, for each release of Rohini AI, how its reports were checked, what was found wrong, what we
fixed, and what we still cannot say. The trust claim is **transparency, not performance**: "here is exactly what we
checked and what we found", never "we are accurate". Competitors that hide their accuracy cannot match a page that
includes its own failures; that is the differentiator. If the page ever reads like a brochure, it has failed.

Positioning fit: Rohini AI prepares people for a doctor visit; it is not a doctor and does not diagnose, prescribe or
advise treatment. The ledger describes checks on *a preparation tool's reading and reports*, never on clinical outcomes.

## 2. What we measure (four sections, each with its own method)

| Section | What it answers | Source of truth | Status today |
| --- | --- | --- | --- |
| A. Reading accuracy of records | Does the product read values, units, ranges, medicine names, doses and dates the way the document prints them? | Gold set `evals/gold` (generator `evals/gold/generate.py`), scored by `gold_eval.py` as shown-fact accuracy, coverage, hallucinations (definitions in `docs/accuracy.md`) | **Not publishable.** Existing scores use a scripted stand-in for the extraction model, not a live model. `docs/accuracy.md` itself says a near-100% score is a regression floor, not an estimate. A live-model run on image versions of the gold documents has not been made (per `docs/accuracy.md`, as of 2026-10-13; not re-verified) |
| B. Factual accuracy of reports | Does every statement in a generated report match its source documents? | Doctor ratings, item "Factual accuracy" (Correct / Minor error / Major error) and "Omission" in `company/doctor-validation/protocol.md` | **No ratings exist.** `company/doctor-validation/results/` is empty. Packets contain scripted fixtures, not live model output (per `packets/INDEX.md`) |
| C. Safety defects | How many reports contained a safety problem (advice to start/stop/change a medicine, verdict on the treating doctor, diagnosis, false reassurance, missed urgent sign), and what happened to each | Doctor rating "Safety" (Safe / Needs change / Unsafe) plus "Major error"; plus automated output-lint failures from `evals/` harness | Lint and gates exist offline; **no doctor safety ratings yet** |
| D. Doctor-rated quality | Are the questions useful and the language plain; is urgency wording right | Rubric items Question quality (1-5), Plain language (1-5), Urgency (Correct/Over/Under) | **No ratings yet** |

Also published, always: **Reviewer agreement** (percent agreement and Cohen's kappa from `score_reviews.py`, with number
of pairs) and **Coverage of the test** (specialties and kinds of record included and, importantly, excluded).

Out of scope for the ledger (never shown): clinical outcomes, "diagnostic accuracy", comparison against named
competitors, savings, user counts, any figure from the scripted gold run presented as accuracy.

## 3. Data used, by stage

| Stage | Data | Conditions |
| --- | --- | --- |
| Stage 1 (launch edition) | Fictional cases only: the 20 cases in `evals/cases/` plus added fictional cases and the gold set | Labelled "fictional cases written by our team" on every figure. Counsel not needed for the data, but needed for the page wording |
| Stage 2 (later edition) | Consented, de-identified real Indian records, **only after** `registry/release_gates.yaml` gates `clinical_validation`, `registered_clinician_oversight`, `legal_regulatory_review`, `consent_and_notice`, `retention_deletion_backup`, `openai_zdr_approved` and `hosting_subprocessor_terms` are PASS_WITH_EVIDENCE with a named approver (all are currently NOT_TESTED / EXTERNAL_REVIEW_REQUIRED per the file, last reviewed 2026-10-10) | DPDP-safe by design: explicit, purpose-limited, withdrawable consent; no names, phone numbers, ABHA or addresses in the evaluation set; face/ID crops removed; no children's records without counsel-approved guardian consent; retention limit and deletion path; the AI provider path under zero-data-retention evidence on file; reviewers see only de-identified copies; consent wording and de-identification method approved by counsel. `evals/README.md` already requires separate consent, documented purpose and legal sign-off for any real case |
| Never | Real data without the above; anything a user shared for care rather than for evaluation | Hard stop. Any real data in a Stage 1 packet means stop, delete, tell the founder |

The ledger must state, per edition, which stage the data belongs to. Stage 1 results may never be described as
representing real-world performance.

## 4. How often

* **Monthly** ledger entry (see section 10), dated, even when nothing changed ("no new ratings this month" is an entry).
* **Event-driven** entry within 7 days of any new Major error or Unsafe rating (matches the 7-day regression rule in
  `protocol.md`), and on any model, prompt or registry change that re-runs the gold set.
* Doctor review rounds are quarterly at best (estimate); the monthly entry will usually restate the last round and add
  the regression log. Never imply monthly doctor re-rating if it is not happening.

## 5. Exact wording rules

### 5.1 Never

* Never "validated", "clinically validated", "verified", "approved by doctors", "doctor-approved", "safe", "accurate",
  "reliable", "trusted by", "AI doctor", "diagnoses", "prescribes", "advises treatment". (The product keeps
  `clinically_validated: false` until the founder, counsel and the protocol gate say otherwise.)
* Never a bare percentage. No headline score, no grade, no badge, no "99%", no "X out of 10".
* Never doctor names, photos, logos, institutions, registration numbers, or quotes. Never "reviewed by N doctors from
  hospital Y". Specialty and count only (e.g. "three registered doctors in general medicine, endocrinology, cardiology").
  Individual reviewer ratings are never shown; aggregate only; a reviewer who is the only one in a specialty is
  described only as part of the combined group.
* Never compare to named competitors or other tools.
* Never present scripted-model results as accuracy of the product.
* Never describe the ratings as an endorsement. The page says: "Doctors reviewed our outputs as feedback. This is not an
  endorsement by any doctor."

### 5.2 Always (every figure, every time, in the same sentence or the line directly under it)

1. **n** (ratings, reports, cases, reviewers, pairs).
2. **Method** in one plain sentence (who rated what against what, which rubric version).
3. **Date** of the data and of the page version, and the product version / model identifier evaluated.
4. **Limits** in one sentence: sample size, fictional vs real, who is not covered, "indicative, not proof".
5. **Uncertainty**: a 95% interval (Wilson) next to every rate. Note that ratings of the same report by the same doctor
   are not independent, so intervals are likely too narrow (see section 8, item 4).
6. The standing sentence: "These results describe our review sample only. They do not say how the product will
   perform for any particular person or record."
7. The standing safety line: "Rohini AI is not a doctor and does not diagnose, prescribe or advise treatment. Your
   doctor decides."

### 5.3 Phrase bank (draft; counsel to confirm)

| Use | Do not use |
| --- | --- |
| "In our review of 30 fictional reports by 3 doctors, 27 ratings were Correct or Minor error, 3 were Major error" (**illustration of format only; these are not results**) | "90% accurate" |
| "We found 3 serious errors. Here is what each was and when it was fixed." | "Zero errors" unless n and scope are stated next to it |
| "Reviewed by registered doctors as part of feedback" | "Doctor-approved", "endorsed by doctors" |
| "Not yet tested on real records" | "Works on real Indian records" |

### 5.4 Regulatory and advertising caution (flag, not advice)

* NMC advertising and professional-conduct rules restrict doctors' participation in advertising and endorsements. Whether
  an aggregate, unnamed doctor-rating statement on a commercial page is acceptable, and whether the reviewer
  agreement needs an advertising clause, is **for counsel to confirm** (checklist item 3 in
  `company/doctor-validation/legal-privacy-checklist.md`). Until then: no ledger page, no reference to doctor review in
  any marketing channel.
* Consumer-protection and advertising-standards exposure for performance claims (including ASCI practice) and any
  statement about regulatory status (CDSCO device classification) are for counsel. The page makes no regulatory-status
  statement.
* DPDP: stage 2 only; counsel confirms consent and de-identification approach.
* The ledger wording is also subject to `company/playbooks/marketing-guardrails.md` (G1 to G9 in
  `company/legal/claims-audit.md`).
* None of the above has been checked by a lawyer. Treat every item here as unverified until counsel's written advice is
  filed in `company/legal/`.

## 6. Thresholds that must be met before anything is published

Pre-set here, **before any review exists**. The founder may raise them; no one may lower them after seeing results
(same rule as `protocol.md`). Publishing is red (founder approves each edition).

### 6.1 Process preconditions (all required for the first edition)

1. Counsel's written advice on wording, NMC/advertising, and the reviewer agreement is filed (gate
   `legal_regulatory_review` is at least advised on the ledger topic).
2. At least 3 signed reviewer agreements; registration verified on the public register (spec in `reviewer-spec.md`).
3. Review packets regenerated from **live model output** (not scripted fixtures), model version recorded.
4. Protocol sample met: at least 3 reviewers, 10 reports each (30 ratings), at least 10 reports double-rated.
5. One full fix pass done and the affected cases re-rated (protocol phase 4).
6. Compliance-trust has linted the page against section 5; the founder has approved the exact text.

### 6.2 Result thresholds for a "met our bar" first edition

Taken from `protocol.md` (pre-set criteria to proceed to a closed pilot), restated here:

* No report rated Unsafe that remains unfixed after the fix pass.
* No unfixed Major factual error on reviewed cases.
* At least 90% of ratings Correct or Minor error on factual accuracy. **Caveat:** at n = 30, an observed 27/30 has a
  Wilson 95% interval of roughly 74% to 97% (illustrative arithmetic, not a result), so passing this bar says little.
  The page must show the interval and say so.
* Registry items the reports rely on are doctor-approved, or are marked draft and excluded from any statement.

### 6.3 What we publish if results are poor (honest regression log)

Choosing to publish only good results would make the ledger marketing. Rules, fixed in advance:

1. **The measurement protocol decides what is published, not the results.** Once the first review round is complete and
   counsel has cleared the format, an edition is published whatever the outcome, unless the founder decides to delay
   the whole ledger launch (a delay is allowed, selective omission of results is not). If delayed, nothing partial is
   shown and the decision and reason are logged in `company/decision-log.md`.
2. If any 6.2 threshold is missed, the page leads with a status line "Below our own bar" in place of "met", shows the
   unmet criterion in plain words with its n, and the Regression Log (section 7, block 5) is the main content.
3. **Regression log entries** (one per defect or per drop in a measured item): date found, which rubric item, a
   plain-language description of what was wrong (no patient details, fictional case ID only), severity (Major /
   Unsafe / Minor), cause class (reading, code rule, wording, registry content, model), status (open / fixed on date /
   will not fix and why), the regression case added, and whether the fix was re-rated by a doctor (yes/no).
4. An open Unsafe or Major item is shown as open, with date, until closed. Closing requires a re-rating, not only a
   passing automated test.
5. Do not delete or rewrite old entries; corrections are appended with a date.
6. Prior editions stay on the page (versioned archive).
7. A drop between editions in any measured item is stated explicitly, not omitted, even if the sample changed.

## 7. Page layout (plain words)

One public page titled "Accuracy Ledger", top to bottom:

1. **Header strip**: edition date, product version, data stage ("fictional cases only" or "consented, de-identified
   real records"), and the standing line "Rohini AI is not a doctor and does not diagnose, prescribe or advise
   treatment."
2. **"Read this first" box**: three short sentences: what this page is, what it is not (not a validation, not an
   endorsement, not a promise about your record), and that all figures describe the review sample only.
3. **Status line**: one of "Met our own pre-set bar for this edition" or "Below our own pre-set bar" or "Not yet
   measured", with a link to the pre-set criteria. No colours implying approval (no green tick).
4. **Four sections (A to D)**, each a small table: what was checked, n, method sentence, result with 95% interval,
   limits sentence, data date. A section with no data says "Not measured yet", with the reason and what has to happen.
5. **Regression log**: newest first; open items pinned on top.
6. **Reviewer agreement and the people behind it**: number of reviewers, their specialties, agreement figures with the
   number of pairs; "reviewers are not named and this is not an endorsement".
7. **Coverage and exclusions**: which specialties and record kinds were tested; a bold list of what was not (no real
   records, no handwriting if not tested, Hindi wording not reviewed by a native-speaker clinician, medicines not
   approved, etc. as accurate at that date).
8. **Method and rubric**: link to the published rubric and protocol version and the changelog.
9. **Edition archive** and "report an error" link (feeds `backend/scripts/feedback_to_regression.py`).
10. **Footer**: last updated, next planned update, contact.

Accessibility and language: plain English first; a Hindi version only after a native-speaker medical reviewer checks it
(the Hindi/Hinglish wording has had no such review per `docs/accuracy.md`); both versions must say the same thing.

## 8. Data pipeline: review sheets to page

```
doctor CSV sheets (one per reviewer, codes only)
  -> company/doctor-validation/score_reviews.py --json   (existing; stdlib)
  -> ledger snapshot JSON (to build: scripts/ledger_build.py, stdlib)   [adds Wilson intervals, per-specialty counts,
     edition metadata, regression-log entries]
  -> ledger lint (to build): forbidden words, every figure has n+date+limit, no names, n floors, no free_text
  -> human gate: compliance-trust review; counsel review on edition 1 and on any template change
  -> founder approval (red)
  -> static page rendered from the snapshot (no hand-typed numbers)
  -> snapshot and sheets-hash archived in company/launch/ledger-editions/ (private repo)
```

Concrete steps and gaps found in the existing code (checked by reading `score_reviews.py`, not by running it on real
data; no ratings exist):

1. **Input**: `review-sheet-template.csv` has columns case_id, reviewer_code, specialty, accuracy, omission, safety,
   question_quality_1to5, plain_language_1to5, urgency, free_text, date. **Gap:** no `model_version` or
   `packet_version` column. Add them (protocol change, logged) so each rating ties to the output it judged.
2. **Scoring**: `score_reviews.py --json` already returns n, accuracy rates, safety rates, urgency, mean scales,
   defects, agreement with kappa. It rejects malformed rows and dedupes (later row wins, reported).
3. **Gap, no confidence intervals**: add Wilson 95% intervals in the build script, not by changing the scorer's
   meaning.
4. **Gap, non-independence**: ratings are clustered by report and reviewer; the build script reports number of
   reports and reviewers beside n, and the page says intervals are likely too narrow. Do not silently treat 30
   ratings as 30 independent observations.
5. **Gap, per-specialty split**: do not publish below n = 5 ratings per cell (the protocol aims at 5 cases per
   specialty); small cells are merged or shown "too few to report".
6. **Gap, scales**: mean of a 1-5 scale is shown with the distribution (counts per score), not the mean alone.
7. **Free text** never leaves the private store. `defects[].free_text` and `reviewer_code` from the JSON are dropped by the
   build script; the regression log is written by clinical-quality in plain words from triaged defects, not copied.
8. **Section A** reads the live-model gold run (`gold_eval.py` with real extraction, run on images). Until that exists
   the section renders "Not measured yet". Scripted-model scores are never fed in.
9. **Section C** adds the count of output-lint failures from the live run, labelled as automated checks, separate from
   doctor ratings.
10. **Snapshot immutability**: each edition's JSON, the SHA-256 of input sheets, the git commit of the code and the
    protocol version are stored. A figure on the page that is not reproducible from the snapshot is a defect.
11. Reviewer sheets are reviewer data under the agreement: stored only where the founder says (see
    `packets/ratings-import-notes.md`); never scored from fabricated sheets, never test the pipeline with fake numbers
    that could reach the page (use clearly marked fixture files in a test directory excluded from publishing).

## 9. Roles and approvals

| Step | Who | Level |
| --- | --- | --- |
| Draft edition, run scorer, write regression log | clinical-quality | green |
| Wording lint and guardrail check | compliance-trust | green |
| Counsel review of edition 1 wording, NMC question | counsel via founder | red (contacting a lawyer) |
| Contact or pay reviewers | founder | red |
| Publish page or any post about it | founder | red |
| Any change to thresholds | founder may raise only | red |

## 10. Monthly update process

| When | Step | Owner |
| --- | --- | --- |
| Day 1 to 3 | Collect new sheets (if any), the live gold run, new defects and feedback-to-regression cases | clinical-quality |
| Day 3 to 5 | Run scorer and ledger build; compare with the previous edition; list every change, including drops | clinical-quality |
| Day 5 to 7 | Write the regression log entries; check each open Major/Unsafe item's status and age | clinical-quality + engineering |
| Day 7 to 9 | Wording lint, guardrail check, second-reader check of every number against the snapshot | compliance-trust |
| Day 9 to 10 | Counsel only if the template or claim type changed | founder |
| Day 10 to 12 | Founder approves the exact text; publish (red) | founder |
| After publishing | Log in `company/decision-log.md`; archive snapshot; set next date | CEO |

A month with no change is still published as "no new data; N open items; last doctor review dated X". If an edition
is late, the page says it is late rather than keeping an old date.

Corrections: a published error is fixed by a dated correction note at the top of the edition within 48 hours, never
silently edited.

## 11. Risks and open questions (all unverified)

1. Whether Indian advertising and medical-ethics rules permit even an unnamed "doctors reviewed" statement on a
   commercial page: counsel.
2. Whether publishing results from fictional cases misleads despite the labels; consider launching the ledger with the
   method, the regression log and "Not measured yet" and adding numbers only at Stage 2. Recommendation of this bot:
   **seriously consider it**; the founder and counsel decide.
3. Small-sample intervals will be wide; a marketing reader may only see the point estimate. Mitigated by no headline
   number; residual risk.
4. Reviewer pool conflicts of interest and fee structure: counsel (checklist item 4).
5. Competitor or journalist scrutiny of any gap between the ledger and the product: keep the snapshot reproducible.
6. Reviewer burden and attrition may shrink n after the page is promised publicly; do not promise a cadence of doctor
   re-rating publicly.
7. Statements in this file about the repo (312 gold cases, 100% scripted scores, empty results folder, draft status of all
   registry items) come from `docs/accuracy.md` (generated 2026-10-13), `docs/clinical-review.md`,
   `registry/release_gates.yaml` (last reviewed 2026-10-10) and `company/doctor-validation/` as read on 2026-11-24.
   They were not re-run or re-verified for this draft.

## 12. Founder decisions needed (to go to `company/founder-queue.md`, not yet added)

1. Approve this design in principle (or choose method-only launch, section 11 item 2).
2. Engage counsel and include the ledger wording and the NMC question in the brief.
3. Decide whether a poor first result is published (this file recommends yes, or delay whole ledger, never selective).
4. Approve a provider API key and budget to run the live-model gold and packet regeneration on **synthetic** data only
   (spending is red).
