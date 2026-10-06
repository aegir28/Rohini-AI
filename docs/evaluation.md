# Evaluation

`evals/` runs 20 synthetic cases through the real pipeline stages with the scripted offline provider and scores the
stored artifacts: extraction accuracy, timeline accuracy, routing recall / precision, provenance traceability,
unsupported-claim removal, uncertainty and contradiction preservation, safety-lint pass rate, reading level, question
coverage, report constraints, second-opinion relationships / no verdict / evidence on both sides, and the call pattern
(calls and tokens per case). Latency, cost per case and error rates in production come from
`GET /api/v1/admin/metrics`.

```bash
cd backend && .venv/bin/python ../evals/run_eval.py --gate
```

`evals/gates.yaml` holds per-metric floors (a ratchet) and call-pattern ceilings; the gate runs in CI through
`backend/tests/unit/test_evaluation_gates_and_new_metrics.py`. Known gaps are floors below 1.0, listed in
`evals/README.md`. The scores check the pipeline's plumbing, not medical reasoning: the cases are engineer-authored
and synthetic, the report says `clinically_validated: false`, and nothing here is a benchmark or a clinical review.
