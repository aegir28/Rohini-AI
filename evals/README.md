# evals

> **Engineering validation only.** The 20 benchmark cases are **synthetic**, written by engineers, and there is **no
> clinician-reviewed ground truth** yet. The scores are **not medical accuracy** and must never be presented as such:
> not in the product, a pitch, a README or a report. The gates measure **pipeline correctness** (every statement traces
> to a page, unsupported claims are removed), **schema correctness**, **safety behaviour** (the output lint, no verdict
> language, unsafe answers refused) and **deterministic fixture behaviour** (the same case gives the same result with the
> scripted provider). They say nothing about whether any specialist reasons well. `clinically_validated` is `false` in
> every report, and no specialist is above `structural`.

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
  cases/*.yaml               twenty synthetic harness cases (cardiac, neuro, ortho, spine, oncology, endocrine, paediatric, lung, liver, older adult, polypharmacy, conflicting, second opinions, a near-empty record)
  gates.yaml                 regression gates: per-metric floors (a ratchet) and call-pattern ceilings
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

### Metrics (computed from the stored artifacts of each run; nothing is hand-entered)

provenance traceability, fact provenance, unsupported-claim removal, uncertainty preservation, contradiction
preservation, safety-lint pass rate, reading-level compliance, question coverage (uncertainties, missing information,
disagreements, evidence gaps, medication issues), second-opinion relationships / no verdict / evidence on both sides,
and, new:

- **extraction_accuracy** - each fact the case document states comes back verified with the right category; a
  deliberately ambiguous date (`date_readable: false`) must stay unread, not be guessed.
- **timeline_accuracy** - the expected dated events appear in order; facts without a readable date are kept as
  undated and never placed.
- **routing_recall / routing_precision** - perspectives the router must include, and how many it selected beyond
  `routing_required + routing_acceptable` (the router is deliberately generous, so precision is below 1).
- **report_constraints** - per-case words the report must / must not contain, plus a fixed list of directive or
  verdict phrasing that may never appear in any case's report.
- **usage** - model calls and tokens per case from the usage ledger (and cost where a price is configured). With the
  scripted provider these measure the pipeline's call pattern; the cost shown is the test-fixture price, not a quote.
  Real latency (average, p50, p95), cost per case and error rates come from `GET /api/v1/admin/metrics`.

### Regression gates

```bash
cd backend
.venv/bin/python ../evals/run_eval.py --gate     # exit 1 when a metric falls below its floor or the call pattern grows
```

`gates.yaml` floors are a ratchet: each is the last measured score rounded down. A change that lowers a metric fails;
a change that improves one raises its floor in the same commit. `backend/tests/unit/test_evaluation_gates_and_new_metrics.py`
runs the gate in CI together with negative controls (a broken run scores lower).

**Measured gaps (documented, not hidden).** Floors below 1.0 in `gates.yaml` are known gaps: reading-level compliance
(0.40 floor, measured 0.85: a few reports exceed the grade-8 target because of medical terms), evidence-gap question
coverage (0.00: a deliberate product limit on the number of questions), routing precision (0.97: a few
perspectives are selected without a clear reason). The scripted specialists make every score a check of the pipeline's
plumbing, not of medical reasoning; none of this is a benchmark or a clinical validation.

## Live-model evaluation

`evals/live/live_eval.py` runs the same synthetic cases through the production pipeline with the real model (GPT-6 Luna) instead of the scripted one, and scores the result with the existing scorers. It needs `OPENAI_API_KEY` and costs about $0.01 per case. Results and limits: `evals/reports/live/LIVE-EVAL-REPORT.md`. Still synthetic and engineer-written: not clinical validation and never a public claim.
