# Google Play: content rating (IARC questionnaire) answers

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
| Does the app let users interact or exchange content with other users | **No** | each person sees only their own cases; family profiles belong to the same account |
| Does the app share the user's location | **Yes** (with our server, only to sort nearby clinics by distance; not shared with other users) | `ACCESS_COARSE_LOCATION` / `ACCESS_FINE_LOCATION`, asked only when the person taps Show nearby care |
| Does the app allow users to make purchases | **Yes** in a build with Google Play Billing on (report packs); **No** in the billing-off build | Answer for the build you upload to that track |
| Unrestricted web access / browser | No | links open the phone's browser; the app has no browser |
| User-generated content shown to others | No | private only |
| Does the app collect personal information from users | Yes (account and health records, see Data safety) | |

Expected result: a low rating (for example PEGI 3 / Everyone). Set the **target audience to 18 and over** only (the app is not
designed for children), and answer "No" to "appeals to children".

## Declarations that are NOT the content rating but are required
* **Health apps declaration** (App content): the app provides health/medical **information**; it is **not** a medical device,
  does not diagnose, treat, prescribe, or monitor. Choose the category closest to "medical reference / records" and state the
  disclaimer below.
* **Medical device / regulated health**: answer that the app is not a regulated medical device (it does not diagnose, treat or monitor). Have your lawyer confirm once.
* **Government apps**: No. **Financial features**: None (buying report packs in the app is not a financial service). **News app**: No. **Ads**: No ads.
