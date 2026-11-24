# Abuse controls and monitoring (QA P1-1, P1-2, P1-3)

Branch `claude/abuse-and-monitoring`. Nothing merged, deployed or migrated. Every new behaviour is off or
non-restrictive by default except P1-1, which is a bug fix. Re-signup design: `company/engineering/abuse-controls.md`.

## 1. Rate limits (P1-1), fixed

Before: the caller was a hash of the whole `Authorization` header, else the first `X-Forwarded-For` entry. Each
sign-in or refresh made a new token and therefore a new bucket; rotating the header bypassed the unauthenticated
limits; the first `X-Forwarded-For` entry is written by the client.

Now (`backend/app/core/ratelimit.py`):

* A bearer token that VERIFIES (same verifier as the routes: asymmetric keys, audience, issuer, expiry) is counted
  against its subject, the user id. New tokens of the same person share one bucket, per-minute and daily.
* No token, a token that does not verify, or a forged one is counted against the client address. Rotating or
  inventing `Authorization` values changes nothing.
* The client address is the socket peer. `X-Forwarded-For` is ignored unless `ADVISORAI_TRUSTED_PROXY_HOPS` is set,
  and then only the entry that many hops from the right is used (the part our own proxy wrote).
* Limit values are unchanged (`RULES`, `DAILY`, `GENERAL`, `AUTH_FAILURES`).
* The failed-sign-in counter is still per address.

### Render proxy setup

The container starts uvicorn with `--proxy-headers --forwarded-allow-ips=${FORWARDED_ALLOW_IPS:-127.0.0.1}`
(`backend/Dockerfile`), and `render.yaml` sets `FORWARDED_ALLOW_IPS=10.0.0.0/8` (the comment there says "confirm for
your region"). With that, uvicorn rewrites the socket peer to the right-most `X-Forwarded-For` entry that is not a
trusted proxy, and the rate limiter reads that peer. Rules:

1. Never set `FORWARDED_ALLOW_IPS=*`. Uvicorn would then believe the client-written left-most entry.
2. Leave `ADVISORAI_TRUSTED_PROXY_HOPS` unset (0) while uvicorn's setting is correct. Use it (set to 1 for Render's
   single proxy) only if the peer turns out to be the proxy's address for everyone, and then keep
   `FORWARDED_ALLOW_IPS` at the default so the two do not both rewrite.
3. After the next deploy, verify (the founder or an engineer, once): from one network send 31 requests to
   `/api/v1/shared/test` with a different forged `X-Forwarded-For: 1.2.3.N` each time. The 31st must be `429`. If
   it is `200`, the header is being trusted; if a second phone on mobile data is ALSO blocked, every caller shares
   the proxy's address and `TRUSTED_PROXY_HOPS=1` is needed. This could not be tested here: it needs the live Render
   proxy, and Render's actual range and header behaviour are not verified in this repository.

### Still true (not fixed)

* State is in memory, per instance, and lost on restart. A second instance doubles every limit. A database-backed
  daily counter for analyses was in the QA suggestion and is NOT built; the per-user budget share below is the
  database-backed cap.
* The token is verified twice per request (middleware, then the route). The JWKS keys are cached, so the cost is a
  signature check; not measured.
* Authenticated users behind one address (a clinic Wi-Fi) share only the auth-failure counter, not the others.

## 2. Free-report farming and shared budget (P1-2)

| Part | State |
| --- | --- |
| (b) Partner-code redemption cap and expiry | Built as a NEW migration file only: `supabase/migrations/20261126000001_partner_code_limits.sql`, rollback `supabase/rollback/20261126000001_partner_code_limits.down.sql`, test `supabase/tests/database/36_partner_code_limits.test.sql`. NOT applied, and the test was NOT run (no Postgres in this session). Columns are null by default = today's behaviour. A capped, expired or exhausted code gives the same error as an unknown one. The redeem function locks the partner row so two accounts cannot both take the last slot. Admin endpoint `PUT /api/v1/admin/partners/{id}/limits` (body `max_redemptions`, `expires_at`; a missing field clears that limit). Backend tests use a fake database. |
| (c) Per-user daily share of the AI budget | Built, default OFF. `ADVISORAI_AI_PER_USER_DAILY_SHARE` (0 to 1, default 0) times `ADVISORAI_AI_DAILY_BUDGET_INR` is one account's cap. Checked when an analysis starts, from that person's own `model_usage` rows for the UTC day (no new table or personal data); over the cap the answer is `429` "reached today's limit ... try again tomorrow" before any run or charge exists. It stops the next analysis, not one already running (spend is recorded as calls finish). The shared daily cap itself is unchanged. |
| (a) Deleted-account re-signup | Design note only, no code, no retained identifier: `company/engineering/abuse-controls.md`. |
| 80 percent budget alert, "busy, try tomorrow" screen | NOT built. The 429 text is new; the app shows server error text as received (QA P1-6 covers translation). |

Migration order: apply `20261126000001` after `20261125000002`, after a backup, by the founder. Rolling back loses any
limits already set.

## 3. Observability (P1-3)

| Item | State |
| --- | --- |
| `/health` (liveness) and `/health/ready` (database ping, 3 s) | Already existed (`backend/app/api/health.py`, path prefix `/api/v1`); tests added that readiness leaks nothing. Render's health check is `/api/v1/health`. |
| Structured error fields | The unhandled-error log line now ends with `event=unhandled_error error_type route method release env where`. `route` is the route TEMPLATE, never the raw path. No message, no body. The request id is already on every line. |
| Optional error tracker | `ADVISORAI_ERROR_TRACKER_DSN` (Sentry-compatible), OFF when unset. It also needs the `sentry_sdk` package, which is NOT a dependency (adding it changes `pyproject.toml` and `uv.lock`, a small follow-up, and deploying it is red). Without the package a set DSN logs a warning and the tracker stays off. When on: `send_default_pii=False`, no request bodies, no local variables, no tracing, and a `before_send` that keeps only the exception type, the stack frames and three tags, dropping messages, request, user, headers, breadcrumbs and extras. Tested with a fake event; not tested against a real tracker. |
| Alert hook | The existing optional `ADVISORAI_ALERT_WEBHOOK_URL`. New alerts, kind plus a short reason code only (no payload, no ids): `payment_failure` (checkout signature rejected, Razorpay `payment.failed`, amount or currency mismatch) and `webhook_signature_failure` (Razorpay signature, Play voided-check token, Play clinic RTDN token). One message per kind per 5 minutes, so a flood is one message. A failing webhook never fails the request. |

### What the founder must set up (all free tiers exist; none is created here)

1. Uptime monitor: any free HTTP monitor on `https://<backend host>/api/v1/health/ready`, alert on a non-200, every
   5 minutes. (`/health` only proves the process is up; `/health/ready` also proves the database answers. Note
   Render's free instance sleeps after 15 minutes idle, so a monitor also keeps it warm; that is a side effect, not a
   fix.) Account creation and any notification email are the founder's.
2. Alert webhook: create a Slack, Discord (Slack-compatible), Google Chat or Teams incoming webhook and set
   `ADVISORAI_ALERT_WEBHOOK_URL` in the Render dashboard. It carries no personal data.
3. Error tracker (optional): create a Sentry (or compatible) project, set `ADVISORAI_ERROR_TRACKER_DSN` in Render, and
   approve the follow-up that adds `sentry_sdk` to the backend dependencies. Check the tracker's data-residency and
   terms with counsel first, because it becomes a sub-processor even though events are scrubbed.
4. Optional abuse settings in Render: `ADVISORAI_AI_PER_USER_DAILY_SHARE` (for example 0.10, a choice, not a
   measured value), and `ADVISORAI_TRUSTED_PROXY_HOPS` only if step 3 of the proxy check says so.
5. Apply the partner-limits migration when ready, then set limits per code through the admin endpoint.

### Not done, still open from QA P1-3

Alerts for 5xx rate, a paid order with no ledger row, budget at 80 percent, a stale voided-check cron, and a
scheduled `admin_run_health` query. They need a scheduler or a database query, not just a hook.

## Risks

* The Render address handling is untested against the live proxy (section 1, step 3).
* `/api/v1/shared/{token}` paths are written to the request log line in full (`advisorai.request` logs the path),
  so a share token reaches the logs. Pre-existing, outside this change; worth redacting the segment.
* A user-share cap that is too low blocks honest heavy users; the default is off for that reason.
* The migration and its test have not run on any database.
* Ruff and the backend tests passed locally; the full 187-file unit suite was not run (QA notes it takes very long).

## Tests added

`tests/unit/test_rate_limits.py` (rotating tokens, rotating forged tokens, forged `X-Forwarded-For`, trusted hops,
daily caps across sign-ins), `test_user_daily_share_cap.py`, `test_partners_api.py` and `test_partner_service.py`
(limits), `test_payment_alerts.py`, `test_monitoring.py`.
