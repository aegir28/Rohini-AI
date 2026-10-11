# Report quality, optional evidence and the five-case regression suite

Status of this work: software behaviour verified with deterministic, scripted model answers. **No live model run,
no clinical validation.** A passing test here is not proof of medical accuracy or safety.

## What changed

| Area | Change |
|---|---|
| Medicine wording | A schedule extracted as a "dose" (`twice daily`) is no longer shown twice ("Metformin tablet twice daily twice daily"). A missing strength stays "not written"; nothing is invented. (`journey.dose_and_frequency`) |
| Conflicting doses | A record conflict now states what each record says ("dose: 500 mg and 1000 mg"), and each conflict is its own question. Before, the values were hidden and the second conflict's question was merged away as a near-duplicate. |
| Question lists | Visit list capped at 10 (was 14), second-opinion list at 6 (was 10); at most 2 "one review raised this" quotes. Questions that differ in a number or named subject are not treated as duplicates. |
| Repeated contradiction | A record-versus-record disagreement already shown once in the records section is not repeated per medicine in the specialists section (the cross-review row itself is untouched). |
| Image claims | A statement built on an image that says what something *is* ("the yellowish area is pus", "the wound is infected") is refused, even if it never says "photo". Hedged wording ("may be discharge") still passes. |
| Evidence optional | A standard review may start with no document if the person's own words are long enough (same 20-character minimum the pipeline uses). Second-opinion comparison still needs the second document. The report states plainly that it rests only on what the person wrote. |
| Public status | The five internal stage labels are gone from the public progress view. It shows one truthful state: *Review in progress*, *Report ready*, *Report ready, with some gaps*, or *We couldn't finish your review*, taken from the run's own status. The "What we did" stage dump is removed. Backend stages and protected diagnostics are unchanged. |

## Measured on the seven existing synthetic fixtures (before -> after)

Scripted reviewers, so these understate what a live run would show.

| Fixture | Items | Words | Questions |
|---|---|---|---|
| diabetes | 60 -> 59 | 962 -> 941 | 16 -> 15 |
| chronic | 55 -> 54 | 867 -> 851 | 17 -> 16 |
| medication_heavy | 62 -> 58 | 1051 -> 949 | 19 -> 15 |
| symptom_heavy / missing_tests / insufficient | unchanged | unchanged | unchanged |
| conflicting | 43 -> 42 | 690 -> 671 | 14 -> 13 |

Duplicate-question pairs (>= 80% shared words) did not change on these fixtures (1, 2, 1, 1, 0, 0, 0). The measured
length reduction is small (0-10%); the large repetition seen in the live Case 4 run (about 100 items) comes from
many real reviewers restating the same point, which scripted fixtures do not reproduce. It has not been re-measured live.

## Five-case regression suite

`backend/tests/regression_cases.py` holds **reconstructed** synthetic cases (the original audit PDFs are not in the
repository); `backend/tests/unit/test_five_case_regression.py` checks them. Against the previous code, 8 of the 30
checks fail; all pass now.

## Not done / open

- Luna: model id, price and image support are unverified; no live Luna call has been made. Gemini stays the runtime provider.
- Clinical review is needed for: how chest pressure with dizziness is ranked against record disagreements in the
  priorities list (the report keeps it visible, but ordering is not clinically reviewed), and the wording of
  every safety statement.
- Readability (third/fourth-grade goal) was not re-measured; live runs measured about grade 7.


## Second pass (source-layer dedupe, OCR, integration)

**Dedupe at the source (`journey.py`, `journey_questions.py`).** A reviewer line that only restates a record fact is
folded into the entry that already says it and its source id is kept there (traceable, not lost); a line with a
negation, an interpretive word ("suggests", "may", "risk"...) or a new point is never folded. Reviewer "not in your
records" lines are capped at 3 after the ranked list and fold into the closing "N more details" entry. Rephrasings
of one contradiction are one entry. Questions that repeat per medicine ("What is the reason for X...") become one
question naming the medicines once there are three or more.

**Safety-priority order.** Within one priority, a point a reviewer rated a *material concern* is listed before routine
record discrepancies and missing details, and is no longer at risk of being cut by the list cap. This orders by the
reviewers' own importance label. It is **not** clinical triage: no new triage rule was added.
*Needs clinician review before clinical release:* (1) whether exertional chest pressure with dizziness should be
escalated by a rule rather than by a reviewer's label (the existing deterministic red-flag gate only covers symptoms
happening *now*: chest pain now, stroke signs, breathlessness at rest, heavy bleeding, self-harm); (2) the wording of
every safety statement; (3) the image-claim refusal patterns.

**Scanned PDFs.** `TesseractOcrEngine` now renders a scanned page locally with poppler (`pdftoppm`, 200 dpi, private
temp dir, deleted at once) and reads it with tesseract; the page number is kept. Without poppler the page is
"unavailable", an unrenderable page is "failed", a blank one "empty": never invented text. `poppler-utils` was added
to `backend/Dockerfile` (not deployed).

**Measured.** On the five reconstructed regression cases (scripted reviewers) the change from commit 886144f is small:
r2 items 55->54, questions 15->14, near-duplicate pairs 3->2; r1, r3, r4, r5 unchanged. The live Case 4 comparison
(items 123->94, words 1983->1645, missing 31->14) is **not a clean measure**: that run had only 36 of 51
perspectives complete because Gemini's daily quota ran out, so fewer reviewer lines existed. No live improvement is claimed.

**Environments.** A local PostgreSQL 16 (pgvector, pgTAP) with a hand-written stand-in for Supabase's roles, `auth`,
`storage` and `extensions` schemas ran all 23 migrations (including the RLS/grant assertions migration), the 230
database integration tests and 393 pgTAP assertions. It is **not** real Supabase: the two Storage-API tests and the
live n8n smoke tests did not run.


## Live n8n smoke test (third pass)

Run against a real n8n 2.35.7 (the version `docs/n8n.md` was verified on; needs Node 24) and the native PostgreSQL
harness (`supabase/native/run.sh`): **19 passed, 5 failed**. The same 5 fail identically on the base commit 427c568, so
they are **pre-existing, not caused by these changes**: the "sampler saw n8n calling the backend" check, a second-opinion
step list that predates the `evidence_retrieval`/`comparison` stages, a registry-size expectation, and three checks that
assume one `fact_extraction` call (it is now called twice, once per source). They need their expectations reviewed;
they were not weakened here. n8n 2.42.6 cannot start in this sandbox (its `isolated-vm` native module fails).

## Stabilization pass (web-only report, evidence-gated medication response)

- **Web-only report.** There is no report PDF: `app/reports`, `POST /runs/{run_id}/pdf` and the frontend download are removed; `test_report_is_web_only.py` and `report-web-only.test.ts` fail if an export path returns. Reading *uploaded* PDF records is unchanged.
- **Presentation order** (frontend groups over the unchanged 12-section wire contract): what matters, key findings, medicines and response, important unknowns, questions/next points; supporting detail collapsed.
- **Medication response** (`orchestration/medication_response.py`, deterministic, no model): outcomes `Evidence suggests improvement`, `No clear improvement documented`, `Potential safety concern requiring clinician review`, `Cannot assess with available information`. A response is assessed only with dated or before/after evidence; pain improvement is never reported as healing; unreadable or missing prescriptions are stated as such and never guessed; no start/stop/change advice.
- **Questions**: at most 5 (hard cap 6) across Interim Doctor, specialists, current-doctor and second-opinion, deduplicated; missing-information items capped at 5; unrelated labs are filtered.
- **Reasoning policy** (`app/ai/reasoning.py`): critical calls use at least `medium` (Interim Doctor reconciliation `high`), with an output-token budget and an endpoint-compatibility check. Higher effort is not evidence of accuracy. The `render.yaml` baseline `none` for simple tasks is unchanged; nothing was deployed, and behaviour of the real model on the chat route is unverified offline.
- Release gates are unchanged; OpenAI ZDR remains an unevidenced owner statement; migration `20261017000001` is not applied.

## Case names

Every case has a visible name, separate from its internal id and pseudonymous code (`code`, e.g. `AC-9F2`); links, permissions and relations all use the id. `app/services/case_title.py` suggests the name at creation from the person's own words through a fixed vocabulary (no model), e.g. `Bike Accident — Finger Fracture Follow-up`; a doubted or negated condition is not put in as a finding, and too little information gives `New Medical Case`. Names, dates of birth and numbers can never appear because only vocabulary terms are used. A repeated name within one person's cases gets a short suffix (`(11 Oct)`, then `(11 Oct, AC-xxxx)`). `PATCH /api/v1/cases/{id}` renames (owner-only, audited, same distinctness rule); the name is read from the case by the list, history, case, analysis, report and second-opinion screens. Cases created before this change keep their stored title. No migration: `cases.title` already existed. Tests: `tests/unit/test_case_names.py`, `src/__tests__/case-names.test.ts`, and a database test in `tests/integration/test_cases_and_documents.py` (runs in CI).
