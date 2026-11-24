# Abuse controls: design note on deleted-account re-signup (QA P1-2a)

Status: DESIGN ONLY. Nothing here is implemented. The question needs counsel before any code, because the obvious
fixes keep personal data about people who asked us to delete their account.

## The problem

A new profile gets the free report through a database trigger (`supabase/migrations/20261030000001_credits.sql`,
lines 183-196). Account deletion removes the ledger. So someone can delete the account and sign up again with the
same email (or Google account) and receive another free report, repeatedly. The cost to us is one model run per
loop (an estimate, not a measurement: see `company/finance.md`); the cost to a farmer is a few minutes.

## What we must NOT do without counsel

Keep any identifier of a deleted person (email, Google subject, phone, device id) to block a second grant. Even a
hash of an email is personal data under India's DPDP Act and the GDPR when the input space is small and guessable
(a salted hash of an email can be brute-forced by anyone holding the salt, and the salt lives with us). It also
cuts against the promise the deletion screen makes. That is a legal and privacy-policy question, so it goes to the
counsel queue, not into a migration.

## Options, with the privacy trade-off

| Option | What is kept after deletion | Stops the loop? | Privacy cost | Engineering effort |
| --- | --- | --- | --- | --- |
| A. Do nothing; rely on the budget caps | Nothing | No, but it caps the damage: the per-user daily share, the daily budget and the partner-code cap bound the spend | None | Done (this branch) |
| B. Keyed hash (HMAC with a secret held only on the server) of the verified email or Google subject, kept 90 days, used only to withhold the signup grant | A pseudonymous token per deleted account, for 90 days | Mostly (a new email defeats it) | Medium. Still personal data. Needs: counsel sign-off, a line in the privacy policy and the deletion screen, a retention job that really deletes it, a DPDP "purpose limitation" statement | M |
| C. Grant the free report only after a second proof (a verified phone number via SMS OTP) | The phone number, while the account lives; nothing extra after deletion if the OTP check is not stored | Partly (phone numbers cost money to get) | Adds collection of a phone number from every new user, which we do not collect today, plus an SMS cost per sign-up (see `company/engineering/reminder-channel.md` for the rate, an estimate) | M/L |
| D. Make the first report not free, or free only after a delay or a small step (for example only after one document is uploaded and read) | Nothing | Reduces value of farming, does not stop it | None | S |
| E. Per-device limit using the Play Integrity or app-install attestation | A short-lived verdict, not stored | Partly | Low, but needs Google Play Integrity setup and sends a device attestation to Google | M |
| F. Soft-delete: keep the account row for N days after "delete" with data erased but the ledger marker kept | The ledger row and the account id for N days | Yes for N days | The same class of issue as B, and it conflicts with "deleted means deleted" | S |

## Recommendation (engineering view, for the founder to take to counsel)

1. Keep option A in force now (it is shipped on this branch behind flags, so it costs nothing to turn on). It turns
   an open-ended problem into a bounded one: the worst case per day is the daily budget, and one account cannot
   take more than its share.
2. Take B (and the wording that would go with it) to counsel as a specific question: "may we keep a keyed hash of
   a deleted account's email for 90 days, for fraud prevention only, and what must the policy and the deletion
   screen say?" If counsel says yes, B is a small migration plus a retention job; if no, D is the fallback.
3. Do not build C or F without the same sign-off; they either collect more data or contradict the deletion promise.

## Measure before deciding

We have no measured farming rate. Before spending counsel time, count from the real project (read-only) how many
accounts got the signup grant and were deleted within, say, 7 days. If the number is zero or tiny, option A and D
are enough for now. Do not state any farming or savings figure externally until that is measured.

## Related, already built on this branch (all OFF or non-restrictive by default)

* Partner-code redemption cap and expiry (migration file `20261126000001_partner_code_limits.sql`, not applied).
* Per-user share of the daily AI budget (`ADVISORAI_AI_PER_USER_DAILY_SHARE`, default 0 = off).
* Rate limits keyed on the verified user id, so a new sign-in does not reset the allowance.
