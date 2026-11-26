# Google Play: Data safety form answer sheet

Written from the manifest and code of the current build (versionName 1.0.8, versionCode 15) and `docs/legal/privacy-policy.md`.
Rule for this sheet: **nothing is claimed that was not read in the code.** Where the answer depends on a fact only the founder or
counsel can confirm, or on a choice for the Play build, the line is marked **[FOUNDER CONFIRM IN PLAY CONSOLE]** (open the
Console, read the question, answer it with the confirmed fact) or **[OWNER + counsel]**.

Play's rule: data a service provider processes **on your behalf** does not count as "sharing"; data you give a provider for its
own use does. Confirm with counsel that the AI provider and Supabase/Render count as processors under your agreements.
A form that disagrees with the binary is a policy violation and an account-level risk: if you change what the build contains,
re-do this sheet.

## 1. What the build declares and does (verified in the code)

Source: `mobile/android/app/src/main/AndroidManifest.xml`, `mobile/android/app/build.gradle`, the frontend and backend code named below.

| Item | What is in the build | Where |
|---|---|---|
| Permissions in the manifest | `INTERNET`, `com.android.vending.BILLING`, `POST_NOTIFICATIONS`, `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION` (and the optional feature `location.gps`, not required) | `AndroidManifest.xml` lines 55-62 |
| No other permission | No camera, contacts, microphone, SMS, calendar, storage permission. Photos and PDFs come from the system picker or the system camera app | manifest comment, `<queries>` block |
| Location | Asked only when the person opens "Find care near you" (and once on Home through a prompt). The phone's coordinates are sent to our backend as `lat` and `lng` in `GET /partners/nearby`, which returns clinics sorted by distance. The code does not store them. If the person refuses, the app sends a fixed fallback point (Bengaluru), not the person's location | `frontend/src/components/nearby/nearby-care.tsx`, `backend/app/api/partners.py` (`nearby`), `backend/app/services/partners.py` |
| What else Nearby records | A "viewed" / "called" / "directions" / "booked" tap on a clinic card is stored with the account id and the clinic id (no coordinates) | `partner_leads` in migration `20261118000001_partner_discovery.sql` |
| Push notifications | Firebase Cloud Messaging SDK is a dependency. It starts only if `mobile/android/app/google-services.json` exists at build time (git-ignored; not in the tree). With it, a registration token is stored on the server against the account. The notice carries no health detail | `build.gradle` lines 58-77, `docs/push-notifications.md`, migration `20261110000001_push_devices.sql`, `backend/app/push/service.py` |
| Billing | The Play Billing library (8.0.0) and the `BILLING` permission are in the build. The purchase screens are compiled in only when built with `ROHINI_GOOGLE_BILLING=1`; the server flag `google_billing_enabled` is off by default | `build.gradle` line 58, `mobile/scripts/build-web.mjs` line 52, `docs/launch/google-play-billing.md` |
| Analytics, ads, crash reporting, social SDK | None in `mobile/package.json` or `build.gradle` (Firebase Messaging only, see above) | |
| Network and storage | HTTPS only (cleartext off), backup off, screenshots blocked (FLAG_SECURE) in release | `AndroidManifest.xml`, `mobile/RELEASE.md` |
| Data sent to other people on the person's own action | "Send this case to a clinic" and "Request an appointment" send the case (if attached) and an optional name or phone ending the person types to the clinic, only after a consent tick (`consent: true` is required by the API) | `backend/app/schemas/clinic.py` (`SendToClinic`), `backend/app/schemas/appointments.py` (`RequestAppointment`) |

## 2. Decisions the founder must make for the Play build (they change the answers below)

Each decision must match the binary that is uploaded. Pick one per row and write it in `company/decision-log.md`.

| Feature | Option A: ship it | Option B: leave it out of the Play build | Effect on this sheet |
|---|---|---|---|
| Location (Nearby) | Declare Location below | Remove both location permissions from the manifest and hide Nearby | A: "Approximate" and "Precise" location rows = Yes. B: Location = not collected |
| Push notices | Build with `google-services.json`; declare Device or other IDs | Build without `google-services.json` (the SDK stays unconfigured, nothing is collected); also remove `POST_NOTIFICATIONS` | A: Device or other IDs = Yes. B: not collected |
| Play Billing | Declare Purchase history; fill the Financial features answers | Remove the `BILLING` permission and the billing library from the build | A: Financial info > Purchase history = Yes. B: Financial info = not collected |

Until you decide, the form must follow the manifest as it stands: **all three declared** (the "Option A" answers below).

## 3. Section 1: Data collection and security

| Question | Answer |
|---|---|
| Does your app collect or share any of the required user data types? | **Yes** |
| Is all of the user data collected by your app encrypted in transit? | **Yes** (HTTPS only) |
| Do you provide a way for users to request that their data is deleted? | **Yes** (in-app: Settings -> Delete my account; web page: **[FOUNDER CONFIRM IN PLAY CONSOLE: public URL of the deletion page; none exists yet, see the QA audit, P0-2]**) |
| Account deletion proven end to end? | **Not yet** (`docs/account-deletion-plan.md`, "Not proven"). Do not tick the deletion answer as final until it is tested on a throwaway project |

## 4. Section 2: Data types

"Shared" is **No** unless noted. Optional means the person can use the app without giving it.

| Category | Type | Collected | Shared | Optional? | Purpose | Status |
|---|---|---|---|---|---|---|
| Personal info | Name (display name they choose; the optional name typed when sending to a clinic) | Yes | No | Required for the display name | App functionality, Account management | Verified in code |
| Personal info | Email address | Yes | No | Required | App functionality, Account management | Verified in code |
| Personal info | Phone number | Only if the person types one as the optional "name or phone ending" for a clinic | n/a | Optional | App functionality | **[FOUNDER CONFIRM IN PLAY CONSOLE]** whether to declare it; it is free text, not a phone field |
| Health and fitness | Health info (reports, prescriptions, conditions, medicines, age, sex, pregnancy answer, for the person and for family members they add) | Yes | No* | Required | App functionality | Verified in code |
| Photos and videos | Photos (pictures of reports they add) | Yes | No* | Optional | App functionality | Verified in code |
| Files and docs | Files and docs (PDF reports they add) | Yes | No* | Optional | App functionality | Verified in code |
| Messages | Other in-app messages (their questions in the case chat) | Yes | No* | Optional | App functionality | Verified in code |
| App activity | Other user-generated content (notes, question lists) | Yes | No | Optional | App functionality | Verified in code |
| App activity | Other actions (taps on a clinic card: viewed, called, directions, booked, stored with the account) | Yes | No | Optional | App functionality | Verified in migration `20261118000001`; **[FOUNDER CONFIRM IN PLAY CONSOLE]** the category |
| Location | **Precise location** (the phone's coordinates, sent to our backend for Nearby) | **Yes** (Option A) | No | **Optional** (the app works without it) | App functionality | Verified: `nearby-care.tsx`, `GET /partners/nearby`. See "ephemeral" note below |
| Location | **Approximate location** | **Yes** (Option A) | No | Optional | App functionality | `ACCESS_COARSE_LOCATION` is declared; the same coordinates are sent. Play asks for both when both permissions are present |
| Device or other IDs | **Firebase registration token** (push) | **Yes** (Option A, only if the Play build contains `google-services.json`) | No (Google delivers the notice as processor, **[OWNER + counsel]**) | Optional (the person turns notices on) | App functionality | Verified: `push_devices` migration |
| Financial info | **Purchase history** (Google Play purchases of report credits) | **Yes** (Option A, if the billing screens are in the Play build) | No | Optional | App functionality | Verified: `PlayBilling.java`, `docs/launch/google-play-billing.md`. Card or UPI details never reach us (Google Play handles payment) **[OWNER confirm]** |
| App info and performance | none collected by the app | No | n/a | n/a | n/a | No crash or analytics SDK found |
| Contacts, Calendar, Audio, Web browsing, Search history | not collected | No | n/a | n/a | n/a | No permission for them |

\* Text taken from the person's documents (a server-side step tries to remove names and contact details first; it is not a guarantee) and, in this test version, photos of documents as images are processed by the AI model provider to
write the report. If the provider acts only as your processor, Play treats this as **not shared**. **[OWNER + counsel: confirm
against the provider's terms and the zero-retention status. `render.yaml` says the account is NOT zero-retention today, and
`registry/release_gates.yaml` has no gate passed. If the provider keeps data for its own purposes, answer "Shared".]**

**Clinic sharing (open question):** when the person sends a case or requests an appointment, health info and an optional name go
to the clinic. Play's "shared" definition has an exemption for transfers the person starts with a clear in-app action, but it has
conditions. **[OWNER + counsel: decide whether to answer "Shared: Yes" for Health info and Name for these features, or rely on the
exemption.]** This sheet does not decide it.

**"Processed ephemerally" for Location [FOUNDER CONFIRM IN PLAY CONSOLE]:** the code does not store the coordinates, but they
arrive in a URL query string. Whether the host's request logs keep that query string is **not verified** (the app's own logger
records method and path only; Render's and any proxy logs were not checked). Answer "ephemeral" only after checking the host's
log settings.

For the other types: **data is processed ephemerally: No** (stored until the person deletes it); **encrypted in transit: Yes**.

## 5. Section 3: Security practices

| Practice | Answer |
|---|---|
| Data encrypted in transit | Yes |
| You can request data deletion | Yes (see the section 3 caveat: not yet proven) |
| Committed to follow the Play Families Policy | No: the app is for adults, not for children |
| Independent security review | **No** (do not tick "Yes" until a review is done) |

## 6. Things that must match the form

* The Privacy Policy must list the same data (including location, the push token and purchase history), the processors (Supabase,
  Render, the AI provider, Firebase/Google for push, n8n Cloud if used) and the retention. Today it is a draft with `[TO CONFIRM]`
  marks (`docs/legal/privacy-policy.md`); `company/legal/claims-audit-status.md` item 4 already lists push, purchases and clinic
  sharing as missing from it.
* The in-app Privacy and Terms pages are **drafts** ("not yet a final legal privacy notice"). Replace them before the public release.
* The in-app Privacy text must also say location is sent to our service to list nearby clinics **[OWNER + counsel]**.
* `docs/security-app.md` and `docs/app-test-checklist.md` section 7 still list INTERNET only; they must be updated to the five
  permissions above before the test is run.
