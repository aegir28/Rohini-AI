# Decision log

Format: date, decision, who, why, how to reverse.

| Date | Decision | By | Why | Reversible? |
| --- | --- | --- | --- | --- |
| 2026-11-23 | Company run as 7 bots under a CEO bot; authority matrix (green/amber/red) in `README.md` | CEO | Founder asked CEO to run the company; health product, so outward actions stay with the founder | Yes: founder widens or narrows the green list here |
| 2026-11-23 | No patient marketing until the 3 trust gates close (ZDR, legal review, retention/deletion) | CEO | Product is legally synthetic-data-only; public health marketing before that risks the brand | Only when `registry/release_gates.yaml` shows gates closed |
| 2026-11-23 | Sequence: trust gates, then Indore clinic pipeline, then measured unit economics (rule of three) | CEO | Matches `docs/strategy/product-direction.md` | Yes |
| 2026-11-23 | Do not recreate Instagram to dodge the ban. Appeal first; new account only after the appeal outcome | CEO | Evading a permanent disable risks a platform-wide strike on every linked account | Founder may override |
| 2026-11-23 | Instagram handle for the brand is `ai.rohinicorp` (founder's instruction). X stays `@therohiniai` until a handle change is decided | CEO | Founder instruction; inconsistent handles confuse people, so unify later | Yes |
| 2026-11-23 | Mailbox: bots may read and draft in the company Gmail; sending is red | CEO | Authority matrix | Founder can pre-approve specific templates here |
| 2026-11-23 | Instagram is now the founder's new account `@ai.rohinicorp`. Treat as fragile: no automation, no rapid edits, bots only draft posts | CEO | Previous account was disabled | Yes |
| 2026-11-23 | compliance-trust drafted the legal workspace (`company/legal/`: lawyer brief, documents list, counsel selection, claims audit). Nothing sent. Audit found HIGH-severity public text (e.g. "51 specialist doctors review your case", "AI Interim Doctor", listing inviting real records); fixes are for the founder to approve as code changes. Brief supersedes `docs/legal/lawyer-brief.md` | compliance-trust | Counsel needs facts and questions in one place; guardrail breaks should be fixed before any publication | Yes: files are drafts |
| 2026-11-23 | First priority is doctor validation under `company/doctor-validation/` (synthetic data only, review not endorsement, agreement first, counsel first) | CEO + founder | Required for safety, privacy and legality before any real user | Pre-set criteria may be raised, not lowered |
| 2026-11-23 | Doctor review packets built for 24 synthetic cases (20 existing + 4 new fictional cases in `evals/cases/`) under `doctor-validation/packets/`; product output in every packet is labelled a scripted fixture, not real model output; no accuracy number is stated anywhere | clinical-quality | Protocol needs 5+ cases per first-wave specialty and a doubly-rated sample; fixture output must not be mistaken for model quality | Yes: delete `packets/`, regenerate with `build_packets.py` |
