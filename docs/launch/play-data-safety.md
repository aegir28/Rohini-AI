# Google Play: Data safety form answer sheet

Written from what the app and backend really do (code and `docs/legal/privacy-policy.md`, dated 23 Nov 2026). Answer the form
exactly like this. Play's rule: data a service provider processes **on your behalf** does not count as "sharing"; data you give a
provider for its own use does. Items marked **[CONFIRM]** are facts only the owner can verify.

## Checked in the code
* No analytics, crash-reporting, advertising or social SDK in the app. The Google SDKs present are Firebase Cloud Messaging
  (notifications) and Google Play Billing (purchases).
* Android permissions (`AndroidManifest.xml`): `INTERNET`, `BILLING`, `POST_NOTIFICATIONS`, `ACCESS_COARSE_LOCATION`,
  `ACCESS_FINE_LOCATION`. No contacts, microphone, SMS, calendar or file-access permission. Photos and PDFs come from the system
  picker or camera the person opens.
* Cleartext traffic off, backup off, screenshots ALLOWED (FLAG_SECURE removed).
* Location is read only when the person taps "Show nearby care". The server uses it to sort clinics by distance, does not save it
  to the account and does not log it (`--no-access-log`; app logs record the path only).

## Section 1: Data collection and security

| Question | Answer |
|---|---|
| Does your app collect or share any of the required user data types? | **Yes** |
| Is all of the user data collected by your app encrypted in transit? | **Yes** (HTTPS only) |
| Do you provide a way for users to request that their data is deleted? | **Yes**. In app: Settings -> Storage and data -> Delete account. Web page: the public URL of `docs/legal/account-deletion.md` (paste it in the "Delete account URL" box). |

## Section 2: Data types

| Category | Type | Collected | Shared | Optional? | Purpose |
|---|---|---|---|---|---|
| Personal info | Name (display name) | Yes | No | Required | App functionality, Account management |
| Personal info | Email address | Yes | No | Required | App functionality, Account management |
| Personal info | Phone number (only if the person types one for an appointment, or a clinic registers) | Yes | Yes, with the clinic the person chooses | Optional | App functionality |
| Health and fitness | Health info (reports, prescriptions, conditions, medicines, age, sex) | Yes | No* | Required | App functionality |
| Location | Approximate location | Yes | No | Optional | App functionality (nearby clinics). Not stored with the account. |
| Location | Precise location | Yes | No | Optional | App functionality (nearby clinics). Not stored with the account. |
| Photos and videos | Photos (pictures of reports) | Yes | No* | Optional | App functionality |
| Files and docs | Files and docs (PDF reports) | Yes | No* | Optional | App functionality |
| Messages | Other in-app messages (case chat) | Yes | No* | Optional | App functionality |
| App activity | Other user-generated content (notes, question lists, appointment requests, clinic reports) | Yes | Yes, appointment details and an attached report go to the clinic the person chooses | Optional | App functionality |
| Financial info | Purchase history (order number, amount, date; Google Play takes the payment, the app never sees card or UPI details) | Yes | No | Optional | App functionality |
| App info and performance | none collected by the app | No | n/a | n/a | n/a |
| Device or other IDs | Firebase notification token | Yes | No (Google delivers the notice as our processor) | Optional | App functionality |
| Contacts, Calendar, Audio, Web browsing, Search history | not collected | No | n/a | n/a | n/a |

Note on "Shared": Play does not count a transfer the person starts on purpose to a clinic of their choice, but declare it in
the privacy policy (it is, in section 4). If the console's wording makes you choose, answer **Yes** for those two rows to be safe.

\* Text taken from the person's documents (names and contact details removed first) is processed by an AI model provider to write
the report. If the provider acts only as our processor, Play treats this as **not shared**. **[CONFIRM: the provider's terms; if it
keeps data for its own purposes, answer "Shared".]**

For every type: **processed ephemerally: No** (stored until deleted); **encrypted in transit: Yes**.

## Section 3: Security practices

| Practice | Answer |
|---|---|
| Data encrypted in transit | Yes |
| You can request data deletion | Yes |
| Follow the Play Families Policy | No: the app is for adults |
| Independent security review | **No** (do not tick Yes until a review is done) |

## Things that must match the form
* The Privacy Policy (final, 23 Nov 2026) lists the same data, the processors (Supabase Tokyo, Render Singapore, n8n Cloud, the
  AI provider, Firebase / Google Play) and the retention. If you change one, change the other.
* The in-app Privacy and Terms pages carry the same short text (`frontend/src/content/public-pages.ts`).
* Put the same public privacy-policy URL in Play Console (Store listing and App content -> Privacy policy).
* **[CONFIRM]** the AI provider and its country, n8n Cloud's region, and the operator address in the policy.
