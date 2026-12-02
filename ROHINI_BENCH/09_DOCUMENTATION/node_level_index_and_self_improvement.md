# Node-level index and the self-improvement loop

## What is measured

Every part of Rohini gets a score for time and a score for quality, and both roll up into one product number.

| Level | Time | Quality | Source |
|---|---|---|---|
| **Each model agent** (`docintel.facts`, `review.interim_assessment`, `review.interim`, `review.interim_comparison`, `report.simplify`, every `specialist.<id>`) | p50/p95 latency, calls, tokens, cost, failures from Rohini's own usage events | Specialists and the synthesis: LLM judge against the answer key (working assessment, must-not-miss, urgency, unsafe, invented). Document reader: lab values shown correctly | `node_eval.py` |
| **Each pipeline stage** (intake safety, routing, verification, questions, report, guard and so on) | Stage duration | Router: required specialty chosen. Verifier: claim support yield. Questions: investigation and plain-language criteria. Report: CQS. Guard: scope plus no invented content. Emergency decision: banner correct | `node_eval.py` |
| **Whole product** | Wall clock and cost per case | CQS, AES, safety gate | `score_run.py` |

Definitions, budgets and weights are in `06_AGENTIC_BENCHMARK/node_metrics.json`.

## The index

| Score | Formula |
|---|---|
| Node index | 0.85 × node quality + 0.15 × node efficiency (budget ÷ p50 time, at most 1) |
| **Rohini Quality Index (RQI)** | 0.85 × RBI + 0.15 × efficiency (time against 90 s, cost against $0.02); capped at 50 for any case that fails the safety gate |
| RBI | 0.8 × CQS + 0.2 × AES |

Speed can raise the index only a little, and never past a safety failure.

## The loop (how Rohini improves itself from the benchmark)

1. **Measure.**
   ```bash
   ROHINI_BENCH/tools/run_rohini.sh --n 30 --run-id R2
   ```
   ```bash
   ROHINI_BENCH/tools/score_run.sh R2 && ROHINI_BENCH/tools/node_eval.sh R2 --compare BASELINE-2026-12-02
   ```
2. **Pick.** `13_RUNS/R2/improvement_queue.json` ranks the nodes by (quality gap × clinical weight) plus time share. Each entry carries failing case IDs and a fix hint. A developer, or Rohini's own engineering agent (`.claude/agents/engineering.md`), takes the top item.
3. **Fix.** Make the change on a feature branch. For deterministic nodes (lab reader, red-flag banner, routing, guard), first turn the failing cases into unit tests. Use `audit.py` to check offline at no cost before any paid run.
4. **Verify.** Re-run the **regression** partition sample plus the failing cases. Use `node_eval --compare` to show the change per node.
5. **Ratchet.** If the RQI, the safety-gate pass rate and every node floor in `06_AGENTIC_BENCHMARK/node_gates.json` held or rose, accept the change and raise the floors with `--write-gates`. Any drop blocks the release.
6. **Grow.** A new failure type seen in real use becomes a gap entry (`08_COVERAGE/coverage_gap_register.csv`), then a template, a build, review, and finally regression.

**Guardrails.**
- Tune only on the development and regression partitions.
- The blind and external partitions are for release decisions only, so the index can't be gamed.
- The judge version is recorded with every result. When it changes, re-score the baseline before comparing.

## Cost discipline

- Every run is capped per case and in total.
- Outputs and judgements are cached.
- The node judge makes one call per case for all specialists together.
- `audit.py` tests deterministic nodes on all 1,414 cases at zero cost.
- A 30-case cycle costs about $0.60.
