# Credits

One credit pays for one analysis. Every account starts with **1 credit**; more are bought in **packs** (Razorpay: UPI,
cards, netbanking). The packs, their credits, prices and labels live in the database (`credit_settings.packs`), never in
the code or the app.

## How it works

* `credit_ledger` is append-only; a balance is the sum of an account's rows. Rows are written only by `SECURITY DEFINER`
  functions that only the backend's system role may run (`app_system`). People can read their own rows, nothing else.
* Every row has a `ref` that is unique per account, so a retry never charges, grants or refunds twice:
  `signup`, `run:<run id>`, `refund:<run id>`, `order:<razorpay order id>`, `payment_refund:<razorpay refund id>`,
  `admin:<reference>`.
* **Charging**: `AnalysisStarter.start` spends one credit after the run row exists. No credit -> `402 INSUFFICIENT_CREDITS`
  (the run is marked failed with "No credits left", which is never auto-recovered). A retry of the same request is free.
  A re-analysis is an analysis and costs a credit.
* **Refunds of a failed analysis**: when a run ends `failed`, `PostgresOrchestrationStore.finish_run` returns its credit
  (once; a run that was never charged gives nothing back). Runs the system starts to recover a failed first review are not
  charged.
* **Signup grant**: a trigger on `profiles` gives each new account `credit_settings.signup_credits` (default 1). Existing
  accounts were given 1 by the migration. Administrators can change it for new accounts only.

## Buying

1. `GET /credits` lists the packs on sale (`packs`: id, credits, price in paise, label) when buying is on. The app shows
   them; it never sends an amount.
2. The browser asks `POST /credits/orders {pack_id}`; the server looks the pack up, creates a Razorpay order for **the
   pack's price** (paise) and returns the order id and the public key id only.
3. Razorpay Checkout opens in the browser. The key secret never leaves the server.
4. After payment the browser sends the proof to `POST /credits/confirm`. The server (a) verifies
   `HMAC-SHA256(order_id|payment_id, key_secret)`, (b) checks the order is the caller's, (c) **asks Razorpay for the payment**
   and requires `status = captured` for this order, and (d) requires its amount to equal the order's. Only then are the
   credits added. A payment that is not captured yet adds nothing here (the person sees "still confirming"); the webhook
   adds it when Razorpay captures it.
5. Razorpay also calls `POST /payments/razorpay/webhook` (signature = `HMAC-SHA256(raw body, webhook secret)`):
   * `payment.captured` / `order.paid` add the credits (even if the browser was closed). A wrong amount or an unknown order
     adds nothing and is acknowledged with 200 (a retry could never succeed).
   * `payment.failed` adds nothing; it is only recorded.
   * `refund.processed` takes back the credits that the refund pays for (see below).
   Every handled notice is recorded once in `credit_payment_events` (ids only, no personal data).
6. Confirmation and webhook call the same idempotent database function: the credits are added **once** (ledger ref
   `order:<razorpay order id>`), whichever arrives first, however many times each is repeated.

Failed, cancelled or abandoned payments never add anything: an order only becomes `paid` through step 4 or 5.

## Refunds and debt

Refund a payment in the **Razorpay dashboard**; the `refund.processed` notice does the rest.
`credit_order_refund` removes `floor(order credits x refunded share)`, counted over all of the order's refunds, so partial
refunds add up and never exceed the order. The ledger row has reason `refund` and ref `payment_refund:<refund id>` (a repeat
of the same refund id changes nothing).

If the refunded credits were already spent, the balance goes **negative internally** (a debt). People never see a negative
number: the app shows 0 and "Add credits to continue". A new analysis is refused (`402`) until the balance is positive again,
and the next purchase pays the debt first (the balance is the sum of the rows, so +5 on -4 gives 1).

## The buy switch

* **Server**: `ADVISORAI_PAYMENTS_ENABLED` (default **false**). Off: `can_buy` is false, `packs` is empty, `POST /credits/orders`
  answers "not available". Payments already made still count (confirmation and webhook keep working).
* **Build**: `NEXT_PUBLIC_BUY_CREDITS=false` hides the buy button and the "Add credits" window in that build. The app build
  (`NEXT_PUBLIC_TARGET=app`) never sells credits, whatever the flag says (Google Play Billing rules; see
  `docs/play-billing-plan.md` if present).

Both must allow buying for the button to work.

## Setting up (by the owner) - test mode first

1. Razorpay Dashboard in **Test Mode**: Settings -> API Keys -> generate **test** keys (`rzp_test_...`).
2. Webhook (Settings -> Webhooks): URL `https://<backend>/api/v1/payments/razorpay/webhook`, events `payment.captured`,
   `payment.failed`, `refund.processed`, and a secret you choose. (Locally, expose the backend with a tunnel.)
3. On the backend service set `ADVISORAI_RAZORPAY_KEY_ID`, `ADVISORAI_RAZORPAY_KEY_SECRET`, `ADVISORAI_RAZORPAY_WEBHOOK_SECRET`
   (environment variables only - never in git, the app, or logs) and `ADVISORAI_PAYMENTS_ENABLED=true`.
4. Apply migration `20261103000001_razorpay_credit_packs_and_refunds.sql` through the `supabase-cloud-deploy` workflow
   (rollback: `supabase/rollback/20261103000001_razorpay_credit_packs_and_refunds.down.sql`). It must be applied **before** the
   backend that reads the packs is deployed.
5. Try a test payment with Razorpay's test UPI id / test cards, then a refund from the dashboard, and watch the balance.
6. For live: replace the three variables with live-mode values and re-create the webhook in Live Mode. Nothing else changes.

### Changing the packs (placeholder prices today)

Packs are one JSON list; the database validates it (1-10 packs; `id` lowercase slug, `credits` 1-100, `price_paise` 100 to
10,000,000, `label` up to 40 characters; unique ids):

```sql
select public.credit_packs_set('[
  {"id":"pack_1","credits":1,"price_paise":5000,"label":"1 credit"},
  {"id":"pack_5","credits":5,"price_paise":22500,"label":"5 credits"},
  {"id":"pack_20","credits":20,"price_paise":80000,"label":"20 credits"}
]'::jsonb);
```

Run it as the database owner. A change applies to the next order; orders already created keep their price.

### Business / legal

GST and invoicing for the purchases, refund wording in the terms, and the DPDP consent text are for the owner and counsel to
settle; the terms page says "Taxes and invoicing details will be shown here once confirmed".

## Administrators (`ADVISORAI_ADMIN_USER_IDS`)

* `POST /api/v1/admin/credits/grant {account_id, credits (-100..100), note, reference}` once per `reference`. A negative
  grant (admin adjust) is refused if it would take the balance below zero.
* `GET|PUT /api/v1/admin/credits/settings {signup_credits}`.

Everyone else gets 404. Setting `ADVISORAI_CREDITS_ENABLED=false` turns charging off (tests, internal use).
