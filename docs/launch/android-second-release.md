# Android: second-release task list (paid plans)

**Release 1 (this one):** the Android app is information only. Every account has the free report. The app shows **no price,
no plan card, no Buy button and no link or text that sends anyone to pay elsewhere**. When the free report is used, the
person sees that their case is saved. The website sells plans through Razorpay; the app does not.

**Release 2 (paid plans in the app).** Google Play requires Google Play Billing for digital goods sold inside an app, so
Razorpay must not be added to the app. Do these, in order. Full design: `docs/play-billing-plan.md`.

- [ ] Confirm the current Google Play payments policy and any India-specific alternative-billing option (owner + counsel).
- [ ] Decide the Play prices per country (current plans, rupees only: ₹99 for 1 report, ₹499 for 3, ₹1,399 for 10; the first report is free).
- [ ] Create three consumable in-app products in Play Console (suggested ids `reports_1`, `reports_5`, `reports_20`).
- [ ] Add a Capacitor plugin around Play Billing Library 7+ and `google-play-provider.ts` (`PaymentProvider`, `canPurchase: true`).
- [ ] Backend: `POST /credits/play/confirm`, verify the purchase token with the Google Play Developer API using a service account
      (key only on Render), idempotent ledger row `play:<orderId>`, then consume/acknowledge within 3 days.
- [ ] Backend: real-time developer notifications (Pub/Sub) and voided-purchase refunds; the same debt rule as Razorpay refunds.
- [ ] Restore: on start, send any unconsumed purchase to the confirm endpoint (calm "Checking your purchases" line, never an error).
- [ ] Bring the plan cards back into the app's reports sheet (they are hidden by `NEXT_PUBLIC_TARGET=app` in
      `credits-info-dialog.tsx`) with a Play-Billing Buy button; update the test that now asserts "no price in the app".
- [ ] Update the Data safety form (purchase history), the Terms and the refund wording, and the Play listing.
- [ ] Test with Play license testers and test cards on a closed-testing track before production.
