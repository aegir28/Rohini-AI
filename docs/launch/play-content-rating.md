# Google Play: content rating (IARC questionnaire) answers

Matches the manifest and code of versionName 1.0.8 (versionCode 15). Every answer marked **[FOUNDER CONFIRM IN PLAY CONSOLE]**
depends on a fact or a build choice only the founder can confirm; read the question in the Console and answer it with the
confirmed fact. Nothing here is submitted yet. The three build decisions (location, push, billing) are in
`docs/launch/play-data-safety.md` section 2; if you remove a feature from the build, change the matching row here.

Category to choose: **Utility, Productivity, Communication or Other** (the app is not a game, social, news or dating app).
If Play Console offers "Medical" under App category in the listing, that is separate from this questionnaire.

| Question | Answer | Why |
|---|---|---|
| Violence (any kind, realistic or cartoon) | No | none |
| Blood or gore | No | reports are text; no depiction |
| Sexual content or nudity | No | none |
| Profanity or crude humour | No | none |
| Controlled substances: references to or depiction of drugs, alcohol, tobacco | **No** (it explains a person's own prescribed medicines in a medical context; it does not depict or promote drug use) | If the questionnaire has a "medicine/medical information" item, answer that it is informational |
| Gambling or simulated gambling | No | none |
| Fear or horror themes | No | none |
| Does the app let users interact or exchange content with other users | **[FOUNDER CONFIRM IN PLAY CONSOLE]** Chat between users: No. Each person sees only their own cases; family profiles belong to the same account. But the person can send a case or an appointment request to a clinic (`SendToClinic`, `RequestAppointment`), which a clinic member then reads. Whether the Console counts that as "exchange content with other users" is not verified | `backend/app/schemas/clinic.py`, `backend/app/schemas/appointments.py` |
| Does the app share the user's location | **Yes, with our own service only (not with other users)** [FOUNDER CONFIRM IN PLAY CONSOLE how the question is worded: "share location with other users" is No; "collects location" is Yes] | `ACCESS_COARSE_LOCATION` and `ACCESS_FINE_LOCATION` are in the manifest; the phone's coordinates go to `GET /partners/nearby` to list clinics by distance (`nearby-care.tsx`). If you remove the permissions and Nearby from the Play build, answer No |
| Does the app allow users to make purchases | **Yes** [FOUNDER CONFIRM IN PLAY CONSOLE] (the `com.android.vending.BILLING` permission and Play Billing 8.0.0 are in the build) | The purchase screens are compiled in only with `ROHINI_GOOGLE_BILLING=1` and the server flag is off by default, so a build without it shows no purchase. The form must follow the binary: if you ship without billing, remove the permission and the library and answer No |
| Does the app send notifications | Yes, optional, no health detail in the text (`POST_NOTIFICATIONS`, Firebase Messaging; only works if the build has `google-services.json`) [FOUNDER CONFIRM IN PLAY CONSOLE] | `docs/push-notifications.md` |
| Unrestricted web access / browser | No | links open the phone's browser; the app has no browser |
| User-generated content shown to others | No | private only |
| Does the app collect personal information from users | Yes (account and health records, see Data safety) | |

Expected result (not verified; the Console computes it): a low rating (for example PEGI 3 / Everyone). Set the **target audience to 18 and over** only (the app is not
designed for children), and answer "No" to "appeals to children".

## Declarations that are NOT the content rating but are required
* **Health apps declaration** (App content): the app provides health/medical **information**; it does not diagnose, treat, prescribe, or monitor.
  Do not tick or submit any medical-device statement until counsel confirms the wording [LAWYER REVIEW]. Choose the category closest to "medical reference / records" and state the
  disclaimer below.
* **Medical device / regulated health**: do NOT answer until counsel confirms the status and wording **[OWNER + counsel to confirm]**. Proposed store disclaimer (counsel to approve): "Rohini AI is a preparation tool. It does not diagnose, treat, cure or prevent any medical condition."
* **Government apps**: No. **News app**: No. **Ads**: No ads (no ad SDK in `build.gradle`).
* **Financial features** [FOUNDER CONFIRM IN PLAY CONSOLE]: the earlier answer "No" was written when the app sold nothing. The app now has Play Billing for report credits. That is an in-app purchase, and the Console's Financial features form is aimed at other kinds of apps (banking, loans, crypto and similar); this was not verified, so confirm it in the Console. `docs/app-release-checklist.md` still says "Financial features: none" and "Play Billing: not implemented"; fix it once you decide.
