# Gates 8 and 9: data rights workflows and sensitive-log review

Branch `claude/gate-data-rights`. Not merged, not deployed, migration not applied, no live database touched, synthetic data only. No gate is marked PASS: that needs a phone test and live evidence (see the end).

## A. Data rights (gate data_rights_workflows)
Entry point in the app: Settings > "My data and privacy" (`/profile/privacy`). English and Hindi (and Hinglish) in `frontend/src/i18n/data-rights-text.ts`.

| Right | What the person does | What happens | Code |
| --- | --- | --- | --- |
| Export | Hub > Download my data > Prepare > Save / Share / Copy / Read | `GET /api/v1/me/data-export` runs `public.export_my_data()` as the signed-in user (SECURITY DEFINER, empty search_path, no parameter, every block filtered by `auth.uid()`): profile, people, cases, documents (metadata), reports and results, chat, share links (no token hash), share feedback and fact checks, appointments, reminder choices, clinic data, credits, usage, tickets, device list (no token), activity log (action and time only). Attachment, `no-store`, rate limit 3 per hour and 10 per day, audit row `data.export` with a count only | `backend/app/api/data_rights.py`, `services/data_rights.py`, migration |
| Correction | Hub > Correct my details (one sheet: own age/sex/pregnancy, family names and details); on a report: "Report a problem with this report" | Existing editors unchanged. The wrong-report button files a `report_error` ticket for that case; status (Received, Being looked at, Resolved, Closed) and our short reply are shown under My requests | `wrong-report-button.tsx`, `requests/page.tsx` |
| Deletion | Hub > Delete my account (existing typed-word screen) | Same order as before, now also erases rows that had no cascade (report_downloads, error_reports, sample_ratings), and the screen shows a receipt: counts removed, files removed, what is kept and why (paid orders without the owner id, earlier audit rows, backups). `POST /me/account-deletion` returns 204 unless `{"receipt": true}` (the app sends it), so older clients are unaffected | `services/account.py`, `deletion-receipt.tsx` |
| Withdraw consent | Hub > Withdraw all consents > confirm | `POST /me/consent/withdraw`: all share links revoked, push devices removed, SMS reminders stopped and the stored number erased, app consent cleared (consent screen shows again). Cases are kept. Stopping AI on one case = delete that case (hub explains, links to cases). Per-link "Stop sharing" lives on the other branch | `consent_withdraw_all()` |
| Grievance | Hub > Contact and grievance officer; Requests > Report a privacy concern | Shows `NEXT_PUBLIC_SUPPORT_CONTACT`, `NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME`, `NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL`; each hidden when empty or malformed, nothing invented. The concern form stores a `support_tickets` row; admins see and answer it at `/admin/support` | `config/grievance.ts`, `grievance-card.tsx`, `admin/support/page.tsx` |

Database: ONE new migration `supabase/migrations/20261127000006_data_rights.sql` with rollback `supabase/rollback/20261127000006_data_rights.down.sql` and a scratch-DB test `supabase/tests/database/37_data_rights.test.sql` (never run). New table `support_tickets` (RLS forced, no grants; functions only). Ticket caps in SQL: 5 per 24 h, 20 open. `account_erase_prepare` is replaced (same paid-order logic plus the three deletes). Audit entries carry codes and counts only; ticket text and export content never reach the audit log or logs.

Flags: none needed. The new routes and screens are additive; deletion keeps its 204 default; the only visible change to existing screens is one Settings row and one button on the report.

Findings from the deletion audit (static, from the migrations): every table with a user column cascades from `auth.users` except `audit_logs` (kept on purpose, ids and codes), `registry_reviews` (administrator's review record, kept), and `report_downloads`, `error_reports`, `sample_ratings` (fixed by the new migration).

### Tests
- `backend/tests/unit/test_data_rights.py` (22): export runs as the caller, no id from the request, JSON readable, audit content-free, withdraw, ticket validation (strict body, no owner/status fields), 429 and 404 mapping, admin hidden from others, receipt, rate limits.
- `backend/tests/unit/test_data_rights_migration.py` (10): parses ALL migrations; fails if a table with a user column is missing from the export or is neither cascaded nor erased nor listed as kept; security-definer pattern, grants, owner-only filters, rollback. Mutation-checked.
- `backend/tests/unit/test_account_deletion.py` updated for the counts step.
- `frontend/src/__tests__/app/data-rights.test.tsx`: grievance hidden when empty, Hindi parity and placeholders, receipt, wire decoding. Existing contract tests updated.

## B. Log review (gate sensitive_log_review_hosting)
Audit of every logger call, the request middleware, the error boundary, the monitoring hook and push/notice logs. Findings and fixes:
1. Request log printed the raw path, so `/api/v1/shared/{token}` tokens were logged. Now `safe_path()` (`core/log_safety.py`): query dropped, segment after `shared`, UUIDs and 20+ character token-like segments replaced.
2. uvicorn's own access log (raw path plus query string) was on. Off in `configure_logging` and `--no-access-log` in the Dockerfile.
3. Six call sites logged with `exc_info=True` (budget, audit writer, documents, appointment notices, credit refund), which prints the exception message (can quote a row). The formatter now prints only type and code locations for any exception.
4. Formatter also redacts `/shared/<x>`, Cookie, Set-Cookie and Authorization values.
5. Already safe: bodies never logged, 422 drops `input`, error tracker scrubs events, push logs hold status codes only, reminder logs hold channel and error type.
Also: shared page has `referrer: no-referrer` and `noindex` metadata.
Tests: `backend/tests/unit/test_log_hygiene.py` fail if a log line holds a token, bearer, cookie, query string, fixture patient name or exception text. Founder checklist for live Render, Supabase, Netlify: `company/launch/gates/log-review.md`.

## Gaps and honest limits
- Nothing ran against a database: the SQL is checked as text and by fakes. Apply the migration to a scratch project and run test 37 first.
- Original uploaded files are not in the export (only metadata); a person opens each case for them.
- Phone behaviour of Save file is unproven: Android WebView may not honour a blob download. Share and Copy as text are the fallbacks; test them.
- A person's own name from Google sign-in cannot be edited in the app (correct it in the Google account); only age/sex/pregnancy and family names are editable.
- Old logs may still hold tokens from before the deploy (see the checklist).
- Export size is unbounded (one JSON in memory); fine for test accounts, revisit before real use.
- Retention of grievance tickets after account deletion (now deleted with the account) and the retained-items wording need counsel [LAWYER REVIEW]. The grievance officer must be appointed by the founder; values come only from build config.
- Deletion receipt is shown inside the app layout; if the layout reacts to the now-invalid session before the person taps Done, the receipt could vanish: verify on a phone.
- Netlify access logs necessarily contain the `/shared/<token>` page path; this is for counsel and the log review.

## Founder phone test (synthetic account, Hindi and English)
1. Settings > My data and privacy appears; every row opens in one tap.
2. Download: prepare, see section counts, try Save, Share, Copy; open the copied text and check no other person's data.
3. Correct my details: change age, edit a family member; reopen to confirm.
4. Open a report > "Report a problem with this report"; send; see it under My requests as Received; in the admin console set Resolved with a reply; see it on the phone.
5. Withdraw all consents with a live share link and push on: link stops working for a doctor, notices stop, consent screen returns.
6. Contact screen: empty config shows the "not published" line; with the three NEXT_PUBLIC values set, name and email show and email opens mail.
7. Send a privacy concern; send 6 quickly to see the calm limit message.
8. Delete a test account: receipt screen lists counts and kept items; then confirm sign-in is gone.
9. Switch to Hindi and repeat 1, 4, 8 for wording.
