# Credits (shown to people as "reports")

One report pays for one analysis. Every account starts with **1 free report**; more are bought as **one-time plans**
(rupees only; Razorpay on a website, Google Play Billing in the Android app). People see the word **report**, never "credit": `credit` stays in
code, tables and functions. The plans, their reports, their prices in each currency and their labels live in the database
(`credit_settings.packs`), never in the code or the app.

## The plans (current prices, one-time payments, no subscription)

**Rupees only.** The first report is free (the signup grant, `credit_settings.signup_credits` = 1). The app shows rupees
everywhere and has no "Change currency" link (`CURRENCIES` in `frontend/src/features/credits/currency.ts`).

| Plan (id) | Reports | Price (INR, GST included) | Per report (shown on the card) | Play product |
| --- | --- | --- | --- | --- |
| Free | 1 on signup | ₹0 | - | - |
| Single (`pack_1`) | 1 | ₹99 (9900 paise) | ₹99 | `rohini_single` |
| Family (`pack_3`, "Most popular") | 3 | ₹499 (49900 paise) | ₹166 | `rohini_family` |
| Care (`pack_10`) | 10 | ₹1,399 (139900 paise) | ₹140 | `rohini_care` |

The database requires a USD price on every plan, so each also holds one (119 / 599 / 1699 cents). It is **never shown** and
only exists to satisfy the database rules; the Android app is priced by Google Play (you set rupee prices in Play Console).
If a website with Razorpay is ever run, note that its order endpoint still accepts a currency: turn it into rupees-only
there before enabling payments, or set USD figures you are happy to sell at.

**Moving the live database to these plans** is one guarded, ready-to-run step (not run by anyone yet):
`supabase/ops/credit_packs_new_prices.sql` (undo: `credit_packs_new_prices.rollback.sql`). It also moves the Google Play
product mapping to the new ids. The plans of 2026-11-05 (1 / 5 / 20 reports, ₹199 / ₹799 / ₹2,499; ids `pack_5`, `pack_20`)
are superseded; the text further down about them is kept only as history.

* Each price is its own fixed number. **Nothing is converted between currencies by a rate.**
* "Per report" is only a display: the plan price divided by its reports, rounded to the nearest paisa or cent, then shown as
  whole rupees (₹159.80 shows as ₹160, ₹124.95 as ₹125) or dollars and cents ($1.598 shows as $1.60, $1.2495 as $1.25).
* Currency shown: INR when the phone's time zone is India, the screen language is Hindi, or the browser region is India;
  USD otherwise. A small "Change currency" link flips it and remembers the choice. The exact price and currency are always
  on the card before paying; INR shows "Prices include GST."; USD has no GST wording.

### What every plan includes (shown under the cards)

Only things the app really does today; each line has a test that reads the code behind it
(`frontend/src/__tests__/credits/included-features.test.tsx`), so a claim cannot outlive its feature.

| Line on the screen | Where it lives |
| --- | --- |
| Reports in English and Hindi (Hinglish also exists, not advertised) | `frontend/src/domain/case-report.ts` (`LANGS`), the report language setting |
| Upload prescriptions, lab reports and scan reports (PDF or photo) | `frontend/src/lib/upload-rules.ts` (PDF, JPG, PNG, WebP, HEIC), `backend/app/casemodel/classify.py` (prescription, lab, imaging report) |
| A plain-language summary | `CaseReport.in_short` / `understanding` ("in simple words") |
| Questions to ask your doctor | the "5 + 5 questions" in the report (`printable-report.tsx`, `report.questions.*`) |
| Warning signs to watch for | `CaseReport.red_flags` and the urgent banner |
| Save your report as a PDF (website only) | report menu "Download report (PDF)" opens the print view, which the browser saves as a PDF; not verified inside the phone app's web view, so the app does not list it |
| A report comes back automatically if an analysis does not finish | `credits_refund_run` (once per run) |

Under the list: "Preparation for your doctor visit, not a diagnosis. Rohini AI does not diagnose, prescribe or give
treatment advice." No line promises a diagnosis, a prescription, treatment advice, accuracy figures or response times.

**Patient profiles are deliberately NOT on the cards.** The app has one limit for every account (the owner plus
`ADVISORAI_MAX_FAMILY_MEMBERS` others, default 4, so 5 people; `PERSON_LIMIT_REACHED` in `backend/app/services/people.py`).
There is no per-plan limit (Single 1 / Family 5 / Care 10), because a plan is not stored on an account (reports are one-time
purchases). Building it needs: a rule that turns paid orders into a limit (for example the largest pack ever bought), the
limit applied in `PeopleService` instead of the global setting, a decision for the Free plan and for existing accounts that
already hold more profiles than their new limit, and screens that explain a refusal. Until then no card or list line states a
profile count.

## How it works

* `credit_ledger` is append-only; a balance is the sum of an account's rows. Rows are written only by `SECURITY DEFINER`
  functions that only the backend's system role may run (`app_system`). People can read their own rows, nothing else.
* Every row has a `ref` that is unique per account, so a retry never charges, grants or refunds twice:
  `signup`, `run:<run id>`, `refund:<run id>`, `order:<razorpay order id>`, `payment_refund:<razorpay refund id>`,
  `admin:<reference>`.
* **Charging**: `AnalysisStarter.start` spends one report after the run row exists. None left -> `402 INSUFFICIENT_CREDITS`
  (the run is marked failed with "No reports left", which is never auto-recovered). A retry of the same request is free.
  A re-analysis is an analysis and costs a report.
* **Refunds of a failed analysis**: when a run ends `failed`, `PostgresOrchestrationStore.finish_run` returns its report
  (once; a run that was never charged gives nothing back).
* **Signup grant**: a trigger on `profiles` gives each new account `credit_settings.signup_credits` (default 1).

## Buying

1. `GET /credits` lists the plans (`packs`: id, credits, label, `prices {INR, USD}` in minor units) **whether or not buying is
   on**, so a screen can show them. `can_buy` says whether a purchase can start.
2. The browser asks `POST /credits/orders {pack_id, currency}`. The server looks the plan up, takes **that plan's own price in
   that currency**, creates a Razorpay order in that currency and returns the order id and the public key id only. The
   database refuses an order whose pack, reports or amount do not match the plans on sale (`CR005`).
3. Razorpay Checkout opens in the browser. The key secret never leaves the server.
4. After payment the browser sends the proof to `POST /credits/confirm`. The server (a) verifies
   `HMAC-SHA256(order_id|payment_id, key_secret)`, (b) checks the order is the caller's, (c) **asks Razorpay for the payment**
   and requires `status = captured` for this order, and (d) requires its **amount and currency** to equal the order's. Only
   then are the reports added. A payment that is not captured yet adds nothing here (the person sees "still confirming");
   the webhook adds it when Razorpay captures it.
5. Razorpay also calls `POST /payments/razorpay/webhook` (signature = `HMAC-SHA256(raw body, webhook secret)`):
   * `payment.captured` / `order.paid` add the reports (even if the browser was closed). A wrong amount, a wrong currency or
     an unknown order adds nothing and is acknowledged with 200 (a retry could never succeed).
   * `payment.failed` adds nothing; it is only recorded.
   * `refund.processed` takes back the reports that the refund pays for (see below).
   Every handled notice is recorded once in `credit_payment_events` (ids only, no personal data).
6. Confirmation and webhook call the same idempotent database function: the reports are added **once** (ledger ref
   `order:<razorpay order id>`), whichever arrives first, however many times each is repeated.

Failed, cancelled or abandoned payments never add anything: an order only becomes `paid` through step 4 or 5.

If Razorpay refuses a **USD** order (for example because international payments are not enabled on the account) the person
sees only "Payments in this currency are not available right now." (error code `PAYMENTS_CURRENCY_UNAVAILABLE`, which is
never shown); rupees keep working. No provider name or raw error reaches the screen.

## Refunds and debt

Refund a payment in the **Razorpay dashboard**; the `refund.processed` notice does the rest, in the payment's own currency.
`credit_order_refund_checked` removes `floor(order reports x refunded share)`, counted over all of the order's refunds, so
partial refunds add up and never exceed the order. The ledger row has reason `refund` and ref `payment_refund:<refund id>`
(a repeat of the same refund id changes nothing). A refund in another currency than the order's takes nothing back.

If the refunded reports were already spent, the balance goes **negative internally** (a debt). People never see a negative
number: the app shows "No reports left" and "Buy more reports to continue." A new analysis is refused (`402`) until the
balance is positive again, and the next purchase pays the debt first (the balance is the sum of the rows, so +5 on -4 gives
1), in either currency.

## The buy switch and the phone app

* **Server**: `ADVISORAI_PAYMENTS_ENABLED` (default **false**). Off: `can_buy` is false and `POST /credits/orders` answers "not
  available". Payments already made still count (confirmation and webhook keep working).
* **Build**: `NEXT_PUBLIC_BUY_CREDITS=false` shows the information sheet instead of the buying window in that build.
* **Phone app** (`NEXT_PUBLIC_TARGET=app`): the plan cards are **information only**: no Buy button, no payment text and no link
  that sends the person to pay outside the app (Google Play Billing rules; see `docs/play-billing-plan.md`). The flag cannot
  turn buying on in the app.

## Setting up (by the owner) - test mode first

1. Razorpay Dashboard in **Test Mode**: Settings -> API Keys -> generate **test** keys (`rzp_test_...`).
2. Webhook (Settings -> Webhooks): URL `https://<backend>/api/v1/payments/razorpay/webhook`, events `payment.captured`,
   `payment.failed`, `refund.processed`, and a secret you choose. (Locally, expose the backend with a tunnel.)
3. On the backend service set `ADVISORAI_RAZORPAY_KEY_ID`, `ADVISORAI_RAZORPAY_KEY_SECRET`, `ADVISORAI_RAZORPAY_WEBHOOK_SECRET`
   (environment variables only - never in git, the app, or logs) and `ADVISORAI_PAYMENTS_ENABLED=true`.
4. Apply the migrations in this order (through the `supabase-cloud-deploy` workflow), **before** deploying the backend:
   1. `20261103000001_razorpay_credit_packs_and_refunds.sql` (rollback: `supabase/rollback/20261103000001_*.down.sql`)
   2. `20261104000001_credit_pack_currencies.sql` (rollback: `supabase/rollback/20261104000001_*.down.sql`; it refuses to run if
      any USD order exists). It seeds the EARLIER prices; the final ones come from the next step.
   3. `20261105000001_credit_pack_final_prices.sql` (rollback: `supabase/rollback/20261105000001_*.down.sql`). It moves a
      database that still holds that earlier seed to the final prices, and only then (it never overwrites prices set with
      `credit_packs_set`). It exists so a database built from the migrations (CI, a new environment) starts with the final
      prices. The live project gets its prices through `credit_packs_set` (below); applying this migration afterwards changes
      no price, it only moves the column default.
5. Try a test payment with Razorpay's test UPI id / test cards, then a refund from the dashboard, and watch the balance.
6. For live: replace the three variables with live-mode values and re-create the webhook in Live Mode. Nothing else changes.

### International (USD) payments on Razorpay (not used: reports are sold in rupees only)

Rupee payments work out of the box. Dollars need **international payments** switched on for your Razorpay account:

1. Dashboard -> Settings -> Payment Methods -> enable **International Payments** (cards in foreign currencies). Razorpay asks
   for business and bank (settlement) details and may take some days to approve; it is a separate approval for **Live Mode**.
2. Check that your account can create orders in **USD**. Until it can, USD orders are refused, people see "Payments in this
   currency are not available right now", and rupees keep working - nothing needs to be turned off.
3. In **Test Mode**, international payments can be tried with Razorpay's international test cards once the setting is on.
4. Foreign-currency settlement, conversion fees, and the GST/export treatment of dollar sales are decisions for you and your
   accountant; the app only records what was paid.

[TO CONFIRM with Razorpay and your accountant: the exact dashboard wording, the approval time, fees, and tax treatment.]

### (Superseded) Setting the 2026-11-05 prices on the live project (one step)

The guarded, ready-to-run version of this step (refuses to run unless the live packs are exactly the earlier prices, reads the result back and rolls back on any difference) is `supabase/ops/credit_packs_final_prices.sql`, with `supabase/ops/credit_packs_final_prices.rollback.sql` to undo it. It is run only after the owner says "apply prices".

Run this as the database owner, once, after you approve it. It changes only the six prices: the ids, the reports and the
labels are written exactly as they are today, and nothing else is touched.

```sql
select public.credit_packs_set('[
  {"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
  {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
  {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}
]'::jsonb);
```

Before: `select public.credit_packs_get();` shows the earlier prices (Single 9900 / 699, Family 44900 / 2499, Care 149900 /
7999). After: the same call shows the prices in the table above, with the same ids, reports and labels. The real balances
are not touched. New orders use the new prices at once; orders already created keep the price they were created with.

### Changing the plans or prices later

The plans are one JSON list; the database validates it (1-10 plans; `id` lowercase slug, `credits` 1-100, `label` 1-40
characters, unique ids; `prices` has exactly `INR` (100 to 10,000,000 paise) and `USD` (50 to 1,000,000 cents)). Run it as the
database owner:

```sql
select public.credit_packs_set('[
  {"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":119}},
  {"id":"pack_3","credits":3,"label":"Family","prices":{"INR":49900,"USD":599}},
  {"id":"pack_10","credits":10,"label":"Care","prices":{"INR":139900,"USD":1699}}
]'::jsonb);
```

A change applies to the next order; orders already created keep their price. The card names ("Single", "Family", "Care"), the
taglines and the "Most popular" badge belong to the plan ids `pack_1`, `pack_3`, `pack_10` in the app (`POPULAR_PACK`, `plan.pack_*` in `credits-text.ts`); a new id is shown under
its label with no tagline.

### Business / legal

GST and invoicing for the purchases (prices are shown as GST-inclusive in India), refund wording in the terms, and the DPDP
consent text are for the owner and counsel to settle; the terms page says "Taxes and invoicing details will be shown here once
the business owner has confirmed them".

## Administrators (`ADVISORAI_ADMIN_USER_IDS`)

* `POST /api/v1/admin/credits/grant {account_id, credits (-100..100), note, reference}` once per `reference`. A negative
  grant (admin adjust) is refused if it would take the balance below zero.
* `GET|PUT /api/v1/admin/credits/settings {signup_credits}`.

Everyone else gets 404. Setting `ADVISORAI_CREDITS_ENABLED=false` turns charging off (tests, internal use).
