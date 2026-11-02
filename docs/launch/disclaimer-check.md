# "Preparation, not a diagnosis": where the app and the store listing say it

Checked on 2026-11-01 by reading the code and the listing text. Re-check after any wording change.

| Where | What it says | Source |
|---|---|---|
| First sign-in (consent tick-box, before any use) | Rohini AI helps me prepare for a conversation with a doctor; it is not medical advice or a substitute; I will call 112 / emergency in an emergency | `frontend/src/i18n/profile-text.ts` (consent text, English and Hindi) |
| Chat home, first message | "Rohini AI helps you prepare for a doctor's visit. It is not a doctor. It never diagnoses, prescribes, or tells you to start, stop or change a medicine." | `frontend/src/i18n/app-text.ts` (en/hi/hinglish) |
| Case chat header | "helps you prepare for your doctor. It is not a doctor." | `frontend/src/i18n/chat-text.ts` |
| Report cards | "An AI reviewer ... is not a doctor, and it does not diagnose ..."; possible conditions: "possibilities to discuss with your doctor, not a diagnosis" | `components/chat/cards.tsx`, `components/dashboard/ui-text.ts` (en/hi) |
| Sign-in screen tagline | "Prepare for your doctor's visit." | `app-text.ts` `auth.tagline` |
| About / Terms / Privacy / FAQ pages | "not a doctor ... does not diagnose, prescribe or treat ... not an emergency service"; "not clinically validated and not approved as a medical device" | `frontend/src/content/public-pages.ts` |
| Play listing (English and Hindi) | "preparation tool ... not a doctor ... not a diagnosis ... always check with a qualified doctor ... emergency: call your local emergency number" | `play-store-listing.md` |

**Result:** present on first use, in the chat, on the report, in the legal pages and in the listing, in English and Hindi.

Gaps to fix before launch
* The Hindi emergency line in the listing says "local emergency number"; the app says 112. Keep them consistent (**[OWNER]** choose one wording).
* The in-app Terms/Privacy are drafts (see `play-data-safety.md`); the disclaimers there are fine, the rest must be replaced.
* The listing must never say "diagnose", "detect", "cure", "accurate", "clinically proven" or show a price (the app is information only).
