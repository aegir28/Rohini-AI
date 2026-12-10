# Phase 0 - capability and resource preflight (2026-12-02)

| Capability | Status | Evidence / note |
|---|---|---|
| Model | Session configured for `claude-opus-5-5`; the serving model can differ per turn | From the session configuration; not independently verifiable from inside the session |
| Web research | Available (web search, standard mode) | 16 searches used to verify core sources (see `07_GOVERNANCE/source_registry.csv`, column `verification`) |
| Primary publications | Abstracts / landing pages via search; no full-text journal access | No institutional subscriptions; guideline content was not reproduced |
| Official guidelines | Landing pages and PDF listings reachable via search | ICMR STW, NLEM 2022, NCVBDC, KDIGO, GINA, GOLD, ADA, AHA/ACC, AGS Beers, ESC and AHA/ASA were confirmed to exist with the cited editions |
| PDF/document analysis | Not used in this release | Documents are generated as text; no PDF parsing was needed |
| JSON / JSONL / CSV / Markdown generation | Yes | All collections written by `tools/build.py` |
| Code execution for validation | Yes (Python 3.13, `jsonschema` 4.26, `pandas` 3.0) | `tools/validate.py` |
| File creation / persistence | Yes, in the git repository `aegir28/Rohini-AI`, branch `claude/nifty-goldberg-lsvfuh` | The container is ephemeral; persistence comes from committing and pushing |
| Usage / credit meter | **Not observable** | No token or credit figures are estimated or reported |
| Restrictions | No paid datasets, subscriptions or API keys used. ESC and NICE content needs a licence for use in software: they are cited, never encoded. SNOMED CT needs an affiliate licence and is not used | `07_GOVERNANCE/licensing_register.csv` |

**Fallbacks chosen:** with no full-text guideline access and no clinician in the loop, ground truth stays at the level of widely documented clinical facts (red flags, must-not-miss conditions, triage level, established drug-safety rules). It cites sources by ID and is labelled DRAFT. Regimen-level numbers (doses, fluid volumes) are deliberately not encoded.
