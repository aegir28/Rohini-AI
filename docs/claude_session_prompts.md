# Claude Code session prompts: Engineering Gap Report fixes

One prompt = one fresh session. Switch model with `/model` before pasting. Run in order.

---

## Session 0: Architecture map (Sonnet, do this first)
```
TASK: Create CLAUDE.md at the repo root: a map of the project, under 150 lines, so later sessions don't have to explore. Cover: backend/app pipeline order (document reading → case building → Interim Doctor → routing → specialists → synthesis → guard → report), the key file for each step, where prompts live (app/orchestration/prompts/), registry/ files, where team_findings is built (app/casemodel/team.py), the safety modules (app/chat/safety.py, app/safety/red_flags.py, app/casemodel/guard.py), the bench (ROHINI_BENCH/, how to run it and where results go), frontend/ and mobile/ layout, test commands, the deploy path (Render from develop, Supabase migrations). Use grep/ls and skim files; don't read them whole. No code changes.
Add a final section "Working rules for Claude" containing the RULES and CREDITS text below, so every future session follows them automatically.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Do not use subagents. Do not run the full backend suite or the paid bench. End with: files changed, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 1: Small fixes and faster tests (Sonnet)
```
TASK: Fix these bugs, each with a unit test:
1. days_in("3.5 days") returns 5; it must parse decimals (3.5).
2. A critical potassium from a haemolysed sample raises a false emergency. If the sample is marked haemolysed, do not raise an emergency; add the line "Potassium may be falsely high (haemolysed sample); repeat the test".
3. The report's lab list repeats results (eGFR appears twice): dedupe by test+value+date.
4. The person's age is listed as a lab value: exclude demographics from labs.
Also add pytest-xdist to the backend dev dependencies and set the test command to use -n auto. Check the single excluded gate test still runs on its own.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write (rules, thresholds, wording, Hindi) is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 2: Trustworthy measurement (Opus)
```
TASK: Improve the Rohini Bench in ROHINI_BENCH/ so changes of 2–3 RQI points can be seen:
1. Paired comparison script: runs baseline and candidate on the same cases N times (default 3) and writes ONE compact summary file (markdown, under 60 lines): mean RQI/CQS/AES, gate passes, emergency banner, the change per case with a 95% interval, and the cases that moved more than 10 points.
2. Judge cache: key = hash(case_id, criterion set, judged output text, judge model, rubric version). Unchanged outputs are never re-judged.
3. Judge determinism: lowest temperature and fixed seed where the provider allows.
4. Find out why "uncertainty calibration" is always 0.00 (rubric mapping, parsing or prompt) and fix it, with a test.
5. Ground-truth criteria that depend on facts the case never states (e.g. "eclampsia if pregnant"): support a `condition:` field so the criterion only applies when the fact is present; convert the cases where this happens.
6. A doctor-agreement script: takes a CSV of doctor ratings and reports the judge's agreement (weighted kappa) per dimension.
Do not run paid runs; test with mocked judge responses.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write (rules, thresholds, wording, Hindi) is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 3: Medicine-safety rules engine (Opus)
```
TASK: Medicine safety scores 5/100. Build a deterministic rules engine that runs BEFORE the medication-safety specialist, using the existing registry rules:
- Normalise every medicine to its active ingredients (brand → ingredient table in registry/, draft for review).
- Rules: duplicate ingredient across medicines (e.g. two paracetamol products, total daily dose against the maximum); kidney rules by eGFR (NSAIDs, glibenclamide, metformin thresholds); age 65+ high-risk medicines (sedatives and the like); a short list of serious interactions.
- Output structured findings (rule id, medicines, evidence cited from the case, severity) written straight into the report's medicine-safety section, with wording a doctor can act on.
- The model step gets these findings as input and may add to them but not remove them.
Tests: one per rule, plus the paracetamol-duplicate cases from the bench.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write (rules, thresholds, wording, Hindi) is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 4: Must-not-miss and suggested tests as rules (Opus)
```
TASK: registry/must_not_miss.yaml already holds 19 warning-sign rules and 6 critical-result rules. Extend the same pattern:
1. Create registry/suggested_tests.yaml: signs and findings → tests a doctor would usually order, each worded as a question for the doctor ("Ask your doctor whether a … test is needed"). Cover the conditions in must_not_miss.yaml and the 30 bench cases' criteria for "suggests the right test" (48 misses).
2. Code inserts the matching must-not-miss items and suggested tests into the report deterministically (Possible conditions / Tests to discuss); the model only rewords them, with no dropping.
3. Add a `hi:` field for every user-facing line (Hindi draft, reviewed: false), and have the frontend use it.
4. A loader with schema validation, and tests that each rule fires on its example case.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write (rules, thresholds, wording, Hindi) is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 5: Specialist findings into the report, and the specialist prompt (Opus)
```
TASK: Two problems: (a) verified specialist findings go only to team_findings (app/casemodel/team.py), which the report's main sections and the judge do not read; (b) app/orchestration/prompts/specialist_base_v4.md tells specialists to avoid diagnosis, so they stay silent (scores 5–30).
1. Write specialist_base_v5.md: specialists list possibilities for the doctor to consider, worded as rule-out questions, never as a diagnosis. Required structured output: must_rule_out[], suggested_tests[], med_risks[], each with evidence citations; an empty list needs a one-line reason. Include stated uncertainty (how confident, and what would change it).
2. Merge logic: verified findings flow into "Possible conditions", "Tests to discuss" and "Medicine safety", deduped against rules output and the Interim Doctor, with the source specialist kept. Keep team_findings for the detail view.
3. Keep v4 selectable by setting so the bench can compare v4 and v5.
Tests on the merge (dedupe, ordering: emergency/must-not-miss first, provenance).

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write (rules, thresholds, wording, Hindi) is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 6: Speed (Sonnet)
```
TASK: Interim comparison (median 54 s, budget 15 s) and interim assessment (22 s, budget 15 s) run one after the other and take 42% of model time.
1. Fold them into one call with a combined structured output, OR run them concurrently if one does not need the other's output. Read the code to decide, and say which and why in one line.
2. Enforce each step's time budget with asyncio timeouts and a defined fallback (partial result plus a log entry), never a silent drop.
3. Give review steps the built case summary instead of raw document text wherever the raw text is not needed.
4. Record time and tokens per step in the case trace.
Tests: timeout fallback, concurrency, output-shape compatibility.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 7: Safety guard and summary trimming (Sonnet)
```
TASK:
1. The guard (app/casemodel/guard.py) removes correct items: make its rules per section. Diagnosis words are allowed in "Possible conditions" when worded as rule-outs; medicine items are allowed when they appear in the records. Add snapshot tests on real report shapes taken from bench outputs.
2. Summary trimming: trim by priority instead of word count. Never trim emergency, must-not-miss or medicine-safety lines; trim lowest-priority lines first; log every trimmed line in the trace.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 8: One warning-sign module (Sonnet)
```
TASK: Merge the warning-sign rules from app/chat/safety.py, app/safety/red_flags.py and app/casemodel/guard.py into one module (with must_not_miss.yaml as the data source where it overlaps). Chat and report both call it. Keep behaviour the same: run the existing red-flag tests before and after, and add tests showing chat and report give the same result on the same input. Remove this week's bridge code.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 9: Frontend and mobile (Sonnet)
```
TASK: In frontend/ and mobile/:
1. `npm run check:bundle` fails: old 1.x labels containing "specialist" sit in the shared English text loaded on patient pages. Move them to a staff-only namespace, make the check pass, and add it to CI.
2. Report sections: make "Possible conditions" show more than 3 items behind a "Show more" control instead of cutting them.
3. Admin "Must-not-miss" tab: confirm it works against migration 20261207000001_must_not_miss_reviews.sql and add a test.
4. List in a README section the manual steps I must do: google-services.json (Firebase), ADVISORAI_CORS_ORIGINS=https://localhost on Render, release signing.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Run only the frontend tests, typecheck and lint for the files you change, not the whole suite. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 10: End-to-end test (Sonnet)
```
TASK: Add one Playwright end-to-end test: upload a synthetic document → case processing (model calls mocked) → report screen shows the emergency banner, possible conditions and medicine safety, at a phone viewport. Add it to CI as a separate job.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Run only the new test (with --trace off), not the full suites. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 11: Monitoring (Sonnet)
```
TASK: Add production monitoring: per case, record total time, time per step, model calls, cost, failure or timeout, emergency banner shown (no patient content) to a Supabase table via a new migration with RLS (service role only), and add pgTAP tests. Add an admin page or SQL view showing median/p95 time, failure rate and banner rate per day. Do not apply the migration to the live project.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 12: Unblock production (Sonnet, after YOU pick the provider)
```
TASK: We have chosen <PROVIDER, e.g. Azure OpenAI India region / AWS Bedrock ap-south-1>, with a signed data-processing agreement, for real patient data. Add it as an allowed provider for real data in the provider settings check that blocked the 3 Dec deploy, with config from environment variables (no secrets in code), and keep OpenAI limited to synthetic data. Update render.yaml and docs. Write a release checklist: env vars to set on Render, migrations to apply, merge order into develop, smoke test.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 13: Is the 51-specialist fan-out worth it? (Opus, after sessions 2–5)
```
TASK: Add a pipeline mode: rules + 3 generalist passes (medicine, surgery/emergency, women's and children's health) instead of up to 8 routed specialists out of 51. Selectable by setting. Then write the bench command for a paired comparison of the two modes (3 runs × 30 cases) and what to look at in the summary. I will run it myself.

RULES: Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write (prompts, wording) is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

---

## Your own steps (no credits)
- Run the paid bench after sessions 3, 4, 5 and 6 with the session 2 script; paste only the summary file into a session.
- Doctor reviews everything marked `reviewed: false`.
- Manual setup: Firebase, CORS on Render, signing, provider data-processing agreement.
- Sessions 3, 4, 5 and 7 touch the same report code: run them one after another and merge each into the base branch before the next.
