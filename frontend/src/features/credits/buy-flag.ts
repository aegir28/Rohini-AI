/**
 * Whether this build lets people buy credits (the buy button, the "Add credits" window, Razorpay).
 *
 *  - The Android/iOS app (`NEXT_PUBLIC_TARGET=app`) never can: Google Play requires Play Billing for digital goods sold
 *    inside an app (see docs/play-billing-plan.md).
 *  - Any other build can, unless it is built with `NEXT_PUBLIC_BUY_CREDITS=false`.
 *
 * The server has its own switch (`ADVISORAI_PAYMENTS_ENABLED`): with it off, `can_buy` is false and no order can start.
 * Both must allow buying for the button to work. The comparisons are literal on purpose, so the bundler can fold them and
 * drop the Razorpay code from a build that cannot sell.
 */
export function buyCreditsEnabled(): boolean {
  if (process.env.NEXT_PUBLIC_TARGET === "app") return false;
  if (process.env.NEXT_PUBLIC_BUY_CREDITS === "false") return false;
  return true;
}
