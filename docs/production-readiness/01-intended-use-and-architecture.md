# 1. Intended use, exclusions, architecture, change control

**Intended use (proposed, not approved):** help a person understand their own medical records and prepare questions
for a qualified doctor. Output is AI-generated, source-referenced and not reviewed by a registered medical practitioner
unless a clinician workflow (not built) says so.

**Excluded:** diagnosis, prescribing, dose or treatment instructions, triage/emergency use, replacing a doctor.

## Pipeline (`registry/workflows.yaml`, 16 stages)
intake_safety → document_text → vision_ocr → fact_extraction → case_structuring → evidence_retrieval →
**interim_assessment (Pass A)** → routing → **specialist_fanout (all 51)** → specialist_collect → evidence_verification →
cross_review → interim_review → **interim_comparison (Pass B)** → personalized_questions → final_report.

- `registry/orchestration.yaml`: `specialists.plan: all_enabled` (no selective routing); `max_parallel_agents: 4`.
- Pass A input is the case context only; a specialist-only marker never reaches it (test).
- Pass B receives one execution record per specialist (completed / unavailable / failed / not_run + reason); a failed
  specialist is never reported as completed; the 51 records are stored even if the comparison call fails.
- Facts must carry a verbatim quote found on the cited page, or they are dropped and counted. Date/label repair is
  allowed; value, unit and medication/lab/allergy names are never repaired.
- Document states: processing, ready, partially_read, needs_attention, failed, duplicate (DB constraint, API, UI).
- Unreadable prescription: the report says the medicines could not be read and asks for a clearer copy or doctor
  confirmation. It never reports "no medicines" for an unread prescription.

## Change control
Prompts are pinned by hash in `registry/prompts.yaml`; any change to a prompt, specialist, model route, workflow or
policy needs re-running the regression suite and (before any clinical claim) clinical revalidation (see 05).
