# Gate: sensitive_log_review_hosting. Checklist for the LIVE hosting logs

Status: code fixes done on branch `claude/gate-data-rights` (not merged, not deployed). The hosting side below is for the founder (or an operator given read access). A bot cannot mark this gate PASS. Record the result (date, who, window searched, hits) outside git and give the evidence id.

What the code now guarantees (after deploy): request log line is `METHOD path -> status in N ms` with the query string dropped and every `/shared/<token>`, UUID and token-like path segment replaced; the uvicorn access log (which prints raw path and query) is off (`--no-access-log` in `backend/Dockerfile`, plus disabled in `configure_logging`); tracebacks in log lines print the exception type and code location only, never the message; Authorization/Cookie/Bearer/JWT/`token=` values are redacted by the formatter; no request or response body is logged. Tests: `backend/tests/unit/test_log_hygiene.py`.

IMPORTANT: logs written BEFORE this deploy may still hold share tokens (old access log) or exception messages. Search the whole retention window, and note the oldest line.

## Use only synthetic accounts while testing
Do the "trigger" steps with a synthetic account and fictional records, then search for those exact strings.

## 1. Render (backend service, Logs tab, set range to the full retention window)
| # | Search (Render log filter) | Expected | Why |
|---|---|---|---|
| R1 | `shared/` | only `shared/[redacted]` or `shared/{token}`; no 20+ character value after it | share-link tokens in paths |
| R2 | `token=` , `access_token`, `apikey`, `signature` | no value after `=` other than `[redacted]` | signed URLs / query tokens |
| R3 | `eyJ` | no hits | raw JWTs |
| R4 | `Bearer ` | only `Bearer [redacted]` | auth header |
| R5 | `Cookie`, `Set-Cookie`, `Authorization` | none, or `[redacted]` | headers |
| R6 | `?` in request lines: search `advisorai.request` then look for `?` | none | query strings |
| R7 | `sk-` , `postgresql://`, `postgres://` | none (or `[redacted-key]` / `:[redacted]@`) | provider keys, DB passwords |
| R8 | `Traceback` , `Error:` , `ValidationError` followed by quoted text | type and file:line only, no quoted data | exception bodies |
| R9 | The synthetic test strings you typed (patient name, a medicine, a concern sentence, a share note, a ticket message) | no hits | content leakage |
| R10 | `uvicorn.access` or lines like `"GET /api/v1/... HTTP/1.1"` | none (access log off) | raw paths with tokens |
| R11 | `fcm`, `push` | only status codes and `fcm_invalid_token`; no device token (long string) | push logs |
| R12 | `@` (emails) and `+91` (phones) | none | contact data |
Trigger first (synthetic account): open a share link, upload a fictional file, chat, send a privacy concern, export data, withdraw consent, cause one error (wrong id). Then run R1-R12 again on the new lines.
Also check: Settings > Environment: `ADVISORAI_LOG_LEVEL` is INFO or higher (no DEBUG). Log drains / third-party log sinks attached? List them: each is a sub-processor.

## 2. Supabase (Dashboard > Logs)
| # | Where | Check | Expected |
|---|---|---|---|
| S1 | Postgres logs | search a synthetic fact text and a patient name | no hits (statement logging must be off; `log_statement` = none) |
| S2 | Postgres logs | search `ERROR` entries with `DETAIL:` | `DETAIL: Failing row contains (...)` quotes row values: note any; the backend uses codes, but DB constraint errors can quote data |
| S3 | API (PostgREST) logs | search `case_share`, `token` | no raw token in a URL; the app calls functions by body |
| S4 | Auth logs | review fields shown | email and IP exist by design: confirm retention is acceptable, note it |
| S5 | Storage logs | object paths | paths hold `owner/case/document` ids, no names |
| S6 | Settings | Log drains / extensions `pg_stat_statements` | if on, statements may hold literals: check what is stored |
| S7 | Database > Reports/Query performance | slow-query text | no literals of health text |

## 3. Netlify (Site > Logs and Analytics; Functions logs if any)
| # | Check | Expected |
|---|---|---|
| N1 | Request/CDN logs: look at the `/shared/<token>` page path | The page path contains the token by design (a doctor opens it). Confirm who can read these logs (team seats), and that analytics/log drains are off or restricted. Expected: no analytics script and no log drain on the site. Note any finding for counsel |
| N2 | Build logs | no env var values printed (`NEXT_PUBLIC_*` are public; no service keys) |
| N3 | Function / edge logs | none expected for a static site; if present, no bodies |
| N4 | Response headers on a `/shared/x` page (browser dev tools) | `Referrer-Policy: strict-origin-when-cross-origin` globally and the page's `<meta name="referrer" content="no-referrer">` (added in this branch) |
| N5 | Deploy previews | no preview pointing at the live backend (gate `preview_backend_isolation`) |

## 4. Result record
Date, reviewer, windows searched per service, number of hits per row, redactions or deletions done, follow-ups. If any hit shows a real token or health text: rotate/revoke (share links: revoke; secrets: rotate), tell the founder at once, and log it in `company/decision-log.md`.
