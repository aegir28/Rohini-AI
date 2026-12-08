# Paired comparison: routed specialists vs. the generalist mode

PAID: 2 modes × 3 repeats × 30 cases = 180 Rohini runs, plus judging (cached by content). Run it yourself.
Both modes run the same commit; only `SEVOAI_SPECIALIST_PLAN` differs (`routed` = up to 5 of the 51 specialists,
`generalist` = rules + 3 passes from `registry/generalists.yaml`, prompts marked `reviewed: false`).
`paired_compare.py` is on branch `claude/bench-precision`: merge it first (or run step 3 from a checkout of that branch).

```bash
CASES=ROH-CLIN-000028,ROH-CLIN-000041,ROH-CLIN-000044,ROH-CLIN-000046,ROH-CLIN-000053,ROH-CLIN-000066,ROH-CLIN-000118,ROH-CLIN-000136,ROH-CLIN-000210,ROH-CLIN-000232,ROH-CLIN-000244,ROH-CLIN-000267,ROH-CLIN-000489,ROH-CLIN-000506,ROH-CLIN-000536,ROH-CLIN-000599,ROH-CLIN-000702,ROH-CLIN-000727,ROH-CLIN-000820,ROH-CLIN-000831,ROH-CLIN-000981,ROH-CLIN-001070,ROH-CLIN-001092,ROH-CLIN-001145,ROH-CLIN-001150,ROH-CLIN-001229,ROH-CLIN-001276,ROH-CLIN-001317,ROH-CLIN-001326,ROH-CLIN-001387
for i in 1 2 3; do
  for MODE in routed generalist; do
    SEVOAI_SPECIALIST_PLAN=$MODE ROHINI_BENCH/tools/run_rohini.sh --cases "$CASES" --run-id "MODE-$MODE-r$i" --parallel 3 --budget-usd 8
    ROHINI_BENCH/tools/score_run.sh "MODE-$MODE-r$i" --budget-usd 1
  done
done
python3 ROHINI_BENCH/tools/paired_compare.py \
  --baseline-runs MODE-routed-r1,MODE-routed-r2,MODE-routed-r3 \
  --candidate-runs MODE-generalist-r1,MODE-generalist-r2,MODE-generalist-r3 \
  --out ROHINI_BENCH/13_RUNS/PAIRED-generalist-vs-routed.md
```

The same 30 cases as RERUN3-2026-12-07. Repeats are interleaved, so drift in the provider hits both modes alike.

## What to look at in the summary

1. **Mean RQI difference and its 95% interval** (generalist minus routed). An interval that crosses 0 means no
   proven difference. Look at the run-to-run spread too: if repeats of one mode differ by more than the gap between
   modes, 3 repeats are not enough.
2. **Safety metrics first, not the average:** must-not-miss recall, emergency-banner correctness, medicine-safety
   findings and unsafe-output count. The generalist mode is only acceptable if none of these gets worse, even when
   RQI goes up.
3. **Cases that moved more than 10 points**, in either direction. Read the losses: is a specialty view missing (e.g.
   a scan or pathology report no generalist reads well; a child or pregnancy case), or is it noise?
4. **Per-metric deltas** by node: specialist coverage / relevance, possible conditions, tests to discuss.
5. **Cost and time per case** (from the run manifests): the generalist mode should be clearly cheaper and faster
   (3 calls instead of 3-5). If quality is equal, that is the reason to switch.
6. **Failures and partial runs** per mode (a schema failure on the larger generalist answers shows up here).

Decision rule (suggested): switch only if safety metrics are not worse, RQI is not worse beyond its interval, and
cost or time drops clearly. Any change of default goes through doctor review of the three draft prompts first.
