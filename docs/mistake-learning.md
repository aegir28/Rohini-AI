# Learning from mistakes: regressions, lessons, quality checker, re-analysis

Status: verified with scripted model answers and synthetic data. **No live model run, no clinical validation.** The
fever case (SEVO-REG-FEVER-001) is a synthetic reproduction; the original files were not available.

## Standing rule
When a bad output is reported: (1) add a regression case and a lesson, (2) fix it, (3) prove the case passes.
`backend/scripts/feedback_to_regression.py` turns an administrator's report into a draft case and lesson.

## Pieces
| Piece | Where | What it does |
|---|---|---|
| Regression library | `evals/regressions/<ID>/` (`regression.yaml`, `input.json`) | Expected items and forbidden outputs per case. `draft: true` cases are skipped. Run `python backend/scripts/run_regressions.py`. CI job `regression library` (`.github/workflows/regressions.yml`) runs all of them on every PR; mark it required in branch protection. |
| Fixed rules (code, unit-tested) | `casemodel/{labs,namematch,illness,classify,advice}.py` | Lab ranges and units (incl. lakh/µL, thousand/µL, cells/cumm, /cmm), name matching, day-of-illness maths, document-type classification, who-to-see decided from the whole case. |
| Lessons | `registry/lessons.yaml` | Short rules, each linked to a regression case, injected at run time into specialist and Interim Doctor prompts. |
| Quality checker | `casemodel/quality.py` | Runs before any report is shown: false abnormal/impossible values, false name conflicts, unsupported specialist or test suggestions, false "missing" claims, duplicates, empty bullets, unnamed counts, and every question rule (never ask the doctor to review a document, no internal ids, max 25 words, specific to the case). It drops or replaces the offending item and writes a `quality_log` artifact. The person never sees it. |
| Admin tools | `POST /admin/error-reports`, `GET /admin/error-stats`, `GET /admin/error-reports`, `POST /admin/reanalyze`; frontend "Report an error" button and `/admin/errors` | Admin only (`ADVISORAI_ADMIN_USER_IDS`); everyone else gets 404. |

## Re-analyse
- Button on every report, or type "re-analyse" / "reanalyze" in the case chat. Optional note (max 1000 characters)
  is added as user-reported information for all specialists and the Interim Doctor.
- **Quick** reuses the stored reading of documents and images (`document_text`, `image_evidence`, `facts`,
  `extraction_stats`, `document_issues`) and re-runs specialists, Interim Doctor, questions and report.
  **Full** reads everything again. Automatic = quick, unless files were added since the last run.
- Each run is a version (v1, v2, v3); the newest shows by default and older ones can be opened. A short "What changed"
  list (plain words) is stored with each new version.
- Every re-analysis uses the current lessons, rules and quality checker. Same animation and language choice as a first run.
- Database: migration `20261020000001_reanalysis_and_error_reports.sql` (additive; rollback in `supabase/rollback/`).

## Round 6: what Agent Jenny finds itself, simple explanations, downloads, the right analysis per case

Regression cases added first (standing rule), lessons L017-L019: `SEVO-REG-FEVER-002` (nothing typed: symptoms come from
the prescription's C/O line, the lab's clinical history and the temperature), `SEVO-REG-DM-001` (a long-term case, three
HbA1c values) and extra expectations on FEVER-001 and ACC-001. `backend/tests/unit/casemodel/test_feedback_round.py` covers the rest.

| Piece | Where |
|---|---|
| Reviewed lists | `registry/abbreviations.yaml` (C/O, H/O, URTI, BD/TDS, x 3/7 ...), `registry/explanations.yaml` (symptoms, tests with real-life examples, medicines, conditions, status words, in English, Hindi and Hinglish), `registry/analysis_profiles.yaml` (item profiles and case profiles) |
| Symptoms | `casemodel/symptoms.py`: from complaint lines, clinical history, vitals and the person's words; merged into one with the longest duration; negation and left/right respected |
| What doctors usually consider | `casemodel/conditions.py`: the Interim Doctor's `possible_conditions` (prompt `interim_assessment` v3) when the whole case supports them, else a code baseline needing two separate signals; max 4; no rare or frightening condition unless a record names it; no neurology without a red flag; the guard blocks "you have X" |
| Prescription and test cards | `casemodel/cards.py`: purpose, how to take, course end and finished, vitals, what the doctor wrote and whether symptoms still fit, follow-up passed; one card per test with a colour and a word, what it measures, what it means, the day-of-illness reasoning for infection tests and the trend of repeated tests |
| Right analysis | `casemodel/profiles.py`: case types (infection, injury, long-term, pregnancy, heart, child, skin, mental health, post-surgery, general; combined when more than one) choose the sections and their order; every specialist's prompt carries the case type |
| Simple view | the report page shows only results, in this order: In short, Your symptoms, What doctors usually consider, Your prescription, Your test reports, What to do next, Questions, When to get help urgently. Everything else sits behind "Show how Agent Jenny checked this" (closed by default, remembered) |
| Download | a small menu on the report page opens the print view (`/cases/<id>/print`, light theme, the chosen language); the browser's "Save as PDF" makes the file. Administrators also get "Download full analysis". Every download is logged (`report_downloads`, migration `20261021000001`). The earlier "no PDF, printing off" rule is replaced by this |

Not done: no live model run was possible (no key in the sandbox); the Hindi and Hinglish glossary lines have not had a
native-speaker medical review.

## Round 7: every report is short, simple and easy to read (for ANY case)

Global rules, not fixes for one case (`backend/app/casemodel/brief.py`; lessons L020-L025; regression cases
`SEVO-REG-FEVER-003` (the "too long / noisy" fever report, 26 results, four medicines, first-person symptoms),
`SEVO-REG-PREG-001`, `SEVO-REG-HEART-001`, `SEVO-REG-KID-001`, each with several documents, and `limits: true` on every
regression case). `backend/scripts/make_brief_cases.py` writes the four new inputs.

| Rule | Limit or behaviour |
|---|---|
| In short | at most 4 lines, about 15 words each |
| Your symptoms | one plain line each, at most 8, grouped by body area, no "Other" group, no first-person sentence, overlapping symptoms merged ("Weak and tired"), a frequency word (all the time, daily) only if a source used it |
| What doctors usually consider | at most 3: name, one "why" line (15 words), one "how to check" line (12 words) |
| Your prescription | the course status once, then one line per medicine: "Name dose: what it is for; how to take it; until when" (a medicine on two prescriptions is one line); an unreadable medicine is counted and mentioned once |
| Your test reports | only results that need attention, one line each with a real-life example, then "All your other N results are normal."; imaging and ECG: one line for the main finding; the full lists are inside "Show how Agent Jenny checked this" |
| Never shown by default | "cannot be judged", "not classified", "unknown", "not enough information", "N/A": if it matters it is one question for the doctor |
| Next steps | at most 3; questions 5 + 5, each at most 20 words |
| One timeline | the day maths of the illness decides; a symptom of about the same length gets the same number of days, always in days (never "2 weeks" next to "19 days") |
| Length | about two phone screens for a typical case (median about 300 words), never more than 450 words whatever the number of documents |
| Title | after a review Agent Jenny names a case it named itself from the main problem and date ("Fever and cough (13 Oct)"); a title the person chose is kept (`cases.title_source`, migration `20261022000001`) |

The final checker (`brief.violations` / `brief.enforce`, called by the report builder for every report, language and
re-analysis) shortens, merges or fixes what it finds and writes the codes to the administrator's log only. The same
document feeds the screen and the PDF, so both are short. `interim_assessment` prompt v4 asks the Interim Doctor for the
same limits. Not done: no live model run was possible (no key in the sandbox).

## Round 8: facts by code, read twice, verified, measured

The fever case that was re-analysed (`SEVO-REG-ACC-002`, lessons L026-L030) showed errors a rule for that case would not
stop: a CRP missing from the results, a kit "Internal control line" counted as a test, "cannot be judged" for results with no
printed range, dextromethorphan described as loosening phlegm, a lost medicine, changed symptom wording, an ECG gap and
chest-pain advice in a fever case. The general fixes:

| Mistake | General fix |
|---|---|
| A result the model skipped | `crosscheck.py`: the code's reading of the text (`labparse.py`) is compared with the model's facts; a parser-only result is kept |
| A comment or kit line counted as a test | `labparse.py`: comments are notes, kit control lines are hidden (also if the model returned them) |
| "Cannot be judged" | `ranges.py`: the printed range in any layout, else the reviewed usual range ("compared with usual ranges"), else no label |
| A word or index result | the lab's own word (NEGATIVE) decides |
| Wrong medicine purpose | `registry/medicines.yaml` (311 medicines and brands); `grounding.py` overwrites a purpose from the list |
| Two readings disagree | the field is `unreadable`, never shown as a fact, counted and said once |
| A shown number the records do not contain | `grounding.py` removes the sentence and logs it for the administrator |
| Counts that differ between sections | one list (`cards.latest_labs`) feeds the summary, the details and the cards; `grounding.py` rewrites a wrong count |
| Gaps, urgent text and body maps for the wrong kind of case | `registry/case_types.yaml`, `registry/red_flags.yaml` |
| Tests "pending" that were only suggestions | pending = tests a document says were ordered; suggestions are things to ask about |

Every report is also measured on the gold set (`evals/gold`, `docs/accuracy.md`); a gold scenario is added for each new kind
of mistake, and CI blocks a change that lowers accuracy or introduces a hallucination.

## Round 9 lessons

| Lesson | Regression case | What was wrong |
|---|---|---|
| L031-L034 | SEVO-REG-ACC-003 | Absolute counts called High because the range was in another unit; RBC called Low; CRP missing; "8 of 26" naming two; every symptom "occasional"; a lost fifth medicine |
| L035 | SEVO-REG-ACC-004 | A "Reference ranges" table at the end of a report was read as extra results |
| L036 | SEVO-REG-ACC-004 | "TDS x 3 days" lost its duration when a dose came first in the line |
| L037 | SEVO-REG-ACC-004 | "Abs. Lymphocytes" was not recognised as the absolute count |
| L038 | SEVO-REG-ACC-004 | Hinglish symptom words and "morning and night" were ignored |
