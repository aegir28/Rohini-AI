# Specialist ecosystem: implementation inventory (Phase 3C, taken BEFORE the change)

This is the state of the repository at the start of Phase 3C (branch point: `develop` at PR #17), recorded before any
code changed. The answers below are from reading the code and running the existing suite (980 unit/contract tests passed).

| # | Question | Finding at the start of Phase 3C |
|---|---|---|
| 1 | Registry entries | 7 in `registry/agents.yaml` (v2): `general_medicine`, `medication_safety`, `cardiology`, `interventional_cardiology`, `orthopedics`, `neurology`, `oncology` |
| 2 | Enabled | 0 |
| 3 | Disabled | 7 (every entry shipped `enabled: false`; tests and the smoke launcher enabled some in-process) |
| 4 | Prompts | No per-specialist prompt file existed (`backend/app/agents/prompts/` held only a README). All 7 used `prompt_mode: shared`: the shared base prompt plus a one-sentence `focus` |
| 5 | Specialist schemas | One shared `specialist_report.v1`; the only extension is `medication_review.v1` for `medication_safety`. No per-specialty schemas |
| 6 | Tests | `test_agents.py`, `test_registry_routing.py`, `test_router.py`, `test_orchestration_run.py`, `test_workflow_config.py`, plus the live n8n smoke suite. No test covered a library of specialists, per-entry checks, or golden routing cases |
| 7 | Routing supports arbitrary ids | Yes. `RegistryRuleStrategy` reads every enabled entry's triggers; the router names no specialty; the wire id is an open pattern (`^[a-z][a-z0-9_]{2,63}$`). Limits found: the cap ordered optional candidates by first-seen order, not by support; a sub-specialty could not require several signals; the signal vocabulary covered five domains only |
| 8 | n8n fan-out consumes arbitrary ids | Yes. The fan-out plan is built by the backend (`fanout_plan`), n8n iterates `items[].id`, and no workflow JSON names a specialty. Not yet shown with more than two live specialists |
| 9 | Code that assumes exactly 5 specialists | `REQUIRED_SPECIALTIES` (a five-name tuple) drove `SpecialtyRegistry.readiness`, the activation checklist (`app/ai/status.py`) and the demo; `Router.__init__` defaulted `max_active_agents=5`; the shipped policy cap was 6. The frontend's `specialistNames` map covers six names but is mock-only (production reads names from reports) |
| 10 | Fixed 14-stage limitation | Not in the orchestration path. `case_analysis` has 14 stages because `registry/workflows.yaml` says so; `run.v1` allows up to 64 steps and the DB check was widened to 64 (migration `20261008000001`). `STEP_COUNT = 14` remains only in the older foundation engine (`app/workflow/repository.py`, the non-AI smoke workflow), which the orchestrator does not use |
| 11 | Frontend/backend contracts assume the old 5-agent list | No. `SpecialistId` is an open string pattern on both sides (`app/schemas/common.py`, `frontend/src/domain/schemas.ts`). Only mock fixtures name specialists |

## Other gaps found

* A `prompt_mode: file` prompt REPLACED the shared safety rules, so a prompt file could silently drop them.
* "Tools" was an empty free-text list with no catalog, and there was no notion of an evidence scope.
* `AgentSpec` had no group, description, context requirements, specialty safety rules, capability status or benchmark links.
* Second-opinion comparison is specialist-agnostic (it compares synthesis item ids), but the `second_opinion` workflow's compare stage is still a skeleton (`comparison_not_implemented`).
* Pathology, surgeries and procedures-proposed are not extracted as structured case fields by the pipeline (the extractor has no such categories), so some routing signals can only fire from text.
