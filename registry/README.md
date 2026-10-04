# registry

Configuration, not code. Everything that shapes the analysis pipeline lives here.

- `models.yaml`: model tiers per provider, enablement, prices, per-provider privacy state and per-task fallback
  chains. Loaded by `backend/app/ai/registry.py`.
- `agents.yaml` (v2): the specialist registry. A specialty, sub-specialty or capability is an entry (focus,
  parent, triggers, tier, timeout). Adding one needs no code and no workflow change. Everything ships disabled.
- `signals.yaml`: deterministic case signals that agent triggers match against.
- `workflows.yaml`: **the stage graph.** One definition per workflow (`case_analysis`, `second_opinion`). A stage
  has an id, `kind` (single | fanout), `handler`, `critical`, optional `when` flag, declared `flags`,
  `depends_on`, optional `retries` / `backoff_seconds` / `timeout_seconds`, and `params`. The order of the list
  is the order of execution and the step number users see. To add a stage, reorder, split a fan-out into two
  (`params: {priority: mandatory}` / `optional`), or make a stage conditional, edit this file; the loader refuses
  a malformed graph (duplicate ids, a dependency that is not earlier, a `when` flag no earlier stage declares, an
  unknown handler, a handler that cannot do the stage's kind) at startup. A new *capability* (a handler) is code;
  once it exists it can be used by any workflow. Start a run of a workflow with `workflow` = its id.
- `orchestration.yaml`: policy defaults (limits, escalation thresholds, retry, timeouts) the stage graph inherits.

Prompts live in `backend/app/orchestration/prompts/` (shared) and `backend/app/agents/prompts/`.


## Provider verification and model pricing records
`models.yaml: providers.<name>.data_handling` carries the explicit record; every value is `unverified`/null until a
person holds the evidence. A provider may be `zero_retention: verified` only with ALL of: `privacy_status: verified`,
`retention_status: zero_retention_verified`, `training_status: no_training_verified`, `zdr_status: approved`, an https
`verification_source`, a `verified_at` date and an `approval_reference` (the file does not load otherwise). Per model:
`pricing: {currency: USD, pricing_source: <https>, verified_at: <date>}` is required to be `priced: true` for a real
provider, prices must be > 0, and an unpriced model carries 0 (no guessed number). A model of a provider that is not
verified cannot be `enabled`. There is no setting that relaxes any of this; see docs/provider-research.md for the
evidence list.

## Reading level and verified providers
`orchestration.yaml: reading` sets the patient report's readability requirement (`max_grade`, `max_section_grade`,
`when_unmet: needs_review|fail`). `models.yaml: providers.<name>.data_handling.zero_retention: verified` is accepted
only with `source`, `checked_on` and `approval_reference`; without all three the registry will not load. Real data
(`ADVISORAI_DATA_MODE=real_data`) is refused unless the privacy gate (`backend/app/ai/privacy_gate.py`) finds every
condition satisfied; no provider in this repository is verified.
