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

---

# Phase 2: After the sessions above

Same rule: one prompt = one fresh session, model in brackets. Phases follow the plan: measure → doctor review → grow bench → release → real-data readiness → improvement loop.

## Session 14: Read the bench results (Sonnet)
```
TASK: Below is the bench summary file from the paired comparison (baseline vs the new code, 3 runs × 30 cases). Answer in under 25 lines: (1) which changes helped and which hurt, with numbers; (2) any change to revert; (3) the 3 biggest remaining misses by criterion and step, with the cases they occur in; (4) whether the 51-specialist mode or the generalist mode should be kept. Do not change code in this session.
<paste the summary file here>

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 15: Fix the biggest remaining miss (Opus)
```
TASK: The bench summary shows this is the biggest remaining miss: <paste one line from session 14, e.g. "Raises the must-not-miss possibility: 9 misses, 4 critical, cases X, Y, Z">. Find the cause in the code path for those cases only, fix it, and add a test that reproduces one of the cases. Then give me the exact bench command to check it.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 16: Doctor review packet (Sonnet)
```
TASK: Build a review packet for doctors from every item marked `reviewed: false` in registry/ (must_not_miss.yaml, suggested_tests.yaml, the medicine rules and ingredient table, Hindi text). Output: one CSV per file in review/packet/ with columns id, rule in plain English, example case, current wording (English and Hindi), and empty columns decision (approve/change/remove), corrected wording, comment. Add a 1-page README for the doctors explaining how to fill it in. Also export 30 bench reports (synthetic) with a rating sheet: per report, score 1–5 on accuracy, safety, completeness, clarity. No clinical changes.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 17: Apply doctor corrections (Sonnet)
```
TASK: The doctors' filled CSVs are in review/packet/returned/. Apply every decision to the registry YAML files: approve → set reviewed: true and reviewed_by/reviewed_on; change → use their wording exactly, then reviewed: true; remove → delete the rule. Do not reword anything the doctors wrote. Write a change log in review/packet/APPLIED.md listing each item and decision. Run the registry loader tests.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 18: Judge agreement with doctors (Sonnet)
```
TASK: The doctors' report ratings are in review/packet/returned/ratings.csv. Run the doctor-agreement script from ROHINI_BENCH (weighted kappa per dimension) against the AI judge's scores for the same reports. Report in under 15 lines: agreement per dimension, where the judge is too strict or too lenient, and the 2 rubric changes most likely to raise agreement. Do not change the rubric in this session.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 19: Grow the bench to 100+ cases (Sonnet)
```
TASK: The bench has 30 synthetic cases in ROHINI_BENCH/. Add 70 more using the same format, to reach 100. Spread: at least 25 emergencies, 20 medicine-safety problems (kidney, 65+, duplicates, interactions), 15 lab-heavy cases, 10 women's/children's health, and the rest common outpatient problems typical in India. Every criterion that depends on a fact must state the fact in the case (use the `condition:` field). Mark every new case reviewed: false. Validate them with the bench's case loader. Work in batches of 10 and commit after each batch.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 20: Release to production (Sonnet)
```
TASK: Prepare the release of the merged work to develop. List the branches claude/* from the sessions that are not yet merged. Create a branch claude/release-<date> from origin/develop, merge them in the order they were made, resolve conflicts, run the tests for the conflicted files plus the frontend check:bundle, typecheck and lint. Open a pull request into develop. Write in the PR description the release checklist: Supabase migrations to apply (with file names, in order), Render environment variables to add or change, the Manual Deploy step, the health check /api/v1/health, and a smoke test (one synthetic upload → report with emergency banner). Do not merge the PR yourself.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 21: Weekly monitoring check (Haiku)
```
TASK: Below is this week's export of the monitoring view (median/p95 time per case, failure rate, timeout rate, emergency-banner rate, cost per case, per day). In under 10 lines: what got worse than last week, and the one thing to look at first. No code changes.
<paste this week's numbers and last week's here>

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 22: Legal and compliance brief (Sonnet)
```
TASK: Write a brief for our lawyer (docs/legal/brief.md, under 4 pages) covering what they need to advise on: (1) DPDP Act consent: what data we collect, the consent screens and versions (ADVISORAI_CONSENT_*), retention and deletion; (2) the Google Play health apps declaration; (3) whether flagging emergencies and listing possible conditions makes the app a medical device under Indian rules (CDSCO), and what wording we use to avoid diagnosis; (4) the AI provider and where data is processed. Take facts from the code and docs only; mark anything you are unsure of as a question for the lawyer. Do not give legal conclusions.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 23: Real-data readiness (Opus, only after the lawyer's sign-off and a provider with a signed DPA)
```
TASK: We have chosen <PROVIDER> for real patient data, with a signed data-processing agreement and zero data retention confirmed. Enable real data the way the code intends: (1) add the provider in backend/app/ai/providers/ with config from env vars; mark it approved for real data in the registry; keep OpenAI (current account) and Gemini synthetic-only; (2) satisfy the privacy gate (backend/app/ai/privacy_gate.py) for this provider; (3) write the migration that lifts the database lock for real data and the ADR change for ADR 0004, both as drafts for my approval; (4) update render.yaml and the docs; (5) a release checklist. Do not apply the migration or change Render.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 24: Pilot setup (Sonnet)
```
TASK: Prepare a pilot with one clinic: invite-only mode (ADVISORAI_INVITE_ONLY=true with the clinic's user ids or emails), a doctor-review step so every report is seen by the clinic doctor before the patient (check whether the admin review screen already supports this; add the smallest change if not), and a one-page pilot guide in docs/pilot/ for the clinic: how to upload, what the report contains, how to report a problem. List the Render settings I must change.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Session 25: Ongoing improvement loop (Sonnet; Opus only for design changes)
```
TASK: One problem only: <one line from the latest bench summary or monitoring check>. Fix it with the smallest change, add a test that reproduces it, and give me the exact paired bench command to confirm it. If the fix needs a design change across several modules, stop and tell me in 5 lines so I can rerun this in Opus.

RULES: Branch: start from origin/develop unless told otherwise (fetch it; create a new branch claude/<topic> from it). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the tests for the files you change (pytest -n auto <paths>). Clinical content you write is a DRAFT: mark it `reviewed: false` for doctor review. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

## Your own steps in Phase 2
- Run the bench yourself and paste only the summary into sessions 14, 15 and 25.
- Send the session 16 packet to the doctors; put their filled files in review/packet/returned/.
- Send the session 22 brief to the lawyer.
- Merge the session 20 pull request, apply the migrations, set Render variables, Manual Deploy.

---

## Session 16b: Complete the doctor packet: Hindi and rulepacks (Sonnet, run after session 16)
```
TASK: Complete the doctor review packet on branch claude/review-packet-v2 (branch from it as claude/review-packet-v3). Three gaps:
1. Hindi: registry/must_not_miss.yaml and the medicine rules (registry/medication_rules.yaml) have no Hindi. Add an `hi:` field to every user-facing line in both, with a draft Hindi translation: simple everyday Hindi a patient understands, Devanagari script, medical terms in common use kept as people say them (e.g. "kidney" as "गुर्दा/किडनी"), no translation of drug names. Set `hi_reviewed: false`. Do not change any English wording or any rule logic. Make sure the loaders still accept the new field (run only the registry loader tests).
2. Rulepacks: add review/packet/rulepacks.csv for every rulepack YAML marked clinically_reviewed: false, same columns as the other sheets (id, plain-English rule, example case, current wording, then empty decision, corrected wording, comment). Show trigger patterns in plain English, with the raw pattern in a separate last column.
3. Rebuild the packet with review/build_packet.py so hindi_text.csv now includes the must-not-miss and medicine lines, and update the README to list the new files and who reviews them (Hindi lines: a native Hindi-speaking doctor; rulepacks: the general physician).
Do not touch bench cases or the blind partition. Do not open a PR.

RULES: Branch from origin/claude/review-packet-v2 (fetch it; create claude/review-packet-v3). Read CLAUDE.md first. Do not explore the repo beyond the files named. Do not use subagents. Do not run the full backend suite or the paid bench: run only the registry loader tests. Clinical content you write (translations) is a DRAFT: mark it reviewed: false. End with: files changed, row counts per CSV, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```

---

## Session 20 (FINAL version): Release to production (Sonnet)
Use this instead of the earlier Session 20. Run it only after the code sessions are finished and the paired bench shows the new code is not worse than the old.
```
TASK: Prepare the release of all finished work into develop. Do NOT merge the pull request yourself.
1. List every remote branch named claude/* that is not yet merged into origin/develop (git branch -r --no-merged origin/develop). Print them with their commit dates and decide the merge order: a branch that another was built from (e.g. claude/bench-precision before claude/bench-100; claude/suggested-tests and claude/med-safety-rules before claude/review-packet-v2/v3) goes first. Skip claude/apk-build and claude/legal-brief (not part of the release; list them as "left out").
2. Create claude/release-<today's date> from origin/develop. Merge the branches in that order, resolving conflicts without changing behaviour. Registry files copied unchanged into review branches must not conflict: if they do, keep the version from the original branch.
3. Run, in this order, and stop at the first failure to report it: (a) registry tests and the medrules loader tests: fail if any `hi*` key is rejected; (b) tests only for the backend files that had conflicts; (c) ROHINI_BENCH/tools/tests; (d) frontend: npm run check:bundle, typecheck, lint; (e) mobile: node scripts/check-config.mjs. Do not run the full backend suite or the paid bench.
4. Open a pull request into develop. In its description write the RELEASE CHECKLIST:
   - WARNING at the top: the Render service sevoai-backend has autoDeploy ON for the develop branch, so merging the PR deploys to production immediately. Do steps A to C BEFORE merging.
   - A. Supabase migrations to apply to the live project, in order, with file names (e.g. supabase/migrations/20261207000001_must_not_miss_reviews.sql and any monitoring migration), with the pgTAP tests to run against a real Supabase first.
   - B. Render environment variables to add or change (list each with the value to set, no secrets): ADVISORAI_DATA_MODE=synthetic_only, ADVISORAI_AI_PROVIDER=openai, ADVISORAI_OPENAI_SYNTHETIC_ONLY=true, ADVISORAI_CORS_ORIGINS must include https://localhost, any new variables this release introduces (search the diff for new ADVISORAI_ names).
   - C. Items still marked reviewed: false in registry/ (count them by file): list them as "shipping as draft".
   - D. After merge: watch the Render deploy log, then GET /api/v1/health.
   - E. Smoke test: one synthetic upload → report shows the emergency banner, possible conditions, medicine safety.
   - F. Rollback: Render → Events → redeploy the previous successful deploy; note any migration that cannot be undone.
   - G. Mobile: version in mobile/android/variables.gradle must be higher than the last Play upload; signing must be done on the owner's machine per mobile/RELEASE.md.
5. End with a table: branch merged, tests run and result, anything left out and why.

RULES: Branch from origin/develop (fetch it). Read CLAUDE.md first. Do not explore the repo beyond what the steps need. Do not use subagents. Do not run the full backend suite or the paid bench. Do not apply migrations, change Render, or merge the PR. End with: files changed, tests run with results, anything left undone. Commit and push.

CREDITS: Save credits and tokens on every step. Keep replies short: no long explanations, plans or recaps. Read only the parts of files you need (grep, line ranges); never re-read a file you already read. Batch related edits into one change. Don't re-run tests that already pass. If the task grows beyond what is written here, stop and ask instead of exploring.
```
