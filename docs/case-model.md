# Case model, rule engine and case report (`case_report.v3`)

Pure code, no model call: `backend/app/casemodel/`. It sits after the existing pipeline stages and adds one optional
stage, `case_report`, whose output is a plain JSON artifact the new report page is drawn from.

```
documents + verified facts + image evidence
   -> classify.py     what kind of document (keyword scoring; never forced)
   -> adapter.py      pipeline artifacts -> SourceDoc / FactIn (verified facts only)
   -> build.py        typed entities with provenance (id, source, doc, page, quote, confidence, extractor)
   -> rules.py        R01-R12: gaps and discrepancies, each with an id, severity and neutral wording
   -> second_opinion  usual practice (as QUESTIONS), which specialist, what to bring   [registry/rulepacks/*.yaml]
   -> questions.py    scored questions: 5 for the current doctor, 5 for a second-opinion doctor
   -> viz.py          chart SPECS chosen from the shape of the data (<= 6; trend needs >= 3 points; never a pie)
   -> report.py       case_report.v3 JSON, four wordings (en / simple / hi / hinglish) from the same facts
   -> guard.py        safety guard; offending items are removed and counted, otherwise the report is blocked
```

## Rules

| Id | Finds |
|---|---|
| R01 | a document dated before the injury or onset the records give |
| R02 | different names, or one document names a person and the others name nobody |
| R03 | the report lists N views, the image shows M |
| R04 | report date and image date differ by more than a day |
| R05 | a test was advised and no result is in the records |
| R06 | medicines are mentioned and no prescription was provided |
| R07 | the image appears to show something the report denies or does not mention (an AI observation, never a diagnosis) |
| R08 | both the right and the left side are named for the same part |
| R09 | a value no person can have, or an unexpected unit (never auto-corrected) |
| R10 | an expected follow-up from a rule pack is not in the records |
| R11 | authenticity: synthetic or sample marking, no signature or stamp |
| R12 | the same test, same day, different values |

Wording never says a doctor or a document is wrong; it says what the records show and leaves the question to a clinician.

## Honesty rules enforced in code

* Only `explicit` entities are shown as facts. An image reading is `ai_observed` (badge "AI observation - needs
  clinician confirmation"); the person's own words are `user_reported`.
* A value the text does not state stays `null`; an unreadable medicine name stays the literal `UNREADABLE`.
* A glucose with no fasting or random label is `not_classifiable`. Reference ranges are the laboratory's printed ones.
* Every claim item carries `evidence` (entity ids). The guard removes any claim without one (target: 0 uncited).
* The vision stage keeps no name: only whether a name is printed, its first letters (at most four), the study date, the
  side marker and the number of views (`image_analysis` prompt v2).

## Safety guard (`guard.py`)

Blocks or removes: verdict or ranking language about doctors, medicine directives and dosing advice (the shared output
lint), a diagnosis no document states, a dose or medicine name that no confident extraction supports, a missing
emergency banner (India 112) when a red-flag symptom is recorded, a missing uncertainty badge, an uncited claim, and any
export / download / print key. Only counts and rule codes are logged, never text.

## Dashboard data and language

`case_report.v3` also carries `lang` (the case's language), `cards` (four summary cards), `bullets` (at most seven one-line
points) and chart specs including `bar_compare` and `donut`. Every card, point and chart element lists the entity ids behind
it so the page can cross-filter. `translate.py` fills Hindi / Hinglish for what rules did not already write. A multi-page
PDF that holds several different documents is split by page kind before the case is built (`adapter.py`).

## Switches

| Variable | Default | Meaning |
|---|---|---|
| `SEVOAI_CASE_REPORT` | `true` | build the `case_report.v3` artifact (non-critical stage; its failure never fails a run) |
| `SEVOAI_SPECIALIST_PLAN` | `policy` | `policy` keeps `registry/orchestration.yaml` (all 51 specialists, the default); `routed` plans the router's top three plus Medication Safety, never more than five |
| `LLM_MODEL_FINAL` / `_EXTRACT` / `_VISION` / `_SPECIALIST` / `_ROUTER` | unset | model per role, validated against `registry/models.yaml` |

## Rule packs

`registry/rulepacks/*.yaml` hold specialty knowledge as data (expected follow-ups, usual practice as questions, which
specialist, what to bring, red flags). **Every pack is engineer-drafted and `clinically_reviewed: false`**; the report
says so next to anything taken from one. A pack must not be marked reviewed without a named clinician.

## API

* `GET /api/v1/cases/{case_id}/results/case-report` - the newest finished run's case report (404 until there is one).
* `GET /api/v1/analysis/{run_id}/case-report` - the same for one run.

Both are owner-scoped (row-level security) and the API sends `Cache-Control: no-store`. There is no export endpoint.

## Evaluation

`python backend/scripts/casemodel_eval.py` scores 20 synthetic cases in `evals/casemodel/<id>/` (`input.json`,
`expected.json`; regenerate 19 of them with `python evals/casemodel/generate.py`). Facts in `input.json` are written by
hand and stand in for the extraction stage, so the scores measure the classifier, case builder, rule engine, chart
selector, question engine and guard, **not** a language model, and the cases were written by the same team that wrote the
rules. Gates: classifier >= 0.95, extraction >= 0.98, uncited claims 0, planted caught 100%, false alarms 0, banned
phrases 0, chart correctness 100%, question relevance >= 0.9. CI runs it on every PR (`.github/workflows/eval.yml`) and
posts the scores as a comment.
