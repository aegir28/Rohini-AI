# Google Play Billing plan

> **Implemented, switched OFF by default.** The working design, product ids (`rohini_single`, `rohini_family`, `rohini_care`) and
> the Play Console / Render steps are in `docs/launch/google-play-billing.md`. The text below is the original plan and its product
> table is superseded. Current plans: ₹99 / 1 report, ₹499 / 3, ₹1,399 / 10, rupees only (see `docs/credits.md`).

Today the app build takes no payment. Credits show as **Included** or **Coming soon**; the website's Razorpay window is not
in the app (`src/features/credits/payment-provider.ts` picks `noPurchase` there). Google Play's rules require that digital
goods sold **inside** an app on Google Play use Google Play Billing, so Razorpay must not be added to the app. [LAWYER/POLICY
REVIEW: confirm the current Play payments policy and any India-specific alternative-billing programme before choosing.]

## Products (one-time, consumable)
| Product id (suggested) | Gives | Note |
| --- | --- | --- |
| `credits_1` | 1 credit | one analysis |
| `credits_5` | 5 credits | |
| `credits_20` | 20 credits | max per order today is 20 |

Prices are set in Play Console per country [Current plans, rupees only: ₹99, ₹499, ₹1,399 (see docs/credits.md)]. Purchases are
**consumable**: after the backend adds credits the app calls `consume` so the person can buy the same product again.

## Adding it later (no screen changes)
1. Write `google-play-provider.ts` implementing `PaymentProvider` (`id: "google-play"`, `canPurchase: true`) with a native
   Capacitor plugin around Play Billing Library 7+.
2. Change `chooseProvider()` to return it in the app build, and add a purchase screen (the website one is Razorpay's).
3. Add backend endpoints below. Switch `ADVISORAI_CREDITS_ENABLED` as decided.

## What the backend must verify (never trust the phone)
Flow: the app buys, gets a **purchase token**, sends `{product_id, purchase_token}` to `POST /credits/play/confirm`.
The backend then:
1. Calls the **Google Play Developer API** `purchases.products.get` (package `ai.rohini.app`, product id, token) using a
   service account that has access in Play Console (key kept only on Render, never in git).
2. Checks `purchaseState == 0` (purchased), the product id is one of ours, `orderId` is present, and the token has not been
   used before. A `ref` of `play:<orderId>` on the credit ledger makes a retry add credits once (same idempotency rule as
   `order:<razorpay id>`).
3. Adds the credits (`credits_apply`, reason `purchase`) and only then calls `purchases.products.consume` (or acknowledge
   within 3 days, or Google refunds the purchase automatically).
4. Rejects tokens whose `obfuscatedExternalAccountId` is not the caller's hashed user id (set it when starting the purchase).
5. Writes an audit entry with no personal content.

Also: **Real-time developer notifications** (Pub/Sub) so a purchase completed while the app was closed, and refunds, reach
the backend: an authenticated endpoint receives them and re-reads the purchase from the API.

## Refunds
- Google can refund (voided purchases). The backend reads `purchases.voidedpurchases.list` (or the RTDN voided event) and
  adds a negative ledger row `refund_play:<orderId>` with reason `admin_adjust`. The balance may go negative only if you
  allow it; otherwise cap at zero and note it [TO CONFIRM policy].
- Refund of a credit for an analysis that failed stays automatic and unchanged (`refund:<run id>`).
- The account-deletion rule keeps paid-order records without the owner (see `docs/account-deletion-plan.md`).

## Restore purchases
Consumables cannot be "restored" in the Apple sense. What can be recovered: a purchase made but not yet credited (the app
died after paying). On start the app asks Play Billing for **unconsumed purchases** (`queryPurchasesAsync`) and sends each
token to the confirm endpoint; the idempotent `ref` makes this safe. Show a calm "Checking your purchases…" line, never an
error.

## Before the first paid release
Billing library tested with Play's license testers and test cards; Data safety form lists purchases; the terms page and
refund wording reviewed [LAWYER REVIEW]; GST/invoicing decided by the owner.

## Backend setting you may want now
The signup grant is 1 credit and each analysis costs 1. With no way to buy, a person is stopped after one analysis and sees
"Coming soon". If you prefer unlimited use during testing, set `ADVISORAI_CREDITS_ENABLED=false` on Render (charging off), or
raise the signup grant with the admin endpoint. This is your decision; nothing was changed.
