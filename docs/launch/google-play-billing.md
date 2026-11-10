# Google Play Billing: set-up and test guide

Report packs in the **Android app** are bought with Google Play Billing. The **website keeps Razorpay, unchanged**. The
Android build never calls or shows Razorpay. Everything here is **OFF by default**: until you switch it on in two places
(the backend and the app build) the app shows the balance only, exactly as before.

| Pack (id) | Reports | Play product id | Play price (you set it in Play Console, rupees) |
| --- | --- | --- | --- |
| Single (`pack_1`) | 1 | `rohini_single` | INR 99 |
| Family, "Most popular" (`pack_3`) | 3 | `rohini_family` | INR 499 |
| Care (`pack_10`) | 10 | `rohini_care` | INR 1,399 |

Rupees only: in Play Console set these INR prices and release the app in India only (or set prices only for the countries you
want). The first report is free. The database plans and this mapping are moved together by
`supabase/ops/credit_packs_new_prices.sql`; apply it before you test purchases.

The app shows the price text Google Play gives for the person's country. No price is written in the app.
The product id -> pack mapping lives in one place: the database table `credit_settings`, column `play_products`
(`{"pack_1":"rohini_single","pack_3":"rohini_family","pack_10":"rohini_care"}` after the new-prices step), next to the packs.

## How a purchase works

1. The app asks the backend for the plans (`GET /credits`); with Google Play on, the answer includes the product ids and an
   **obfuscated account id** (SHA-256 of the user id).
2. The app asks Google Play for each product's price text and shows the three cards.
3. The person taps Buy; Google's payment screen opens. The obfuscated account id is attached to the purchase.
4. The app sends `{product_id, purchase_token}` to `POST /api/v1/credits/play/confirm` (signed in).
5. The backend asks Google (`purchases.products.get`) and checks: package `ai.rohini.app`, a known product, state
   *purchased*, one unit, an order id, and that the obfuscated account id equals the hash of **this** user. Only then it
   adds the reports through the credit ledger, **once per Google order id and per token** (a second call adds nothing),
   and consumes the purchase through Google's API so it can be bought again.
6. The app finishes the purchase with Google only after the backend confirmed it. If the network fails, nothing is lost:
   Google keeps the purchase unconsumed and the app sends it again the next time it starts.

Pending payments add nothing until Google says *purchased*; cancelled ones add nothing. People only ever see calm
sentences (English and Hindi), never a code or Google's words. A purchase token is stored only as a SHA-256 hash and is
never logged.

## Refunds and voided purchases

Google does not push to us by itself. A scheduled job calls
`POST /api/v1/payments/google-play/voided-check` with the header `X-Rohini-Cron-Token: <shared secret>`. The backend reads
Google's voided purchases of the last 30 days and, for each paid Google order, takes the reports back **once**
(`gp:<order id>`), with the same rules as Razorpay refunds: proportional to the refunded share, cumulative over repeats,
never more than the order, and the balance may go negative (a debt: people see 0, "Buy more reports to continue", and a
purchase pays the debt first). Run it **every hour** (it is cheap and safe to repeat). It still works when new purchases are
switched off.
Real-time developer notifications (Pub/Sub) are **not** built; the hourly check covers refunds with at most an hour's delay.

## 1. Play Console: create the three products

Play Console -> your app **Rohini AI** -> **Monetize with Play** -> **Products** -> **One-time products** -> **Create one-time product**.
Do this three times:

1. **Product ID** exactly `rohini_single` (then `rohini_family`, `rohini_care`). It cannot be changed later.
2. **Name** "Single (1 report)", "Family (3 reports)", "Care (10 reports)". **Description**: "1 report" / "3 reports" / "10 reports".
   Do not use the word "credits".
3. Buy option -> **Purchase option** type **Buy**; leave **multi-quantity off** (the backend refuses quantity above 1).
4. **Price**: set the default price for India (INR 99 / 499 / 1,399). Rupees only: do not add other countries' prices.
5. **Activate** each product.

The app is a *consumable* flow: the backend consumes a purchase after crediting it, so the same product can be bought again.

## 2. License testers (so testing costs nothing)

Play Console -> **Settings** -> **License testing** -> add the Gmail addresses of your testers -> set **License response** to
`RESPOND_NORMALLY`. Testers pay nothing; they see the real Play payment screen with a test card/"test purchase" banner.
Also add them to the **Internal testing** track's tester list (section 5).

## 3. Service account (lets the backend ask Google about a purchase)

1. Google Cloud console -> pick (or create) a project -> **APIs & Services** -> **Library** -> enable **Google Play Android Developer API**.
2. **IAM & Admin** -> **Service accounts** -> **Create service account** (name `rohini-play-billing`). No roles needed in Cloud.
3. Open it -> **Keys** -> **Add key** -> **Create new key** -> **JSON**. A file downloads. **Treat it like a password.**
   Never commit it, never paste it in chat or an issue.
4. Play Console -> **Users and permissions** -> **Invite new users** -> paste the service account's email
   (`...@...iam.gserviceaccount.com`) -> under **App permissions** add **Rohini AI** -> tick **View app information and download
   bulk reports (read-only)**, **View financial data, orders, and cancellation survey responses**, and **Manage orders and
   subscriptions**. -> **Invite**.
5. It can take up to a few hours before Google accepts the new service account. A `503` from the confirm endpoint with the
   log line `google_play_lookup_failed status=401/403` means "not yet" or "a permission is missing".

## 4. Render: environment variables (backend service)

Set these in Render -> the backend service -> **Environment**. **All are secrets or switches: set them in Render only, never in the repo.**

| Variable | Value | Note |
| --- | --- | --- |
| `ADVISORAI_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` | the **whole contents** of the JSON key file | secret; paste as one value |
| `ADVISORAI_GOOGLE_PLAY_PACKAGE_NAME` | `ai.rohini.app` | the default; set only if you want it explicit |
| `ADVISORAI_GOOGLE_PLAY_VOIDED_CHECK_TOKEN` | a long random string (40+ characters) | secret; the cron job sends it |
| `ADVISORAI_GOOGLE_BILLING_ENABLED` | `true` | the master switch; leave **unset/false** until you are ready to test |

With the switch off (or no service account) `POST /credits/play/confirm` answers 503 "not available" and adds nothing, and
`GET /credits` has no Google Play block. Past purchases and the voided-purchases check keep working when only the switch is off.

**Scheduled voided-purchases check** (Render -> **New** -> **Cron Job**, schedule `0 * * * *`), command:

```
curl -fsS -X POST -H "X-Rohini-Cron-Token: $ADVISORAI_GOOGLE_PLAY_VOIDED_CHECK_TOKEN" https://<your-backend>/api/v1/payments/google-play/voided-check
```

(Give the cron job the same token as an environment variable.) Create it after the database migration is applied. The migration
is **not applied yet** (it is Phase 3 and needs your explicit yes).

## 5. Build the app with billing, and test it on the Internal testing track

Billing needs a **Play-installed** build (a sideloaded APK cannot buy). This was **not built** in this work; when you build:

1. Build the app screens with the flag on: set `ROHINI_GOOGLE_BILLING=1` in the shell, then `npm run sync` in `mobile/`
   (it builds the web screens with `NEXT_PUBLIC_GOOGLE_BILLING=1`). Without it the app shows the balance only.
2. Raise `appVersionCode` in `mobile/android/variables.gradle`, build the signed `.aab` (see `mobile/RELEASE.md`).
3. Play Console -> **Testing** -> **Internal testing** -> **Create new release** -> upload the `.aab` -> **Testers**: your
   license testers' list -> roll out. Open the **opt-in link** on the tester's phone, accept, install **from Play**.
4. Make sure the products are *Active* and the app is signed with the same upload key as the track.
5. Test, signed in as a license tester:
   - Open the reports sheet: three cards with **Google's prices**, "Most popular" on Family.
   - Buy Single: Google's screen -> pay -> "Done. 1 report added." The balance goes up by 1.
   - Buy it again (consumable: it works again).
   - Force-stop the app right after paying and reopen it: the report appears (restore on start).
   - Use a license-tester "slow test card" to get a *pending* purchase: the app says it is safe, nothing is added until it completes.
   - Play Console -> **Order management** -> refund a test order: within the hour the reports are taken back.
   - Airplane mode during confirmation: a calm message; reopen the app online and the report appears.

## 6. Turning it on and off

- **Off** (default): `ADVISORAI_GOOGLE_BILLING_ENABLED` unset/false, and/or the app built without `ROHINI_GOOGLE_BILLING=1`.
- **On**: both. Turn the backend switch off at any time to stop new purchases without touching the app.

## What ships in the app (for the Play review)

- **New dependency:** `com.android.billingclient:billing:8.0.0` (Google Play Billing Library). Nothing else was added.
- **New permission:** `com.android.vending.BILLING` (the library adds it as well; it is listed in `AndroidManifest.xml`).
- **New code:** `PlayBilling.java` and a small JavaScript bridge in `MainActivity.java` (`window.RohiniBilling`).
  It does nothing until the page asks, and the page asks only in a build made with `ROHINI_GOOGLE_BILLING=1`.
  `FLAG_SECURE` is unchanged.
- **Data safety:** with billing on, answer **Yes** to "Purchase history" collected (Financial info -> *Purchase history*),
  purpose *App functionality*, not shared. Google Play itself handles card details.

## Not verified yet (do before the first paid release)

- The Android code was **not compiled or run** (no APK build was done on purpose). The first build may need small fixes to
  match the Billing Library 8 API.
- The database migration `supabase/migrations/20261106000001_google_play_billing.sql` and its pgTAP test were **not run**
  (Phase 3: dry run, then your yes).
- The Google Play Developer API calls are tested against a mocked HTTP server only; the first real test is on the Internal testing track.
- Check the current Google Play payments policy and the India-specific rules, and the terms/refund wording (lawyer).
