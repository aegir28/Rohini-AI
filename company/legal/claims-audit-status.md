# Claims audit status (branch claude/claims-wording-fix)

Wording below was applied from `company/legal/claims-audit.md`. All wording is still "counsel to confirm" before any public use.
Nothing was merged or deployed.

## Fixed in this branch
| # | What changed |
| --- | --- |
| 1 | `land.51` English and Hindi now say AI perspectives, no doctor has reviewed; landing test updated |
| 2 | Play listing opens with a test-version, sample-records-only notice (English and Hindi); description in conditional |
| 3 | Play listing, in-app privacy page, privacy policy and deletion page no longer say "only you"; wording per audit (policy marked [LAWYER REVIEW]) |
| 5 | "AI Interim Doctor" replaced by "AI summary reviewer" / "AI सारांश समीक्षक" in en.ts, hi.ts and the user-visible report text and `by` labels in `journey_perspectives.py`. Internal names, prompts and code comments unchanged |
| 6 | Role hint changed to "prepare for a second opinion" (en, hi, hinglish). Feature labels that name the user's own added second opinion ("Add a second opinion", "Compare with a second opinion") left, as they describe the user's input |
| 7 | Play content rating and release checklist: no "not a medical device" statement to be submitted until counsel confirms; proposed disclaimer added |
| 8 | In-app validation text changed per audit |
| 9 | "safe" replaced by "saved" / "being confirmed" (en, hi, hinglish); one payment test updated |
| 10 | Clinic application text (en, hi, hinglish) changed per audit |
| 11 | `company/playbooks/clinic-outreach.md` template changed per audit |
| 12 | "Faster reports" replaced in What's new (en, hi) |
| 13 | Listing deletion line changed; deletion page: do-not-publish note, 7-day promise replaced by a [TO CONFIRM] placeholder |
| 14 | "or dollars" removed from the in-app Terms |
| 15 | "We try to remove names..." in policy, deletion text and in-app privacy page |
| 16 | README: "decision-support" removed, evidence-check claim softened |
| 17 | Developer note removed from the urgent screen (kept as a code comment); key removed from en/hi |

## Needs founder / counsel (not changed, no facts invented)
* 4: privacy policy address (Whitefield, Bengaluru vs Madhya Pradesh Udyam registration), entity form, push/Firebase collection, clinic sharing, purchases (Razorpay, Play Billing), clinic and family data, chat, AI provider and n8n country. Needs counsel text matching the code.
* 7: Play "medical device" and Health apps declarations, data-safety declarations (`docs/launch/play-data-safety.md` still says no Financial info). Founder and counsel decide.
* 13: deletion reply period, backup period, retention basis; deletion migration must be applied and tested before the page is published.
* 14: whole Terms page to be replaced by counsel's text.
* 16: README status paragraph (lines about "no AI") looks out of date; founder to confirm current status before it is rewritten.
* 18: X and Instagram bios are not in the repo. Founder to paste live text; draft bio in the audit is unpublished and needs a Hindi version.
* Whether to keep the number "51" in public text (counsel).
* Process item 1 (add G8, G9 to `marketing-guardrails.md`) and item 2 (a test that blocks "doctors review", "Interim Doctor", "accurate", "safe" in user strings): not done, founder to confirm first.
* Hindi and Hinglish second-opinion labels (दूसरी राय) kept as they describe the user's own input.
