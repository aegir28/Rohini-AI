# evals

Benchmark infrastructure (blueprint p. 47-48) and, since Phase 5, a deterministic **evaluation harness**. **No model calls.**

```
evals/
  ground_truth.py            the ground_truth.v1 contract (Pydantic); the single definition
  schema/                    ground_truth.v1.schema.json, generated from it (a test keeps them in step)
  ground_truth/              one JSON per benchmark case: what a correct pipeline must find
  export_ground_truth.py     bootstraps ground_truth/ from the prototype's synthetic fixtures (mechanical)
  validate.py                validates every file: contract, synthetic-only, no identity keys
  reports/                   score history (written by the AI phase; empty now)
  harness/                   deterministic metrics over the offline pipeline (Phase 5)
  cases/*.yaml               six synthetic harness cases (cardiac, polypharmacy/CKD, diabetes, knee, conflicting, uncertain)
  run_eval.py                CLI: runs every case, prints and optionally writes an evaluation report
```

```bash
cd backend
uv run --no-sync python ../evals/validate.py                  # contract + safety checks
uv run --no-sync python ../evals/export_ground_truth.py --check   # derived files match the fixtures
```

## What is, and is not, ground truth today

The three files are `provenance: derived_from_prototype_fixtures`: copied mechanically from the three **fictional**
prototype scenarios (cardiology, knee / missing information, conflicting reports). They give the AI phase
a schema, a loader and a regression baseline to start from. They are **not clinician-reviewed**, so the blueprint's
accuracy targets are not meaningful against them yet. `must_ask_questions` and `timeline` are empty on purpose: they
cannot honestly be derived from a mock, and `validate.py` refuses to let derived files carry them.

Blueprint target for v1 is 20 synthetic cases (ortho, cardiology, neurology, polypharmacy, ambiguous/missing-data,
conflicting-reports) with expert-reviewed truth. Growing to that set, adding the synthetic PDFs/images each case is
read from (`evals/cases/`), and writing the scorer are AI-phase work.

## Rules

- Synthetic only. `synthetic` is the literal `true`; real or de-identified patient data is never benchmark data.
  Using real cases, even de-identified, needs explicit separate consent, a documented purpose and legal sign-off.
- No identity keys anywhere in a ground-truth file.
- A change to a prompt, schema, model or agent must be scored on this set before it ships (blueprint p. 47).

`specialist_routing/cases.yaml`: invented routing cases and the perspectives the starter signals are expected to select (used by `backend/tests/unit/test_specialist_routing.py` and linked from `routing_cases` in `registry/agents.yaml`). They test registry-driven routing, not medical correctness: `routing_cases` proves routing coverage only and must not be read as clinical benchmarking or validation.

## Evaluation harness (Phase 5)

```bash
cd backend
.venv/bin/python ../evals/run_eval.py            # human-readable table
.venv/bin/python ../evals/run_eval.py --json     # the evaluation report as JSON
```

It runs each synthetic case through the real offline pipeline (fake provider, scripted specialists; no network)
and scores the stored artifacts: provenance/traceability rate, unsupported-claim removal (a claim is planted and
must not reach the report), uncertainty preservation, contradiction preservation, safety-lint pass rate,
reading-level compliance, question coverage (uncertainties, missing information, disagreements, evidence gaps,
medication issues) and, for a second opinion, expected relationships, no verdict words and evidence on both sides.
A metric with nothing to measure is `n/a`, never a vacuous 1.0.

**What it does not claim.** The report carries `clinically_validated: false`, no capability claims and
"not reviewed" clinician status. The scripted specialists make the score a check of the pipeline's plumbing, not
of any medical reasoning. Nothing here is benchmarked or clinically reviewed.

**Measured gaps (documented, not hidden).** Last run: provenance, fact provenance, safety lint, unsupported-claim
removal, uncertainty and comparison metrics 1.00; contradiction preservation 0.94 (a date-conflict flag may not
reach the report); reading-level compliance 0.50; medication-issue question coverage 0.50 (a medication concern
that is not a conflict does not yet become a question); evidence-gap coverage 0 of 1.
