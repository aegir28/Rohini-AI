# Observability (cost-neutral, no raw medical content)

Blueprint p. 39: measure cost, latency and quality per step **without logging raw medical content**.

## What exists

| Signal | Where | Notes |
| --- | --- | --- |
| Request ID | `X-Request-ID` header, every log line, every error envelope | Caller-supplied IDs are sanitised; echoed on every response, including CORS preflights and 500s. |
| Request log | `advisorai.request`: `METHOD path -> status in N ms` | **Path only**: query strings and bodies can hold personal data and are never logged. |
| Log redaction | `RedactingFormatter` | JWTs, `Bearer` values, `token=` / `apikey=` pairs and connection-string passwords are redacted; `httpx` request logging is silenced. |
| Errors | `advisorai.errors` | Exception text and traceback are logged server-side and never sent to the client. |
| Audit | `public.audit_logs` (append-only) | Who did what to which id, when, from which request: ids and actions only (ADR 0006). |
| Run + step state | `workflow_runs`, `workflow_steps` | Status, attempts, `started_at` / `finished_at` (so per-step latency), short `error_code`, fixed notes. No content, no prompts (ADR 0008). |
| Worker | `advisorai.worker`, `advisorai.workflow` | Lease lost, takeover, node type unavailable, engine crash: all by id and type, never by message. |
| Liveness / readiness | `GET /health`, `GET /health/ready` | Readiness checks the database; neither returns connection details. |

## Useful queries (run as the database owner, e.g. in the Supabase SQL editor)

```sql
-- Step latency by node (seconds), last 7 days
select node, count(*) n, round(avg(extract(epoch from finished_at - started_at))::numeric, 2) avg_s,
       max(extract(epoch from finished_at - started_at))::numeric(10,2) max_s
from workflow_steps where finished_at > now() - interval '7 days' and status in ('done', 'warning')
group by node order by avg_s desc;

-- Failures and retries by node and machine code
select node, error_code, count(*) failures, sum(attempts - 1) retries
from workflow_steps where status = 'failed' group by node, error_code order by failures desc;

-- Run outcomes
select status, count(*), round(avg(extract(epoch from finished_at - started_at))::numeric, 1) avg_s
from workflow_runs where finished_at is not null group by status;

-- Runs stuck (lease expired, not finished)
select id, attempts, locked_until from workflow_runs where status = 'running' and locked_until < now();
```

## AI gateway (ADR 0011)

Every model call leaves, and only leaves, ids, counters and codes:

- **`public.model_usage`**: one row per call. Owners can read their own; the backend writes on the system path.

```sql
-- Spend and volume per day and model (cost is NULL for models with no price entered yet)
select date_trunc('day', created_at) d, model, count(*) calls, sum(input_tokens) tin, sum(output_tokens) tout,
       sum(cost_micro_usd) / 1e6 as usd
from model_usage group by 1, 2 order by 1 desc;
-- Failure mix
select outcome, count(*) from model_usage group by 1 order by 2 desc;
-- Calls that needed retries
select count(*) filter (where attempts > 1) retried, count(*) total from model_usage;
```

- **Audit**: action `ai.call` (model, provider, tier, attempts, outcome, step). **Logs**: `advisorai.ai` lines with
  outcome, model, tier, tokens, latency and ids; never a prompt, response or document text.
- **In-process counters** (`gateway.metrics.snapshot()`): `calls_ok`, `provider_calls`, `provider_errors`, `retries`,
  `schema_failures`, `pii_blocked`, `redactions`, `input_tokens`, `output_tokens`, `cost_micro_usd`, `failed.<code>`,
  `provider_ambiguous` (a sent call whose outcome is unknown: never retried, recorded at its worst-case cost),
  `ledger_write_failed`, `budget_reservation_held`, `budget_ledger_blocked` (see ADR 0012, accounting invariant).

## Run id, traces and run health (Session 5)

- **Run id on every line.** Log lines read `... [request id] run=<run id> logger: message`. The run id is bound when the
  runner drives a run and when any stage endpoint is called (`app/core/run_context.py`); outside a run it is `run=-`.
  Grep one run end to end: `grep "run=<id>" backend.log`.
- **Spans.** `app/core/tracing.py` opens OpenTelemetry spans for `run`, `stage` (id, attempt), `model.call` (task,
  tier, stage) and `n8n.start`. Attributes are ids, codes and numbers only, and each span carries
  `advisorai.run_id`. The backend hands n8n a W3C `traceparent` header so an n8n execution joins the same trace.
  `opentelemetry-api` is **optional**: without it spans are a no-op. To export, install `opentelemetry-sdk` and
  `opentelemetry-exporter-otlp`, set `OTEL_EXPORTER_OTLP_ENDPOINT` and initialise the SDK at start-up (not done in this
  repository yet: nothing here ships a collector, so no traces leave the process today).
- **Run health.** `GET /api/v1/admin/metrics/runs?days=7` (administrators only) returns failed-run rate, p50/p95 run
  seconds, mean and p95 cost per run (micro-USD) and active runs; `&format=prometheus` returns the same as Prometheus
  gauges (`advisorai_run_failed_rate`, `advisorai_run_seconds_p95`, `advisorai_run_cost_micro_usd_avg`,
  `advisorai_run_cost_micro_usd_p95`, `advisorai_runs_active`). It reads `public.admin_run_health` (migration
  `20261101000002`). Per-run and per-stage cost: `/admin/costs/runs`, `/admin/runs/{id}/cost`.

### Example alert rules (Prometheus syntax; scrape the endpoint with an administrator bearer token)

```yaml
groups:
  - name: advisorai
    rules:
      - alert: AnalysisFailureRateHigh
        expr: advisorai_run_failed_rate > 0.10 and advisorai_runs_window >= 20
        for: 15m
        annotations: {summary: "More than 10% of analyses failed in the last window"}
      - alert: AnalysisSlow
        expr: advisorai_run_seconds_p95 > 240      # the hard deadline is 300 s
        for: 15m
        annotations: {summary: "p95 analysis time is near the hard deadline"}
      - alert: CostPerRunHigh
        expr: advisorai_run_cost_micro_usd_avg > 60000   # ~USD 0.06; the reference run costs ~0.036
        for: 1h
        annotations: {summary: "Mean model cost per run is well above the baseline"}
      - alert: RunsStuck
        expr: advisorai_runs_active > 10
        for: 20m
        annotations: {summary: "Many runs are still active; check the watchdog"}
```

Without Prometheus, the same checks are the SQL queries above plus the `/admin/metrics/runs` JSON from a cron job.
Money invariants worth an alert of their own: a failed run with no `refund:<run>` row in `credit_ledger`, and a paid
`credit_orders` row with no matching ledger row.

## Deferred (and why)

- `GET /admin/metrics` and the internal ops page: they need an admin role, which is not defined yet. Until then the
  queries above are the dashboard.
- An error tracker (blueprint: a free-tier tool "configured to scrub request bodies"). When added it **must** scrub
  request bodies: here they can contain free text a person typed about their health.
- Alerting / uptime monitoring.
