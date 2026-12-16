# Banner triage evaluation

`banner_eval.py` checks the report's two urgency levels against the reference triage written with each
ROHINI_BENCH case (1,484 cases). Code only: no model call, no network, no cost. It takes about 3 minutes.

```bash
cd backend && uv run --no-sync python ../evals/triage/banner_eval.py --show 10
```

Mapping: `emergency_now` should get the 112 banner (`emergency`), `urgent_same_day` the "see a doctor today" banner
(`today`), and `soon_days` and `routine` no banner.

| Run | 112 banner on emergencies | Any banner on emergencies | 112 banner on non-emergencies | Any banner on soon/routine |
| --- | --- | --- | --- | --- |
| Single banner (release branch before 2026-12-16) | 320/447 | 320/447 | 305/1037 | 148/660 |
| Two levels (2026-12-16, `banner-2026-12-16.json`) | 420/447 | 426/447 | 191/1037 | 100/660 |

Limits:

- The symptoms come from the benchmark's own normalised list, standing in for the extraction model, and documents
  are read by code only.
- The reference levels were drafted with the cases and are not clinician-reviewed.
- Some rules were added after looking at these cases' misses, so these numbers are not a held-out result. Measure new
  rule changes on cases that were not used to write them, and have an emergency-medicine doctor review the rules in
  `backend/app/safety/warning_signs.py` (draft).
