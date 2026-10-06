# Model provider research (privacy, retention, cost)

> ## REAL PROVIDER: NOT ENABLED
> **Reason:** official privacy / zero-data-retention evidence and official pricing are not available in the
> environment this project is built in (the providers' own documentation domains are blocked by the network egress
> proxy: `developers.openai.com`, `platform.openai.com`, `docs.anthropic.com`, `ai.google.dev` were each tried and
> refused), no zero-retention approval is held, and no provider API secret exists. Under the project's own rules
> that means **no provider is verified, none is enabled, no real call has ever been made, and no API key has ever
> been used.** The code and tests are ready; activation is blocked on evidence, not on engineering.

## Activation checklist (connected to `python -m app.ai.status`)

A real provider may be enabled only when **all five** gates hold. The status tool evaluates them from the repository
itself, prints each one, and never enables anything; a gate that cannot be shown to hold is closed. Enabling is a
separate, reviewed change.

| Gate (`app.ai.status`) | Required evidence | Today |
|---|---|---|
| `pricing_verified` | Every configured model has an official price source and date, independently checked | closed |
| `zero_retention_verified` | The registry holds the complete zero-retention verification record for the provider | closed |
| `provider_configuration_approved` | An approval reference, an approved ZDR status and a routed model for every tier | closed |
| `budget_configured` | A cumulative INR ceiling and a per-run ceiling are set | open (met by defaults) |
| `safety_and_privacy_pass` | `synthetic_only` data mode, the structural privacy gate, and a capability minimum above `structural` | closed |

**Method and limits, stated plainly.** The findings below come from web-search *excerpts* of provider pages and
third-party summaries. They are **not** a substitute for reading the official page and holding the agreement.
Nothing here is a claim of zero retention for this project.

**Status vocabulary used in this repository**

| Word | Meaning |
|---|---|
| VERIFIED | A person holds the evidence and `registry/models.yaml` records it completely (source URL, date, approval reference). Nothing is VERIFIED today except that the offline fake sends no data anywhere. |
| UNVERIFIED | Nothing, or only an excerpt, is known. The provider is refused at startup and on every call. |
| NOT TESTED | Code exists but has not run against the real thing (the adapter has only run against a local wire-compatible server). |
| ASSUMED | A conservative engineering assumption made because the documentation could not be read (marked in the code and below). |

**There is no relaxed mode.** The former `allow_unverified_synthetic` privacy policy was removed: an unverified
provider is refused in every data mode, including synthetic. No environment variable, environment name or
alternative registry file can change that (`backend/tests/unit/test_privacy_bypass.py`).

| Candidate | What the excerpt says | Privacy / ZDR | Pricing | Registry state |
|---|---|---|---|---|
| OpenAI API (Responses API) | Abuse-monitoring logs kept up to 30 days by default. Zero Data Retention and Modified Abuse Monitoring need prior OpenAI approval and extra requirements, requested through sales. Under ZDR, `store` is always treated as false. | UNVERIFIED (not held) | UNVERIFIED | `requestable`, disabled, model `gpt-6-luna` (intended primary), disabled, unpriced |
| Anthropic API | ZDR available under agreement for eligible customers, subject to approval; caveats in the earlier excerpt. | UNVERIFIED (no agreement) | UNVERIFIED | not in the registry |
| Google Gemini API | Paid tier not used for training; abuse logging length not stated; ZDR on request. | UNVERIFIED | UNVERIFIED | not in the registry |

No provider/model is selected. Choosing one is a decision to take WITH the evidence below, not before it.

## Evidence still required before a provider can be enabled
All of it, for one provider and model, written into `registry/models.yaml` (the file refuses to load an
incomplete record):
1. **Privacy / retention:** the provider's current official page(s) for the exact API and endpoint, read and
   quoted: default retention of inputs and outputs, abuse-monitoring storage, whether API data is used for training.
2. **Zero data retention:** the provider's written approval for this organisation (an approved ZDR or equivalent
   agreement), with its **approval reference**, covering the endpoint and model used. Eligibility requirements noted.
3. **Pricing:** the official input and output price for that exact model, in USD per million tokens, with the
   source URL and the date checked (`pricing.currency: USD`, `pricing.pricing_source`, `pricing.verified_at`). A
   price in another currency is not accepted: the budget guard works in USD with an explicit INR rate.
4. **Structured output:** confirmation, from the official documentation, that the model supports JSON-Schema output.
5. **The registry record:** `privacy_status: verified`, `retention_status: zero_retention_verified`,
   `training_status: no_training_verified`, `zdr_status: approved`, `verification_source` (https), `verified_at`
   (date), `approval_reference`, `zero_retention: verified`; the model `enabled: true`, `priced: true`.
6. **A backend secret:** the provider key as a backend environment secret at run time. Never in a file, n8n, the
   frontend or a database.
7. Then, and only then: update `test_the_shipped_registry_verifies_no_provider_and_enables_no_real_model` on
   purpose, in the same change, and run the one-call synthetic probe (`app/ai/probe.py`) through the gateway.

**What is NOT being assumed (do not "fix" these without evidence):** that `store: false` means zero retention
(it is a request parameter); that "API data is not used for training" is the posture this project needs; that any
price seen in a search excerpt is current.

**ASSUMED, conservatively (documentation unreadable):** the adapter treats a read timeout, a connection lost after
sending, 408, any 5xx other than 503, an unexpected 2xx, an unparsable 2xx and a 2xx without `usage` as AMBIGUOUS
(it may have been billed): never retried, cost recorded at the worst-case estimate. It treats connect failures, 429
and 503 as certainly unprocessed (retryable) and 401/403/other 4xx as rejected. If the provider documents these
differently, change the adapter and its tests, not the accounting invariant.

## Not verified (do before real use)
- Per-provider current price tables, structured-output support and context limits: **not re-verified today**.
  `registry/models.yaml` keeps model rows `enabled: false`, `priced: false` (the openai row is the intended `gpt-6-luna`) on purpose; the
  gateway refuses an unpriced model under the budget guard. Fill ids/prices from the official pricing page when a
  model is chosen.
- India usability (data residency, billing in INR, account availability): not verified.
- Anything about training use beyond the excerpts above.

## Cost design (₹5,000)
Accounting rules the gateway enforces for ANY provider (tested offline, `backend/tests/unit/test_budget_hardening.py`):
a reservation covers every paid call a candidate may make (the schema re-ask included); a call is a success only
when its cost is durably recorded (ADR 0012); an AMBIGUOUS call (sent, outcome unknown) is never retried and is
recorded at its worst-case estimate (outcome `ambiguous_<code>`, tokens 0: usage is never fabricated), so repeated
failures can only over-count; each fallback candidate reserves and records on its own and only a VERIFIED fallback is
ever considered.

Budget in INR is converted with an explicit `ADVISORAI_AI_INR_PER_USD` (default 95; update it). The ledger-backed
guard (`LedgerBudgetGuard`) reserves each call's worst-case cost before the call, keeps a reserve fraction back,
alerts at 50/80/95 %, and stops at the cap. A rough per-run estimate cannot be given honestly until real model
prices are filled in; with the fake provider cost is simulated. Cheap tiers are used for extraction and
verification, tier 2 for specialists/review/report, tier 3 only on escalation (`registry/orchestration.yaml`).
More models do not mean more accuracy: the default chain per task is a single model; fallbacks exist for
availability, not for second opinions.
