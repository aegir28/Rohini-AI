# Payments: test-mode check and switch-on list

Payments are **off by default** (`ADVISORAI_PAYMENTS_ENABLED=false`). Nothing here turns them on by itself.

## 1. Environment variable names (names only; set the values in the Render dashboard, never in git)

Backend service on Render:

| Variable | Test mode | Live mode |
|---|---|---|
| `ADVISORAI_PAYMENTS_ENABLED` | `true` while you test (back to `false` to stop selling) | `true` when you are ready to sell |
| `ADVISORAI_CREDITS_ENABLED` | `true` | `true` |
| `ADVISORAI_RAZORPAY_KEY_ID` | the **test** key id (starts `rzp_test_`) | the **live** key id (starts `rzp_live_`) |
| `ADVISORAI_RAZORPAY_KEY_SECRET` | the test key secret | the live key secret |
| `ADVISORAI_RAZORPAY_WEBHOOK_SECRET` | the secret of the webhook made in Razorpay **Test Mode** | the secret of a **new** webhook made in **Live Mode** |

Website (frontend) build:

| Variable | Test mode | Live mode |
|---|---|---|
| `NEXT_PUBLIC_BUY_CREDITS` | `true` (or unset) on the website; the Android app build never shows buying | same |

The webhook in the Razorpay dashboard points to `https://<your backend>/api/v1/payments/razorpay/webhook` and sends:
`payment.captured`, `payment.failed`, `refund.processed` (and `order.paid`). Test mode and live mode each have their own
webhook and their own secret; they do not carry over.

On **your own computer** (not Render) the check script reads three more names:
`ROHINI_API_BASE_URL` (for example `https://<backend>/api/v1`), `ROHINI_TEST_USER_JWT` (a normal test user's access
token, never an administrator's), and `ADVISORAI_RAZORPAY_WEBHOOK_SECRET` (the same test webhook secret as above).

## 2. The automatic check (no card needed)

```
cd backend
uv run python scripts/payments_test_mode_check.py
```

It asks the backend for real test-mode orders and then sends the signed notices Razorpay would send. It stops at once if
the backend hands back a live key. It prints PASS or FAIL for each step and never prints a secret.

| Step | What must happen |
|---|---|
| Success | a signed `payment.captured` is accepted and the balance goes up by the pack's reports |
| Repeated webhook | the same notice again is accepted and the balance does **not** change (credited once) |
| Failure | a signed `payment.failed` is accepted and the balance does not change |
| Cancel | an order nobody pays adds nothing |
| Refund | a signed `refund.processed` takes the reports back; balance returns to the start |
| Bad signature | refused with 400, balance unchanged |

## 3. The by-hand check in the real screens (Razorpay test card / test UPI)

- [ ] Website, signed in as a test user: open "Buy more reports", pick Single, pay with a Razorpay **test** card or test UPI id. The balance goes up by 1.
- [ ] Pay with a test card that **fails**. The person sees a plain message, the balance does not change.
- [ ] Close the payment window without paying (cancel). The balance does not change; the person can try again.
- [ ] In the Razorpay Test Mode dashboard, refund the payment. The balance goes down; if it would go below zero, people see 0 and "Buy more reports to continue".
- [ ] In the dashboard, resend the same webhook (Webhooks -> your endpoint -> the event -> Resend). The balance does not change.
- [ ] Dollar plans: only after Razorpay has switched on **International Payments** for the account (see `docs/credits.md`). Until then people see "Payments in this currency are not available right now" and rupees keep working.
- [ ] Android app: confirm there is **no** Buy button, no price and no link to pay elsewhere. Only the 1 free report is shown.

## 4. Going live (after the test checks are all ticked)

1. In Razorpay **Live Mode**: create the live key, and a new webhook (same URL, same events); copy its secret.
2. On Render, replace the three Razorpay variables with the live values. Keep `ADVISORAI_PAYMENTS_ENABLED=true`.
3. Make one real payment of the smallest plan yourself, refund it from the dashboard, and watch the balance.
4. To stop selling at any time: set `ADVISORAI_PAYMENTS_ENABLED=false`. Payments already made still count.
