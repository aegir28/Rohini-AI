# AI architecture (what runs, in order)

Documents -> structured case -> timeline -> **evidence retrieval** -> routing -> relevant specialist perspectives (who receive the case, the evidence index with document/page provenance and the retrieved reference passages) -> cross-agent review -> evidence
verification -> uncertainty-preserving clinical review -> patient-friendly report -> personalised questions ->
second opinion -> comparison. It is **not** PDF -> generic LLM -> medical advice.

| Stage | Where | Model? |
| --- | --- | --- |
| intake safety, document text (PDF text layer; OCR behind `OcrEngine` for images, tesseract in the Docker image, unreadable documents flagged `needs_attention`) | `app/docintel`, `OrchestrationService` | no |
| fact extraction (each fact needs an exact quote, verified against its page) | `fact_extraction` prompt | yes (gateway) |
| structured case, timeline (undated facts kept, never placed), conflicts kept | `app/docintel`, `app/router` | no |
| routing (51 registry specialists, explainable, deterministic) | `registry/signals.yaml`, `registry/agents.yaml` | no |
| specialist execution (fan-out; each gets structured case + evidence index + retrieved passages and may cite them as `source_ids`, validated against what was retrieved; unsafe output refused whole) | `registry/prompts.yaml` entries | yes |
| reference retrieval **before routing and the specialists** (curated synthetic library, pgvector, local embedder; one query per record item) | `app/evidence` | no |
| claim verification (deterministic judge first; model only refines unclear claims) | `app/orchestration/verification.py` | optional |
| cross-review (no majority voting, no winner) | `app/orchestration/review.py` | no |
| clinical review (keeps uncertainty and disagreement), report, questions | prompts in `registry/prompts.yaml` | yes |
| second opinion comparison (never picks a winner) | `second_opinion` workflow | yes |
| PDF | `app/reports` (dependency-free writer) | no |

Orchestration is n8n (generic master + fan-out workflows, signed calls); the backend does all the work and persists
every stage. The AI Gateway (`app/ai`) is the only door to a provider: routing by task and tier from
`registry/models.yaml`, cumulative / daily / per-run budget guards, bounded retries, a usage ledger, a PII boundary.
Prompts and rule sets are inventoried and pinned in `registry/prompts.yaml` (`app/orchestration/prompt_registry.py`).
See `docs/provider-integration.md` for turning a real provider on.

## All 51 specialist perspectives review every case

`registry/orchestration.yaml` sets `specialists.plan: all_enabled`. Every enabled specialist of `registry/agents.yaml` (the
51 perspectives; specialist #52 is one more entry) gets its own fan-out work item for every case, in registry order, as long
as it meets `minimum_capability_status`. The router still runs and still explains which perspectives the case's signals point
to (capped at `limits.max_active_agents`), but it no longer removes any; the others are planned with the fixed reason "Every
perspective reviews every case". `plan: routed` keeps the old behaviour (only the router's selection runs).

* **Bounded concurrency.** The plan is 51 items, but n8n still runs them in batches of `limits.max_parallel_agents` (the
  existing fan-out mechanism; no workflow change). Cost is about 51 specialist calls per case plus the other stages.
* **Independence.** One work item and one stored result per specialist (`analysis_artifacts`, insert-only, keyed by the
  specialist id). A failing specialist is recorded `unavailable` with a reason code; it never replaces or removes another.
* **Nothing material to say.** A perspective with no specialty-specific concern returns a valid answer: `status: complete`
  with empty findings, considerations and questions and a limitation that says so. The report states these perspectives by
  name (section 12) and never turns them into invented opinions; an unavailable perspective is listed as unavailable.
* **References.** Each specialist prompt ends with an ALLOWED REFERENCES block built from the same sets the validator checks
  (`agents/validate.py`): fact references, retrieved source ids, and what a question link may be. `validate_specialist_report`
  is unchanged and strict.
* **One bounded re-ask.** When a specialist's answer fails validation, the same specialist is asked once more
  (`specialists.max_validation_retries`, default 1, at most 2) with the same context and allowed ids plus a note naming the
  broken rules. The second answer must pass the same validator; otherwise the result is `invalid_output`.
* **Reading level.** A section over `max_section_grade` (usually the timeline, section 3) is rewritten on its own, in batches
  of 25 items, and kept only if every number and negation is preserved, none is added, it is not cut to a stub, the section
  got easier and the report is still safe. The thresholds are unchanged.

See `docs/canary-51-specialists.md` for the production-safety settings of this architecture: the provider request
limiter, per-item deadlines and transient-failure retries, the per-run budget, the batched interim review and the
stage timeouts.
