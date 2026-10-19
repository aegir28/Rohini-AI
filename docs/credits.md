# Credits

One credit pays for one analysis. Every account starts with **1 credit**; more are **₹50 each** (Razorpay).

## How it works

* `credit_ledger` is append-only; a balance is the sum of an account's rows. Rows are written only by `SECURITY DEFINER`
  functions that only the backend's system role may run (`app_system`). People can read their own rows, nothing else.
* Every row has a `ref` that is unique per account, so a retry never charges, grants or refunds twice:
  `signup`, `run:<run id>`, `refund:<run id>`, `order:<razorpay order id>`, `admin:<reference>`.
* **Charging**: `AnalysisStarter.start` spends one credit after the run row exists. No credit -> `402 INSUFFICIENT_CREDITS`
  (the run is marked failed with "No credits left", which is never auto-recovered). A retry of the same request is free.
  A re-analysis is an analysis and costs a credit.
* **Refunds**: when a run ends `failed`, `PostgresOrchestrationStore.finish_run` returns its credit (once; a run that
  was never charged gives nothing back). Runs the system starts to recover a failed first review are not charged.
* **Signup grant**: a trigger on `profiles` gives each new account `credit_settings.signup_credits` (default 1). Existing
  accounts were given 1 by the migration. Administrators can change it for new accounts only.

## Buying

1. The browser asks `POST /credits/orders {quantity}`; the server creates a Razorpay order (amount = quantity × price, in paise).
2. Razorpay Checkout opens in the browser. The key id is public; the key secret never leaves the server.
3. After payment the browser sends the proof to `POST /credits/confirm`; the server verifies
   `HMAC-SHA256(order_id|payment_id, key_secret)`, checks the order belongs to the caller, and adds the credits.
4. Razorpay also calls `POST /payments/razorpay/webhook` (signature = `HMAC-SHA256(raw body, webhook secret)`); this adds
   the credits even if the browser was closed. Both paths call the same idempotent database function, and the amount
   paid must equal the order's amount.

## Setting up (by the owner)

* Razorpay: create live API keys and a webhook for `payment.captured` pointing at
  `https://<backend>/api/v1/payments/razorpay/webhook`. Set `ADVISORAI_RAZORPAY_KEY_ID`, `ADVISORAI_RAZORPAY_KEY_SECRET`
  and `ADVISORAI_RAZORPAY_WEBHOOK_SECRET` on the backend service (never in git). Without them buying is switched off.
* Apply migration `20261030000001_credits.sql` through the `supabase-cloud-deploy` workflow (rollback:
  `supabase/rollback/20261030000001_credits.down.sql`).
* Business/legal: GST and invoicing for the ₹50 purchases, refund wording in the terms, and the DPDP consent text are for
  the owner and counsel to settle; the terms page says "Taxes and invoicing details will be shown here once confirmed".

## Administrators (`ADVISORAI_ADMIN_USER_IDS`)

* `POST /api/v1/admin/credits/grant {account_id, credits (-100..100), note, reference}` once per `reference`.
* `GET|PUT /api/v1/admin/credits/settings {signup_credits}`.

Everyone else gets 404. Setting `ADVISORAI_CREDITS_ENABLED=false` turns charging off (tests, internal use).
