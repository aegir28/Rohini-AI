# Clinical review

Every fact Agent Jenny states by code comes from a reviewed registry in `registry/`:

| File | What it holds | Review unit |
|---|---|---|
| `medicines.yaml` | 311 medicines and brands: generic name, plain purpose, "watch for" line | one medicine |
| `lab_ranges.yaml` | usual ranges by age and sex, units, synonyms (used only when a report prints no range) | one test |
| `red_flags.yaml` | warning signs that need urgent help, per kind of case | one kind of case |
| `case_types.yaml` | urgent text, follow-ups never raised, body map, per kind of case | one kind of case |
| `specialists/<specialty>/pack.yaml` | what the specialty checks, common Indian conditions, warning signs, test knowledge, pitfalls, a question bank; every item cites a named source from `sources.yaml` (51 specialties plus the Interim Doctor) | one specialty pack |
| `medicines.yaml` `clinical`, `interactions.yaml` | class, usual adult dose ranges (checking only), cautions, duplicate groups, interacting pairs; findings become questions for the doctor | one medicine / one pair |

Each item has `status: draft` until a doctor approves it. **Everything is `draft` today: no clinician has reviewed any
item.** Draft items are still used (the wording is already cautious: ranges are said as "compared with usual ranges"; a
medicine that is not in the list says "ask your doctor or pharmacist"), and every draft item that was used shows in the
administrator's quality log. Approved items are the only ones that may be described as reviewed.

## For the doctor (administrators only)

1. Open **Clinical review** (`/admin/clinical-review`). Choose a registry. By default only items waiting for approval show.
2. Read the line. **Approve**, or leave it as draft and tell the team what is wrong.
3. At the bottom, **Rate a sample report**: *Correct*, *Minor error* or *Major error*, with a comment. Only random
   *synthetic* reports are offered; a real person's report is reviewed only when they send it in through "Report an error".
   A rating of minor or major error is turned into a regression case with `backend/scripts/feedback_to_regression.py`
   and marked on the rating.

## For the team

* Approvals are stored in the database (`registry_reviews`) and written back into the YAML files, so they are versioned:
  `ADVISORAI_EVAL_DATABASE_URL=... backend/.venv/bin/python backend/scripts/apply_reviews.py`, then review and commit the diff.
* The accuracy dashboard (`/admin/accuracy`) shows the latest gold-set run and the doctors' ratings per day.
  `backend/scripts/accuracy_report.py --publish` stores a run (`eval_runs`, suite `gold`).
* The gold set and its limits: `evals/gold/README.md` and `docs/accuracy.md`.

## Specialist packs (Round 9)

* Each pack is versioned (`version:`) and starts `draft`. Open **Clinical review -> Specialist packs**, read the pack (scope and the
  number of items), and approve it or tell the team what is wrong. `apply_reviews.py` writes `status: approved` and `reviewed_on`
  into the pack file.
* **Any change to a pack, a medicine fact or a range re-runs the gold set** (the `accuracy-gate` check runs on every pull
  request), including the specialist gold (`evals/specialists/cases.yaml`, five snippets per specialty). A specialist whose
  precision is below 95 % is flagged on `/admin/accuracy`.
* A pack item is background for asking better questions. It is never shown as a fact about the person and never as advice to
  start, stop or change a medicine; a specialist or the Interim Doctor that relies on general knowledge must cite the item id.
