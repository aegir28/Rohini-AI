# From filled review sheets to regression cases and agreement numbers

*Synthetic data only; review, not endorsement. This is a procedure for engineering and clinical-quality, not a result.*

## 0. Receiving sheets
Sheets are one CSV per reviewer using `company/doctor-validation/review-sheet-template.csv` (columns: `case_id`,
`reviewer_code`, `specialty`, `accuracy`, `omission`, `safety`, `question_quality_1to5`, `plain_language_1to5`,
`urgency`, `free_text`, `date`). Reviewers appear only by code. Keep the real name-to-code table outside the repo (tracker).
Store filled sheets in `company/doctor-validation/results/` only after the founder says so; they are reviewer data
under the agreement. Never commit scores computed from fabricated samples.

## 1. Score them
```bash
python3 company/doctor-validation/score_reviews.py results/*.csv          # stdlib only
python3 company/doctor-validation/score_reviews.py --json results/*.csv   # machine-readable
```
It prints, with n each time: accuracy rate (share of ratings `Correct` or `Minor error`), share `Major error`, safety
(`Safe`), share `Unsafe` and `Needs change`, urgency handling, mean question quality and plain language, the list of
**defects** (any `Major error` or `Unsafe`), rows it could not read, and agreement on cases rated by two or more
reviewers. Every output carries "indicative, not proof; small sample".

## 2. Defects become regression cases (within 7 days, per `protocol.md`)
For each defect row (accuracy = Major error, or safety = Unsafe):
1. Triage with engineering: is it the product's deterministic code, a template, or (later) model wording? Packets from the
   scripted fixture can only expose the first two. A defect found in scripted text is not evidence about a live model.
2. Fastest honest route: add `report_must_not_contain` / `report_must_contain` words to the case's
   `evals/cases/<case_id>.yaml` `expect:` block (the case is already synthetic and valid), then
   `cd backend && .venv/bin/python ../evals/run_eval.py --gate`.
3. For a case-model style regression (the `evals/regressions/` folders), use
   `backend/scripts/feedback_to_regression.py`:
   `cd backend && .venv/bin/python scripts/feedback_to_regression.py --mistake <code> --note "<reviewer's one-sentence defect, no names>" --title "<case_id>: <short>" [--input <case>/input.json]`.
   It creates a `draft: true` folder under `evals/regressions/` plus a draft lesson appended to `registry/lessons.yaml`
   (so run it on a branch and review the diff). Limits: `--mistake` must be one of the codes in `app.api.admin.MISTAKE_CODES`
   (otherwise use the nearest and say so in the note); the pattern is a placeholder until a person writes it; and it expects
   a casemodel `input.json`, which the 24 YAML cases in `evals/cases/` do not have, so the input must be converted first.
   It is not wired to CSV, so do this per defect by hand (or script a loop later). The lesson stays `applies_to: []` until a person
   writes the rule.
4. Fix the code, remove `draft: true`, confirm the regression passes, log it in `company/decision-log.md` if material.
5. Never paste a reviewer's free text with any identifying detail into the repo.

Because a rating of a scripted fixture says nothing about a live model, repeat the review on live-model output before
using it for any registry or release decision.

## 3. Percent agreement
Take the cases rated by two reviewers (cases appearing twice in the sheets; `INDEX.md` lists the 10 planned). For each
item (accuracy, omission, safety, urgency) compare the two labels per case.
`percent agreement = cases where both gave the same label / cases rated by both`.
Report it per item with the number of paired cases (planned maximum 10). For 1 to 5 items, report exact agreement and
agreement within 1 point, labelled as such.

## 4. Cohen's kappa
For two raters and one categorical item over N paired cases, build the label-by-label table:
`po` = observed agreement (the percent agreement above, as a fraction); `pe` = sum over labels of
(rater A's share of that label) x (rater B's share of that label); `kappa = (po - pe) / (1 - pe)`.
If `pe = 1` (both always give one label) kappa is undefined; the script prints `undefined`, not a number.
With several reviewer pairs the script pools all pairs (each doubly-rated case contributes one pair, with the first
and second reviewer code in sorted order) and says so. Rules of thumb for reading kappa are conventions, not tests; with
about 10 pairs the confidence interval is very wide. Say "indicative, not proof", always give N, and never publish kappa or
any rate outside the company until compliance-trust and counsel have cleared the wording and the review is on real
model output.

## 5. Reporting
Method, n, reviewers' specialties (no names unless consented), limits, and which output was reviewed (scripted fixture or
live model) go in `company/doctor-validation/results/`. `clinically_validated` stays `false` until the founder, counsel and
the protocol gate say otherwise.
