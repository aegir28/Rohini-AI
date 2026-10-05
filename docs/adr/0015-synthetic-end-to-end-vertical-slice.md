# ADR 0015: Synthetic end-to-end vertical slice (Phase 5)

Status: accepted (offline, synthetic data only, fake provider only).

## Context

Phases 3C and 4 built the specialist registry (51 `structural` specialists), the generic n8n workflows and the
evidence layer. Nothing connected them to what a person can see. Phase 5 closes that loop without enabling a real
provider: frontend, API, workflow persistence, n8n, the fake provider, evidence, routing, verification, synthesis,
report, questions and second opinion.

## Decisions

1. **Result reads.** `GET /cases/{id}/results/{timeline|perspectives|evidence|cross-review|synthesis|report|questions|comparison}`
   and `GET /cases/{id}/trace/{item_id}`, all read through the user's RLS path (`ResultReader`), validated against the
   existing wire schemas, using the existing error envelope. Another owner's case is a 404 (no existence leak).
   `timeline` and `perspectives` are new wire shapes (`WIRE_SHAPES`, contract fixtures, frontend decoders).
2. **Traceability gate.** `orchestration/trace.py` builds `trace.v1` deterministically (statement, trace item,
   fact, document, page, bounded quote of at most 300 characters) and `enforce` drops any report statement that does
   not resolve to a verified fact on a page. Dropped items are counted (`removed_untraceable_items`), never shown.
3. **Question state.** `question_states` (owner-only, forced RLS, no delete). AI artifacts stay immutable; only the
   person's status and note are mutable (`PATCH .../questions/{qid}`).
4. **Second opinion.** `documents.role` (`record`|`second_opinion`) separates the two document sets; a second run
   carries `baseline_run_id` (same case and owner, enforced by a composite FK). The system role may read the baseline
   artifacts only while the second-opinion run is active. The comparison is a deterministic floor merged with any
   model rows, then linted: relationships are agreement, differs, new information, changed, unresolved. **It never
   picks a winner and never advises switching or changing treatment.**
5. **Frontend.** The HTTP client implements every endpoint above; mock mode is untouched and still the default;
   a missing result (404 NOT_THERE) is an empty state, not a null placeholder, and loading/error states remain.
6. **Evaluation harness.** `evals/harness/` scores the stored artifacts of six synthetic cases (two medication-heavy)
   with deterministic metrics. Its report states `clinically_validated: false` and makes no capability claim.
7. **Activation gates.** `app.ai.status` evaluates five gates (pricing, zero retention, approval, budget,
   safety/privacy). Four are closed today. The tool enables nothing.

## Audit resolutions

The Phase 5 discovery memo's `[UNVERIFIED]` items were resolved by reading the code: the existing schemas were
reused (new shapes only where none existed: timeline, perspectives); n8n workflow JSON is unchanged (the
`second_opinion` graph is configuration in `registry/workflows.yaml`, nine stages); the migration table list in
pgTAP now includes `question_states`.

## Deviations

- The verifier ignores lone-digit numbers, so a wrong single-digit number cited against single-digit evidence is
  "supported". Documented, not fixed here.
- Concurrent duplicate specialist execution is not prevented (carried from the Phase 3C review).
- Harness gaps are measured and published (`evals/README.md`), not hidden.

## Consequences

Nothing here is clinically validated. The harness uses scripted specialists, so it tests plumbing, not medicine.
No provider call, key or `real_data` change is introduced.
