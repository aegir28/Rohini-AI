# Weekly KPI snapshot (template)

Rule: **measured fields only.** A cell stays blank until a real measurement exists. No estimate, target or forecast goes in
this file; estimates live in `company/finance.md`. Synthetic and real data are never mixed: say which a number is from.
Owner: finance-analytics. Reviewed by CEO weekly; founder sees it in the weekly note.

Week starting (Monday): ________   Prepared on: ________   Data mode of every figure below (synthetic / real): ________

## A. Trust gates (of 3) - from `registry/release_gates.yaml`
| Gate | Status today (read from the file, not guessed) | Date checked |
| --- | --- | --- |
| OpenAI zero-data-retention approval | | |
| Legal and regulatory review | | |
| Retention, deletion, backup review | | |
Gates closed: ___ of 3

## B. AI cost (source: `public.model_usage` and `/api/v1/admin/metrics`; see `finance/measurement-plan.md`)
| Field | This week | Last week | Source / query |
| --- | --- | --- | --- |
| Synthetic full-plan cases run (count) | | | model_usage grouped by run_id |
| Model calls per case (mean) | | | |
| Input tokens per case (mean, p95) | | | |
| Output tokens per case, incl. reasoning (mean, p95) | | | |
| Cached input tokens per case (mean) | | | `cached_in=` log field |
| Cost per case, USD (mean, p50, p95), from ledger | | | sum(cost_micro_usd)/1e6 per run |
| Cost per case, INR at the rate used | | | rate used: ___ |
| Calls with unpriced model (must be 0) | | | |
| Failed / partial runs (count, %) | | | workflow_runs.status |
| Re-asks (count, % of specialist calls) | | | |
| Run latency p50 / p95 (s) | | | |
| Cases where cost > per-run budget cap | | | |

## C. Money in (leave blank until payments are live)
| Field | This week | Source |
| --- | --- | --- |
| Paid orders (count) by pack | | credit_orders |
| Gross receipts INR | | Razorpay / Play Console |
| Play service fee charged INR / effective % | | Play Console statement |
| Razorpay fee INR / effective % | | Razorpay settlement report |
| Refunds (count, INR) | | |
| Reports returned after a failed analysis (count) | | credit_ledger reason refund |
| Free reports consumed (count) | | credit_ledger signup spent |

## D. Fixed costs actually paid (invoices only; founder pays, bots do not)
| Item | Invoice INR | Invoice date |
| --- | --- | --- |
| Render | | |
| Supabase | | |
| Other | | |

## E. Clinics (from `company/clinic-tracker.md`, measured only)
Clinics researched / contacted / verified / active weekly: ___ / ___ / ___ / ___
Requests answered within a day: ___   No-show rate: ___   Minutes saved per case opened: ___ (method stated: ___)

## F. Notes
Anything that changed definitions this week (model, prompt, plan routed/all_enabled, reasoning effort): ________
