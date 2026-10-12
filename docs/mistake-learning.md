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
