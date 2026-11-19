# Google Play: Data safety form answer sheet

Written from what the app and backend really do (code and `docs/legal/privacy-policy.md`), for the **Android app, release 1**
(information only, no purchases). Answer the form exactly like this; every item marked **[OWNER]** is a fact only you can confirm.
Play's rule: data a service provider processes **on your behalf** does not count as "sharing"; data you give a provider for its
own use does. Confirm with your lawyer that the AI provider and Supabase/Render count as processors under your agreements.

## Checked in the code
* No analytics, crash-reporting, advertising or social SDK in the app (`mobile/package.json`, `android/app/build.gradle`).
* The Android permissions are `INTERNET` and `com.android.vending.BILLING` (Google Play Billing; `AndroidManifest.xml`; see `docs/launch/google-play-billing.md`). No location, contacts, microphone, SMS, calendar, files-access.
  Photos/PDFs come from the system picker or camera app the person opens.
* Cleartext traffic off, backup off, screenshots ALLOWED (FLAG_SECURE removed in versionCode 17).

## OWNER REVIEW REQUIRED: push notifications change this sheet
The Android app can now register for "your summary is ready" notices through **Firebase Cloud Messaging**
(`docs/push-notifications.md`). That adds, when a person turns notifications on:
* the permission `POST_NOTIFICATIONS` (Android 13+), and the Firebase Messaging SDK (a Google SDK; the "no SDK" line above is
  true for analytics, crash-reporting, advertising and social SDKs, not for this one);
* a Firebase registration token stored on the server against the account, which Play counts as **Device or other IDs**.
  **[OWNER + counsel: this sheet currently says Device or other IDs are "not collected". If push ships in the Play build,
  change that row to Collected = Yes, Shared = No (Google acts as processor for delivery), Optional = Yes, Purpose = App
  functionality, and update `docs/legal/privacy-policy.md`. Until then, ship the build without `google-services.json`: the
  Firebase SDK stays unconfigured and nothing is collected.]**
The notice's text never carries health details (`backend/app/push/service.py`).

## Section 1: Data collection and security

| Question | Answer |
|---|---|
| Does your app collect or share any of the required user data types? | **Yes** |
| Is all of the user data collected by your app encrypted in transit? | **Yes** (HTTPS only) |
| Do you provide a way for users to request that their data is deleted? | **Yes** (in-app: Settings -> Delete my account; web page: **[OWNER: public URL of `docs/legal/account-deletion.md`]**) |

## Section 2: Data types (collected = Yes; shared = No unless noted)

| Category | Type | Collected | Shared | Optional? | Purpose |
|---|---|---|---|---|---|
| Personal info | Name (the display name they choose) | Yes | No | Required | App functionality, Account management |
| Personal info | Email address | Yes | No | Required | App functionality, Account management |
| Health and fitness | Health info (reports, prescriptions, conditions, medicines, age, sex they enter) | Yes | No* | Required | App functionality |
| Photos and videos | Photos (pictures of reports/prescriptions they add) | Yes | No* | Optional | App functionality |
| Files and docs | Files and docs (PDF reports they add) | Yes | No* | Optional | App functionality |
| Messages | Other in-app messages (their questions in the case chat) | Yes | No* | Optional | App functionality |
| App activity | Other user-generated content (notes, question lists) | Yes | No | Optional | App functionality |
| App info and performance | none collected by the app | No | n/a | n/a | n/a |
| Financial info | none in the Android app (purchases are on the website, through Razorpay, not collected by the app) | No | n/a | n/a | n/a |
| Location, Contacts, Calendar, Audio, Device or other IDs, Web browsing, Search history | not collected | No | n/a | n/a | n/a |

\* Text taken from the person's documents (names and contact details removed first) is processed by the AI model provider to
write the report. If the provider acts only as your processor, Play treats this as **not shared**. **[OWNER + counsel: confirm
against OpenAI's terms and your Zero Data Retention status. If the provider keeps data for its own purposes, answer "Shared".]**

Also tick, for each type above: **data is processed ephemerally: No** (it is stored until the person deletes it); **data is
encrypted in transit: Yes**.

## Section 3: Security practices

| Practice | Answer |
|---|---|
| Data encrypted in transit | Yes |
| You can request data deletion | Yes |
| Committed to follow the Play Families Policy | No: the app is for adults, not for children |
| Independent security review | **No** (do not tick "Yes" until a review is done) |

## Things that must match the form
* The Privacy Policy must list the same data, the processors (Supabase, Render, the AI provider, n8n Cloud if used), and the
  retention; today it is still a draft with `[TO CONFIRM]` marks (`docs/legal/privacy-policy.md`).
* The in-app Privacy and Terms pages are **drafts** ("not yet a final legal privacy notice", "replaced before any public launch").
  Replace them before the public release.
* If a later release adds Google Play purchases, add **Financial info -> Purchase history** and update this sheet.
