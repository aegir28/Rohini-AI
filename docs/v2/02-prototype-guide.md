# Rohini AI 2.0 — Interactive design preview: how to test it

**What it is:** a clickable prototype at `/design-preview` inside the existing Next.js app. Every screen in Part 8 of the brief exists.
**What it is not:** a working product. No network calls, no Supabase, no AI, no payments, no real files. Everything is fictional and
local to your browser (`localStorage` key `rohini-preview-v1`). Every simulated behaviour carries a dashed **Simulated** tag.

> **Scope update (after first review):** the preview is now chat-first. After choosing a profile you land directly on the chat.
> The dashboard, Health Book, Medications, Appointments, Nearby care, Second opinion, Notifications, history/timeline views and PDF/share
> previews were removed. A report is only: **Summary**, **Questions for your current doctor**, **Questions for a second-opinion doctor**
> (plus the Ask Rohini follow-up chat). Menu (top left) holds new case, past reports, reports & credits and settings. Screen numbers
> below that refer to removed screens (15, 17, 34–45 except 33/41, 56–60) no longer exist; the rest of the guide is otherwise unchanged.

## Run it

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000/design-preview>. (First compile takes a few seconds.)

`npm run dev` always serves it. A **production build returns 404** for this route (so it can never ship in the website or the Android export) unless you build with `NEXT_PUBLIC_DESIGN_PREVIEW=1` for a private review deploy.

* Test account: none needed. **Sign up with Google** opens a fake chooser with the fictional "Asha Verma"; pick it.
* Reset: **Preview tools → Reset all demo data** (or clear site data).
* Phone/tablet widths: use the browser's device toolbar (the layout switches to a bottom tab bar under 900 px).
* Theme: Settings → Appearance, or Preview tools.

## Preview tools (prototype-only)

The **Preview tools** button (top right, always visible) opens a panel with: reset, restart onboarding, theme, analysis behaviour
(normal / slow / network drop / partial failure / fails), reports available (0/1/3), sample-profile picker, "fill to N profiles",
question-count presets (0, 1, 15, 19, 20 asked) and a jump list for **all 80 screens** (numbers match Part 8). Jumping auto-satisfies
sign-in, consent, tutorial and profile gates so you never have to repeat onboarding. This panel does not exist in the production app.

## Journeys

| | Steps | What to look for |
|---|---|---|
| **A New user** | Welcome → Sign up with Google → account chooser → consent (two boxes, then Agree) → 4-screen tutorial (Next/Back/Skip, dots) → "Who's using Rohini?" → Add Profile (use the shortcut chips) → pick a profile | Order is sign-in → consent → tutorial → profiles. Consent is asked once; sign out and back in skips consent and tutorial. |
| **B Family** | Profiles → Manage → edit a profile → add until five → click the greyed **Add Profile** | Limit explanation sheet. Delete needs you to type the first name; the owner profile cannot be deleted. Home shows "Viewing Rohan's records" and a different case list per profile. |
| **C Create a case** | Home → Tell Rohini… → type, 📎 → pick several sample files → tap a card to preview → ✕ to remove → choose *scan-blurry-page.jpg* (fails once, then **Retry**) → **Send** | Send is disabled while uploading. No review page, no consent checkbox: Send goes straight to the animated analysis. With 0 reports Send shows the "out of reports" sheet instead and keeps your draft. |
| **C′ Analysis states** | Change *Analysis behaviour* (chat screen or tools) before Send | **Network drop:** stalls at step 2 with *Reconnect*. **Partial:** warning at step 3, finishes with a note on the report. **Fails:** error, credit returned, *Try again*. **Slow:** "you don't need to wait" message. "Keep working in the background" returns home; the case shows *In progress* and reopens the live screen. Progress % is computed from the persisted job events, never from a timer. |
| **D Report** | Open a report → tabs → tap a finding → evidence sheet → Share icon → PDF preview | Source label on every item (*From your documents / You told us / Calculated / Interpretation*). Uncertainty, contradictions and missing information have their own tab. Doctor brief opens as a one-page sheet. PDF/links are previews only. |
| **E 20 questions** | Report → Ask Rohini → use suggested questions, then "Explain that in simpler language." | Answers cite what they refer to. Counter and segmented bar update; 5 left turns gold, 1 left turns red, 0 locks the composer. Reload the page → count is unchanged. Start a new analysis → its own 20. Type "chest pain right now" to see the urgent-care response. |
| **F Settings & payments** | Reports & credits → pick a pack → choose Succeeds/Pending/Fails → Pay | Transaction history, "simulate confirmed" for pending, Restore purchases, consent history, export, delete (type DELETE), notifications, language, replay tutorial, sign out. |

## Screen inventory (Part 8 numbering)

| # | Screen | Where |
|---|---|---|
| 1–6 | Splash, Welcome, Google sign-up, Google sign-in, Consent, Tutorial ×4 | `#/splash` `#/welcome` `#/google` `#/signin` `#/consent` `#/tutorial` |
| 7–12 | Profile selection, add, edit, delete (safeguarded), switching, max-five state | `#/profiles` `#/profile-add` `#/profile-edit/:id`, switcher in top bar |
| 13–17 | Home, recent cases, history overview, profile-specific home, notifications | `#/home` `#/cases` `#/history` `#/notifications` |
| 18–25 | New-case chat, attachment picker, preview, multi-upload, failure/retry, empty state, composer, Send | `#/chat` |
| 26–32 | Analysis animation, real progress, background, reconnecting, partial failure, completed, failed/retry | `#/analysis/:id` |
| 33–45 | Report, findings, timeline, explanations, evidence, sources, uncertainty, contradictions, doctor questions, doctor brief, PDF preview, sharing, history | `#/report/:id?tab=…` `#/pdf/:id` `#/history-reports` |
| 46–55 | Ask Rohini, suggestions, Q&A, history, counter at 20/19/5/1/0, new-analysis state | `#/ask/:id` |
| 56–60 | Health Book, medications, appointments, nearby care, second-opinion prep | `#/book` `#/meds` `#/appts` `#/nearby` `#/second` |
| 61–68 | Balance, packages, purchase preview/success/pending/failure, restore, transactions | `#/credits` `#/restore` `#/txns` |
| 69–80 | Account, family, privacy, consent history, export, deletion, notifications, theme, language, tutorial replay, help, sign out; operator concept | `#/settings` … `#/ops` |

Two screens are *states* of one component, as in the real app: 19–25 live in the chat composer; 36–42 are tabs of the report.

## Test checklist (tick as you go)

- [ ] Welcome offers Google only (no email/password/phone anywhere)
- [ ] Consent appears once; not on case submit; sign-out/in doesn't repeat it or the tutorial
- [ ] Tutorial: Next, Back, Skip, progress dots, mini-demos respond to taps; replay from Settings
- [ ] Five-profile cap enforced in picker, switcher and family settings
- [ ] Switching profile changes cases, home copy and report access
- [ ] Chat: upload progress, failed upload + retry, remove, preview, Send blocked until uploads finish
- [ ] Send → analysis immediately; no review page; credit decremented; 0 credits → sheet, draft kept
- [ ] All five analysis behaviours; leave and return; reload mid-analysis resumes
- [ ] Report tabs, evidence sheet, uncertainty & gaps, doctor brief, share/PDF previews
- [ ] 20-question limit, persisted across reload, new analysis gets 20, urgent message
- [ ] Credits: three outcomes, pending → confirmed, restore, history
- [ ] Light/dark on desktop, tablet and phone widths; reduced-motion respects OS setting
- [ ] No patient-facing mention of internal specialists, counts, routing or model names

## What was tested here

Scripted Playwright (Chromium) runs against `next dev`: Journeys A, B, C, D, E and F plus all four non-normal analysis behaviours, at
1280×800 dark and 390×844 mobile (light and dark). All passed; no console errors; no horizontal overflow on mobile. `tsc --noEmit`
and ESLint are clean for the new code (the rest of the app is unchanged). **Not tested:** real devices, screen readers, Safari/Firefox,
the existing frontend/backend suites beyond what is listed in `03-risk-register-and-decisions.md`.

## Known limitations

* Simulated answers are keyword rules, not a model. They only cover LDL, HbA1c, haemoglobin, medicines, "second report", "simpler", "why did you mention" and urgent phrases.
* Report content is one fictional template (with three variants); it does not analyse what you type or attach.
* The web prototype demonstrates the *experience*. It does not prove native Android behaviour (haptics, camera, file picker, background work). A Compose design pass follows approval.
* Hindi is a selector only; text is not translated.
* The operator console is a concept with invented numbers.
* Accessibility is designed in (labels, focus rings, 44 px targets, reduced motion) but has not had an audit.

## Feedback log template

```
ID | Screen (#) | Device/theme | What I did | What I expected | What happened | Severity (blocker/major/minor/idea)
```
