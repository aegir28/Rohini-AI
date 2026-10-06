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
