# ADR 0013: the specialist ecosystem is registry data (51 perspectives), not code

Status: accepted (prototype, synthetic data only, offline provider only)

## Context
ADR 0012 made specialists registry entries. Seven disabled entries proved the mechanism; the product needs a library
of 50+ specialty and sub-specialty perspectives. See `docs/specialist-ecosystem-inventory.md` for the starting state.

## Decision
* **51 entries in `registry/agents.yaml`**, in 22 groups (core, medication, cardiovascular, neurology, musculoskeletal,
  cancer, gastrointestinal/liver, endocrine, kidney/urinary, respiratory, women's health, children, imaging, lab/tissue,
  ENT/eye, skin, mental health, infectious/immune, older adults, pain/procedural, rehabilitation/supportive, dental).
  Each has a prompt file (`backend/app/agents/prompts/<id>/v1.md`) with scope, evidence to examine, findings to extract,
  uncertainty to preserve, missing information, contradictions, permitted questions and limits.
* **Perspectives, not doctors.** Every prompt composes with the shared base rules; a prompt file can add guidance and a
  specialty's own limits but can never replace the shared rules (`specialist_prompt`). No specialist diagnoses,
  prescribes, directs a treatment or says a doctor is right or wrong; the output linter and verification are unchanged.
* **Same output contract.** Every specialist returns `specialist_report.v1`; only `medication_safety` has an extension
  (`medication_review.v1`).
* **Routing is configuration.** Deterministic signals (`registry/signals.yaml`, `starter_unreviewed`) plus built-in
  structural signals (imaging present, pediatric age, older adult, polypharmacy ...); triggers may require several
  signals (`all_of`). The cap is `limits.max_active_agents` (8) in `registry/orchestration.yaml`; optional candidates are
  kept by how many mentions support them; more mandatory candidates than the cap fails loudly. Only relevant
  perspectives are selected (golden cases select 1 to 8 of 51).
* **Capability status is honest.** Every entry is `structural`: registered, routable, runs through the generic
  pipeline with the offline provider, passes the shared contract. None has been scored on a medical-knowledge
  benchmark or reviewed by a clinician. `specialists.minimum_capability_status` in the orchestration policy excludes
  lower levels without a code change; raise it before any real provider is used.
* **Tools and evidence scopes are named permissions.** `registry/tools.yaml` and `registry/evidence_scopes.yaml` are
  catalogs validated against every entry. No tool is implemented and no scope has a corpus (`no_corpus`): a specialist
  can cite only the person's own record. Nothing may be described as "guidelines consulted".
* **Provider-independent.** A specialist names a tier (and nothing else about a model). No registry or prompt text names a
  provider. All 51 are enabled for the offline/synthetic prototype; no real provider is enabled, privacy policy is unchanged.
* **n8n is unchanged.** No workflow JSON changed or names a specialty; a smoke test runs the unchanged imported
  workflows with a larger registry. Adding specialist #52 is an entry, a prompt file and (if needed) signals;
  `test_a_new_specialist_needs_only_a_registry_entry_a_prompt_and_signals` demonstrates it with a `test_sleep_medicine`
  entry that is never in the shipped registry.

## Not done / limits
* No medical knowledge is encoded and none validated. Signal word lists are an engineer's starting point.
* No external evidence corpus, no tool implementations, no real provider.
* Pathology, surgery and procedure-proposed items are not extracted as structured fields yet.
* The second-opinion compare stage is still a skeleton; the comparison builder is specialist-agnostic and tested.
