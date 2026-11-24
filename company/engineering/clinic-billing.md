# Clinic subscription billing (design, flags, set-up, open questions)

Status: built on branch `claude/clinic-billing`, **OFF by default**, not merged, not deployed, no migration run on any live
database. Written by the engineering bot. Founder decision (2026-11-24): clinics pay through **Google Play Console**
(subscriptions), not Razorpay. Everything Razorpay-specific that was started was removed; nothing in clinic billing calls Razorpay.

## 1. What exists

| Layer | What | Where |
| --- | --- | --- |
| Database | partner status `past_due`, `paid_through`, `grace_ends_at`; one-time-trial trigger; Play subscription table (token hash only); invoice, payment, refund and notice tables; settings row; all RLS-forced | `supabase/migrations/20261125000001_clinic_billing.sql`, rollback `supabase/rollback/20261125000001_clinic_billing.down.sql`, tests `supabase/tests/database/35_clinic_billing.test.sql` |
| Backend | Play subscription verification + acknowledge, Pub/Sub notice endpoint, manual-invoice fallback, CA CSV, lapse sweep, audit entries | `backend/app/billing/service.py`, `backend/app/api/billing.py`, `backend/app/schemas/billing.py`, additions in `backend/app/credits/google_play.py` |
| Clinic screen | "Your plan" card on the Clinic screen: status, trial end, paid-until, grace warning, Subscribe / Manage in Google Play, how to pay, invoices | `frontend/src/components/clinic/clinic-billing.tsx`, strings in `frontend/src/i18n/clinic-text.ts` (English, Hindi, Hinglish) |

It reuses the existing Play pieces: the same service account (`ADVISORAI_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON`), package name, token-hash rule,
obfuscated-account-id binding, "ask Google, never trust the phone" rule, and the Android billing bridge (`window.RohiniBilling`).

## 2. How a clinic pays (the Play path)

1. The clinic member opens **Clinic -> Your plan** in the Android app. The backend (`GET /clinic/{id}/billing`) returns the plan status and, only while
   the flag is on, the Play **subscription product id** and the clinic's **obfuscated account id** (`sha256("clinic:" + clinic id)`, one-way).
2. The app asks Google Play for the product's price text and shows it ("Price shown by Google Play: ..."). **No price exists in code, config or the
   database for the Play path.** The price is whatever the founder sets in Play Console.
3. The member taps **Subscribe in Google Play**. Google's own screen takes the payment. The account id is attached to the purchase.
4. The app sends `{product_id, purchase_token}` to `POST /clinic/{id}/billing/play/confirm` (a member of that clinic only).
5. The backend asks Google (`purchases.subscriptionsv2.get`) and checks: it is our configured product, Google's obfuscated account id belongs to **this**
   clinic, and the token is not already bound to another clinic. It records the state (`billing_play_apply`), then **acknowledges** the purchase
   (`purchases.subscriptions.acknowledge`; Google refunds an unacknowledged subscription after 3 days).
6. Later changes (renewal, cancel, grace, hold, expiry, refund) arrive as **real-time developer notifications** (Pub/Sub push to
   `POST /api/v1/payments/google-play/clinic-rtdn?token=<secret>`). The notice is **never trusted for its content**: the backend re-reads the subscription from
   Google every time, so a forged or replayed notice cannot change a plan. A revocation notice (type 12, a refund) ends access at once.
   If Google cannot be reached the endpoint answers 503 and Pub/Sub retries.
7. The purchase token is stored **only as a SHA-256 hash**, never logged, never in an audit row. No card data is ever received.

Idempotency: `billing_play_apply` states a fact (token hash -> state, expiry); repeating it changes nothing. Notices are also recorded once per Pub/Sub
message id in `clinic_billing_events`. One token can never move to another clinic. An old token expiring does not cancel a clinic that has re-subscribed
with a newer live token.

### Play state -> clinic status

| Google says | Our state | Clinic status | Takes cases? |
| --- | --- | --- | --- |
| Active | active | `active`, paid until expiry | yes |
| Canceled (renewal turned off, period not over) | canceling | `active` until expiry | yes, until the period ends |
| In grace period (payment failed, Google retrying) | grace | `past_due`, `grace_ends_at` = Google's expiry | yes, until grace ends |
| On hold / Paused | on_hold / paused | `past_due`, no grace date | no |
| Expired | expired | `cancelled` (unless another live subscription exists) | no |
| Revoked / refunded (notice 12) | refunded | `cancelled` at once | no |
| Pending (not paid yet) | pending | unchanged (trial keeps running) | as before |
| Unknown new state | not recorded | unchanged, logged | as before |

`clinic_accepting()` (what patients and QR codes see) follows the table. A paid plan that lapses without any notice is also caught by the **sweep**
(`POST /admin/billing/sweep`): active past its period -> `past_due` with our grace days -> `cancelled`. Nothing returns to `trial`.

## 3. The one-time 30-day trial: which design

**Our own trial, not a Play free-trial offer.** The 30 days start when the clinic is approved (existing behaviour, `trial_ends_at`). Reason: a Play free-trial
offer is limited **per Google account**, not per clinic, so a clinic could get it again with another Google account, and our rule is "cannot be given twice".
A database trigger now refuses any move back to `trial` (so no future code path can grant it again), and the old SQL function already refused it. The
founder must therefore create the Play base plan **without** a free-trial offer. A clinic that subscribes during its trial loses the remaining free days
(Play charges at once); this is a known, explicit trade-off, stated here for the founder to accept or change.

## 4. Manual invoice: the documented fallback (and the CA's record)

Kept because (a) the first clinics may not be able to use Play (see the open questions in section 7) and (b) the founder's CA needs an invoice record anyway.
Owner-only API (administrators; everyone else gets 404):

* `POST /admin/partners/{id}/invoices` {months, buyer_name, buyer_gstin} -> invoice with number `RAI/2026-27/00001` (financial-year series, gap-free counter).
* `POST /admin/billing/invoices/{id}/mark-paid` {reference} (bank/UPI reference; once), `/refund` {reference, amount_paise}, `/void`.
* `GET /admin/billing/invoices`, `GET /admin/billing/invoices.csv` (for the CA; every row carries `tax_confirmed`, and unconfirmed rows say "NO (accountant to confirm)").
* `GET|PUT /admin/billing/settings`: price used on **manual** invoices (placeholder 1999), GST rate in basis points (placeholder 1800), SAC code (placeholder `TO_CONFIRM`),
  invoice prefix, grace days (7), `tax_confirmed` (false). These are **values in the database, not code**, and the tax figures are placeholders: **accountant to confirm**.
  Each invoice copies the figures at creation, so changing a rate never rewrites an old invoice. GST is added on top of the price (rounded down to the paisa; rounding rule to confirm).
* A paid manual invoice sets the clinic `active` and moves `paid_through` forward by the invoice's months (starting after the trial if the clinic pays early).
  A full refund takes those months back and the clinic lapses; a part refund is only recorded.
* Invoices hold a business (name, GSTIN), never a patient. The clinic sees its own invoices (number, total, state) in "Your plan".
* The old SQL (`admin_partner_set_subscription`) still works as before and now also accepts `past_due`. It sets an override with no end date.

## 5. What the founder must configure (names only; values never go in git)

**Play Console** (app Rohini AI, package `ai.rohini.app`):
1. Monetize with Play -> Products -> **Subscriptions** -> create one (suggested id `clinic_monthly`; **the id cannot be changed later**), one monthly base plan, India price set by the founder
   (INR 1,999 is only a placeholder in our planning; **confirm with the founder**), **no free-trial offer**. Activate it.
2. The existing service account must also have **Manage orders and subscriptions** (already listed in `docs/launch/google-play-billing.md`).
3. **Real-time developer notifications:** Play Console -> Monetize with Play -> Monetization setup -> create a Google Cloud Pub/Sub topic, give
   `google-play-developer-notifications@system.gserviceaccount.com` publisher rights on it, create a **push** subscription to
   `https://<backend>/api/v1/payments/google-play/clinic-rtdn?token=<ADVISORAI_CLINIC_PLAY_RTDN_TOKEN>`, and set the topic in Play Console (send a test notice; it is acknowledged and ignored).
4. License testers (already set up for credits) can test subscriptions at no cost (accelerated renewal in test mode).

**Render** (service `sevoai-backend`):

| Variable | Value |
| --- | --- |
| `ADVISORAI_CLINIC_BILLING_ENABLED` | `false` now; `true` only after the test plan below passes |
| `ADVISORAI_CLINIC_PLAY_PRODUCT_ID` | the subscription id from step 1 |
| `ADVISORAI_CLINIC_PLAY_RTDN_TOKEN` | a long random secret (also in the Pub/Sub push URL); treat it like a password |
| `ADVISORAI_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON`, `ADVISORAI_GOOGLE_PLAY_PACKAGE_NAME` | already used by credits |

While the flag is off: no new Play subscription is confirmed and the clinic card shows no Subscribe button, but notices for subscriptions already made are still processed,
and manual invoices work. **Database:** the migration is applied by the founder through the normal, manual `supabase-cloud-deploy` workflow only. This branch applied nothing to any live database.

**Android app:** see known gap 1 (the native shell needs three new methods before Subscribe can appear).

## 6. What counsel and the CA must confirm (questions; nothing here is advice)

For the **founder and counsel**:
1. **Google Play policy on subscriptions sold to businesses.** Is selling a software subscription to a clinic (a business user, B2B) through Play Billing allowed, required or
   restricted? Does an app that is also used by patients need a separate listing or a separate "clinic" app for B2B plans? If Play does not allow it, the manual-invoice path is the
   only path for clinics.
2. **Play service fee tier** for subscriptions on our account (the reduced tier for subscriptions and for small developers), and how the fee and any GST on it are treated. We have not
   stated or modelled a fee as a fact.
3. **Who is the seller and who issues the GST invoice** for a Play subscription (Google vs us), whether the clinic can get a GST invoice with its GSTIN from Play, and what the CA
   books. The manual path needs: GST rate, SAC code, rounding, invoice format and numbering, place of supply, and whether the price is inclusive or exclusive of GST.
4. Refund wording and cancellation terms for clinics, and that "the one-time trial" is stated in the clinic agreement (also lawyer-brief item 26/35).
5. Whether a per-clinic subscription changes anything for the "no per-patient fee" principle (the design charges a flat fee only; no fee depends on patient volume).

For the **CA:** confirm or replace the placeholders in `/admin/billing/settings` (rate, SAC, prefix, rounding) and set `tax_confirmed` only then; review the CSV columns.

## 7. Test plan

Automated (all offline, synthetic, no live service):
* Database: `supabase/tests/database/35_clinic_billing.test.sql` (trial only once; invoice numbering; payment idempotency; amount/currency mismatch; grace and cancel; refunds; every Play state;
  token cannot move clinics; an old token ending does not cancel a live one; revocation; RLS forced on every table; owner functions not reachable by signed-in users).
* Backend: `backend/tests/unit/test_clinic_billing.py` (state mapping, confirm, acknowledge once, wrong product/clinic refused, notice secret, replay, revocation, Google unreachable -> 503, flag off,
  owner-only routes, CSV and formula-injection guard, audit rows free of tokens/references); api-surface snapshot regenerated.
* Frontend: `frontend/src/__tests__/family/clinic-billing.test.tsx` (trial text, no card field, no price in the screen, Google's price text, subscribe -> confirm, grace wording, manage link, invoices, Hindi).

By hand, after the founder has done section 5 and with license testers only:
- [ ] Flag `true` on a test backend; Clinic screen in the Android app shows Google's price text and **Subscribe in Google Play**.
- [ ] Buy as a license tester: the clinic becomes `active` within seconds; "Paid until" shows; Play shows the purchase **acknowledged**.
- [ ] Cancel in Play ("Manage in Google Play"): status stays `active` until the period ends, then `cancelled` (use Play's accelerated test renewal).
- [ ] Let a test payment fail (Play test card "declined"): `past_due` with a grace date, then `active` again when fixed.
- [ ] Refund/revoke in Play Console: the clinic is `cancelled` at once.
- [ ] Resend a notice from Pub/Sub: nothing changes. Send a notice with a wrong `token`: 404.
- [ ] Manual path: create an invoice, mark paid with a reference, check the CSV, refund it.

## 8. Known gaps (honest list)

1. **Android shell:** `mobile/android/.../PlayBilling.java` sells one-time products only. Subscriptions need three new methods (`subscriptionProducts`, `buySubscription` with the
   obfuscated account id and the offer token, `subscriptions`), using `BillingClient.ProductType.SUBS`. The web side (bridge calls, screen, tests) is built and degrades safely
   (a shell without them answers "error", so no Subscribe button shows and the clinic uses the invoice path). Not built here because it cannot be compiled or tested in this environment. It also needs a new app release.
2. **No polling:** purchase tokens are stored only as hashes, so we cannot re-read a subscription on a schedule; we depend on the notices, the app's report, and the sweep. If Pub/Sub is
   misconfigured a cancelled clinic would stay active until the sweep moves it after the period + grace days. A scheduled sweep is not wired (run `POST /admin/billing/sweep` by hand, or add a cron like the voided-check one).
3. **No owner screen for invoices:** the owner flow is API-only (documented above). A console panel is a small follow-up.
4. **Trial early-pay trade-off** (section 3) and **past_due on hold has no date** (Google decides).
5. The Hindi and Hinglish strings are machine-assisted and need a native-speaker read before launch.
6. The clinic screen shows no tax breakdown for Play payments (Google's receipt is the record); GST treatment is an open question (section 6).
7. `featured` placement still follows tier and status as before; a `past_due` or `cancelled` clinic loses it.
8. Refund of a Play subscription is done in Play Console, not by us; a full revocation ends access at once, a partial refund does nothing.
9. One existing backend test (`test_the_current_pipeline_passes_its_own_gates`, the `routing_precision` eval gate) failed in my full run. Billing does not touch routing; I did not check it on the base commit, so treat it as unrelated but unverified.

## 9. Security and privacy checklist

No secrets in code (flag, product id and notice secret come from the environment; the notice secret is compared in constant time). RLS enabled and forced on every new table; no table
privilege for any role; owner functions granted to the system role only; clinic reads are SECURITY DEFINER functions that check membership and return nothing to a non-member.
Audit entries (`billing.*`) carry ids, counts and the provider word only. No patient data exists in any billing table. No card data is received, stored or logged. Rate limit added for the notice endpoint.
