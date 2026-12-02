# Data export scope: what `GET /me/data-export` contains

Status: implemented in `supabase/migrations/20261201000002_v2_security_followups.sql`.
**Owner / legal decision, flagged:** the line drawn below is an engineering default, not legal advice. The product owner (and
whoever advises on the data-protection duty to give people "a copy of their personal data") should confirm it before launch. If
the answer is "export more", it is a one-function change (`export_my_data`), see "Changing it".

## Decision

The export contains **the person's own data**. It does **not** contain **the internal workings of the analysis system**.

Included (all selected by the caller's own id only):

- account, profile, people (family profiles), patients, cases, documents and their pages (metadata and the text read from them),
  medical records, facts, timeline, medicines, lab results, diagnoses, procedures, questions and their answers, evidence reviews;
- consent history, withdrawals, tutorial flag;
- chat messages and the follow-up counters;
- credit orders and the credit ledger (credits and transactions);
- the **patient-visible** reports and question lists (`analysis_artifacts` of kind `case_report`, `report`, `questions` only);
- the patient-safe progress events (generic stage codes), share links (without the token hash) and their feedback, appointments,
  reminder preferences, clinic records, support tickets, error reports and ratings the person filed, notice devices (platform only),
  and a content-free activity log.

Left out, and said so in the file (`not_included`):

- `analysis_runs` and `analysis_steps`: run records and the list of processing steps (internal stage names, timings, retry state);
- raw `analysis_artifacts` other than the three report kinds: specialist perspectives, synthesis, trace, verification, comparison
  and other intermediate records;
- `model_usage` (`ai_usage`): which model and provider handled which call, token counts and cost.

## Why

- A data export answers "what do you hold about me". The person's facts, documents, history, reports and payments are that.
  The way the system produced a report is the product's own method, not a record about the person.
- The excluded records carry model and provider names, internal stage vocabulary and prompts' working text. The patient-facing
  surfaces never show these (the progress feed and the patient report are deliberately free of them); a file the person can
  save, forward or post would be a new way for them to leave the product.
- The allow-list for artifact kinds fails safe: a new internal artifact kind is not exported until someone adds it on purpose.

## What this does not change

- Nothing is deleted or hidden from the person's account: erasure (`account_erase_prepare` and the cascade) still removes the
  excluded tables' rows with the account. The decision is only about what the export file contains.
- The audit entry for an export stays content-free.

## Risk to weigh (owner / legal)

If a regulator or the person asks for "all personal data", an internal record that contains the person's health text could be
argued to be in scope. The record that carries the person's text (the report, the facts, the documents) is exported; the
excluded tables hold derived intermediate work. If counsel disagrees, widen the export (below) rather than remove this note.

## Changing it

Edit a NEW migration that `create or replace`s `public.export_my_data()` (never edit an applied one). Re-add the lines for
`analysis_runs`, `analysis_steps` or `ai_usage`, or extend the kind list in `reports_and_results`. Keep the unit test
`backend/tests/unit/test_data_rights_migration.py` (`EXPORT_EXEMPT`) and pgTAP `39_v2_security_followups.test.sql` in step.
