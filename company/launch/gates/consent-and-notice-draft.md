# Consent screens and privacy notice: DRAFT for counsel (gate `consent_and_notice`)

Prepared by the compliance-trust bot, 2026-11-27. **This is draft text for counsel to approve, change or reject. It is not legal
advice and it closes no gate.** Every legal point is "counsel to confirm". Nothing here has been sent to anyone or published.
Synthetic data only today.

How to read this file:
* `[FOUNDER TO FILL]` = a fact only the founder can supply (address, officer name, entity). Nothing was invented.
* `[UNVERIFIED: ...]` = a statement the repository cannot prove. It must be proven, or removed from the public text, before use.
* `[BUILD: ...]` = the screen or flow promised in the text does not exist yet. The sentence must not go live until it does
  (`docs/production-readiness/15-patient-rights-and-clinician-workflow.md`).
* Words deliberately not used: "anonymised", "anonymous", "safe", "secure", "your data is protected", "only you", "doctor-reviewed".
  The AI is never called a doctor and is never said to diagnose, prescribe or advise treatment.
* Hindi is a working draft for a native speaker and for counsel. Meaning-for-meaning, not word-for-word.

## 0. What the code does today, and what this draft must not contradict (checked 2026-11-27)

| Fact | Where verified |
| --- | --- |
| Sign-up consent today is ONE tick: "I understand this is educational information, not a diagnosis or emergency service." It says nothing about collecting health records, the AI provider, children, or sharing. Version string `prototype-2026-10`. | `frontend/src/i18n/en.ts:262`, `hi.ts:265`, `frontend/src/features/auth/consent.ts` |
| Family member: two ticks, "I have this person's permission to share their health information" / "I am their parent or guardian". Version `family-v1`; version and time are stored. | `frontend/src/i18n/family-text.ts:39-48,76`; migration `20261028000001_family_people.sql` |
| Sign-in is Google (Supabase Auth); the current frontend keeps the email code for sign-up/reset per older docs. [UNVERIFIED which is live; confirm in the app] | `docs/adr/0009`, `docs/deployment.md` step 1 |
| PDF and typed text: server removes names, phones, emails, ID numbers by rules (`deidentify.py`) before text goes to the AI provider; the gateway refuses to send if something identifying remains. The module says it is "best-effort ... not a guarantee". | `backend/app/safety/deidentify.py:9-13` |
| **Photos are not read by OCR and are not scrubbed. They are sent to the AI model as base64 images** (`extractor=image-no-ocr`; Chat Completions `image_url` with `detail: high`, or Responses `input_image`). The gateway refuses to send any image unless the deployment is synthetic-only (`images_need_synthetic_data`). | `backend/app/docintel/extract.py:46-49`, `backend/app/ai/providers/openai.py:133-143,284-295`, `backend/app/ai/gateway.py:200-204` |
| Provider selected in `render.yaml`: OpenAI, Chat Completions (`ADVISORAI_OPENAI_API=chat`), model `gpt-6-luna`, `store: false`. Registry: `synthetic_test_only`, retention `unverified`. Owner states ZDR is enabled; no evidence held. | `render.yaml:45-58`, `registry/models.yaml`, `docs/production-readiness/16` |
| The chat ("Ask about your case") sends the person's question, confirmed medicine lines, last 10 chat messages and up to three background passages to the provider; told only "yourself or someone else", never names or relations. | `docs/family-and-chat.md:35-43` |
| Withdrawal of consent, data export, correction, grievance workflow, privacy-request log: **do not exist**. Case delete and account delete are written; the account-deletion SQL has **never been run on a database**. | `docs/production-readiness/15`, `docs/account-deletion-plan.md:59-61` |
| Share links: owner-chosen expiry, capped at 60 days in the table (default 14 days in the generic function; clinic shares are created with 60 days), optional view cap, revocable. Expired rows are not purged by time. | `supabase/migrations/20261112000001_case_share_links.sql:31,62`; `20261121000001_clinic_safety.sql:148` |
| Push: Firebase registration token stored in `push_devices` (raw token plus hash), up to 10 phones per account; notice text carries no health detail; lock-screen visibility PRIVATE. | `20261110000001_push_devices.sql`, `backend/app/push/fcm.py:63-73` |
| Reminder SMS: designed, flag OFF, no gateway chosen. Fixed text, no name or health detail. | `company/engineering/reminder-channel.md` |
| Payments: Razorpay and Google Play Billing code present; `payments_enabled=false`. | `backend/app/core/config.py:247-281`, `render.yaml:32` |

**Items in the existing docs that CONTRADICT the code, and which this draft therefore does not repeat** (founder and counsel to
see; the existing documents should be corrected in a separate change):
1. `docs/legal/privacy-policy.md:48-50` says the original PDF or photo "is not sent to the provider as a file; only extracted text
   segments are". For photos this misleads: photos are sent as inline images. Same wrong claim: `docs/provider-integration.md:41-43`
   ("Raw uploaded PDFs and images are never sent to OpenAI"). The counsel brief (`lawyer-brief.md` section 3) already carries the
   2026-11-26 correction.
2. `docs/legal/privacy-policy.md:9,96` address "Whitefield, Bengaluru" versus the Udyam registration (UDYAM-MP-23-...) and a founder based
   in Indore. This draft uses `[FOUNDER TO FILL]`.
3. `docs/legal/privacy-policy.md:66` and `account-deletion.md:25` say backups are kept "about 30 days". `docs/backup-and-restore.md:3`
   says the Free plan has no scheduled project backups; the only backups are manual (see `retention-and-deletion-draft.md`). The
   "30 days" is unsupported.
4. The notice must mention push tokens, clinic sharing, purchases and the family/child records; the existing policy omits them.

---

## PART A. IN-APP CONSENT SCREENS (English then Hindi)

Principles proposed for counsel: plain language; one purpose per tick; nothing pre-ticked; no tick bundled with using the basic
app where counsel says it must be separate; the notice is one tap away from every screen; the version id and the time of each
tick are stored; a changed notice asks again (`[BUILD: re-consent and per-purpose consent do not exist today]`). Whether the
DPDP Act or the SPDI Rules apply to a pilot, and what form consent must take, is Question 3 in `company/legal/lawyer-brief.md`
(counsel to confirm).

### A1. Before you start (sign-up screen)

**English**

> **Before you start**
>
> Rohini AI helps you understand your own medical records and prepare questions for your doctor. Rohini AI is not a doctor. It
> does not diagnose, prescribe, or tell you to start, stop or change any medicine. It is not an emergency service. In an
> emergency call 112 or 108.
>
> To do this we collect: your email and the name you choose; the documents, photos and notes you add; your age, sex and whether
> you are pregnant, if you tell us; and the reports and chat messages we create for you. See "What we collect" in the Privacy
> Notice.
>
> [ ] I have read the Privacy Notice and I understand Rohini AI is information to help me prepare for a doctor's visit, not a
> diagnosis and not an emergency service.
>
> [ ] I agree that Rohini AI may use the records I add, to make my report and answer my questions in this app.
>
> You can change your mind at any time in Settings (see "Take back your permission"). [BUILD: withdrawal does not exist]
>
> Privacy Notice (opens in the app) | Version: [VERSION ID, set by counsel]

**Hindi**

> **शुरू करने से पहले**
>
> Rohini AI आपको अपने मेडिकल रिकॉर्ड समझने और अपने डॉक्टर के लिए सवाल तैयार करने में मदद करता है। Rohini AI डॉक्टर नहीं है।
> यह बीमारी की जाँच (डायग्नोसिस) नहीं करता, दवा नहीं लिखता, और किसी दवा को शुरू करने, रोकने या बदलने को नहीं कहता। यह आपातकालीन
> सेवा नहीं है। आपातकाल में 112 या 108 पर कॉल करें।
>
> इसके लिए हम ये जानकारी लेते हैं: आपका ईमेल और आपका चुना हुआ नाम; आपके जोड़े हुए दस्तावेज़, फ़ोटो और नोट; आपकी उम्र, लिंग और
> गर्भावस्था (अगर आप बताएँ); और आपके लिए बनी रिपोर्ट और चैट संदेश। विस्तार "गोपनीयता सूचना" में "हम क्या जानकारी लेते हैं" में देखें।
>
> [ ] मैंने गोपनीयता सूचना पढ़ ली है और मैं समझता/समझती हूँ कि Rohini AI डॉक्टर के पास जाने की तैयारी में मदद करने वाली जानकारी है;
> यह बीमारी की जाँच नहीं है और आपातकालीन सेवा नहीं है।
>
> [ ] मैं सहमत हूँ कि Rohini AI मेरी जोड़ी हुई जानकारी का उपयोग इस ऐप में मेरी रिपोर्ट बनाने और मेरे सवालों के जवाब देने के लिए करे।
>
> आप कभी भी सेटिंग्स में अपनी अनुमति वापस ले सकते हैं ("अनुमति वापस लें" देखें)। [BUILD: वापसी की सुविधा अभी नहीं है]
>
> गोपनीयता सूचना (ऐप में खुलती है) | संस्करण: [VERSION ID, वकील तय करें]

Counsel to confirm: whether one tick can cover reading the notice and the health-data purpose, or they must be separate; whether
the "not a diagnosis" tick should stay a separate acknowledgement; wording of the age rule (the app is rated 18+).

### A2. How the AI part works (shown before the first analysis, and linked from Settings)

**English**

> **How your report is made**
>
> 1. We read your PDF or typed text on our server. We try to remove names, phone numbers, email addresses and ID numbers from the
>    text. This does not catch everything, so please do not type names or phone numbers into notes.
> 2. We send the remaining text to an AI service run by another company to prepare your report. [UNVERIFIED: the company named
>    here must be the one actually in use. The code selects OpenAI (model "GPT-6 Luna") through its Chat Completions interface.
>    Which country processes it, how long it keeps it, and whether it can use it to train its models are not confirmed. The
>    owner states a "zero data retention" arrangement is on; no document proves it yet.]
> 3. The AI service returns text. Our software checks it and shows it to you. The AI can be wrong. Please show it to your doctor.
>
> [FOUNDER TO FILL after the evidence exists: "The AI service is [NAME], processing in [COUNTRY/REGION], under terms that say it
> [keeps / does not keep] your text for [PERIOD] and [does / does not] use it to train its models." Until then this paragraph
> must not be shown to a real person, because real records are not allowed.]
>
> [ ] I understand my text will be processed by the AI service described above.

**Hindi**

> **आपकी रिपोर्ट कैसे बनती है**
>
> 1. हम आपकी PDF या टाइप किया हुआ टेक्स्ट अपने सर्वर पर पढ़ते हैं। हम उसमें से नाम, फ़ोन नंबर, ईमेल और पहचान संख्याएँ हटाने की कोशिश करते हैं।
>    यह हर चीज़ नहीं पकड़ पाता, इसलिए कृपया नोट में नाम या फ़ोन नंबर न लिखें।
> 2. बाक़ी टेक्स्ट हम एक दूसरी कंपनी की AI सेवा को भेजते हैं ताकि आपकी रिपोर्ट बन सके। [पुष्टि बाकी: यहाँ वही कंपनी लिखी जाए जो वास्तव में
>    उपयोग में है। कोड OpenAI (मॉडल "GPT-6 Luna") चुनता है। वह किस देश में प्रोसेस करती है, कितने समय तक रखती है, और अपने मॉडल को सिखाने में
>    इस्तेमाल करती है या नहीं, यह अभी पक्का नहीं है। मालिक के अनुसार "ज़ीरो डेटा रिटेंशन" चालू है; कोई दस्तावेज़ अभी इसे साबित नहीं करता।]
> 3. AI सेवा टेक्स्ट लौटाती है। हमारा सॉफ़्टवेयर उसे जाँचकर आपको दिखाता है। AI ग़लत हो सकता है। कृपया इसे अपने डॉक्टर को दिखाएँ।
>
> [FOUNDER TO FILL, सबूत मिलने के बाद: "AI सेवा [नाम] है, जो [देश/क्षेत्र] में प्रोसेस करती है, और उसकी शर्तों के अनुसार वह आपका टेक्स्ट
> [रखती है / नहीं रखती] [अवधि] तक और अपने मॉडल को सिखाने में [इस्तेमाल करती है / नहीं करती]।" तब तक यह अनुच्छेद किसी असली व्यक्ति को न दिखाया जाए।]
>
> [ ] मैं समझता/समझती हूँ कि मेरा टेक्स्ट ऊपर बताई गई AI सेवा द्वारा प्रोसेस होगा।

Counsel to confirm: whether naming the provider by category is enough or the name must appear; cross-border wording
(DPDP s.16 / Rule 15, and SPDI rules until then; Brief Q28-29); whether this needs its own tick or sits in A1.

### A3. Adding a photo (shown the first time a person picks a photo)

**English**

> **A photo is sent to the AI as a picture**
>
> If you add a photo (for example of a report, prescription or X-ray), we do NOT read it into text first and we do NOT remove
> names from it. The picture itself, including any name, phone number, hospital number or face that appears in it, is sent to the AI
> service described in "How your report is made". A photo can show more than you notice. Cover or crop names and numbers before you
> take it.
>
> A PDF or typed text is handled differently: we try to remove names first (this does not catch everything).
>
> [ ] I understand my photo will be sent to the AI service as a picture, with anything visible in it.
>
> [ ] Not now: use only PDF or typed text.
>
> **[Status note for counsel: in the current code, any image is refused unless the deployment is synthetic-only. Real photos cannot
> be processed. This screen is needed only if and when counsel and the clinical lead allow photos (gate `modality_validation`;
> `company/launch/gate-closure-board.md` row 16). Until then the app should say: "Photos are not available yet. Please use a PDF or
> typed text."]**

**Hindi**

> **फ़ोटो AI को तस्वीर की तरह भेजी जाती है**
>
> अगर आप कोई फ़ोटो जोड़ते हैं (जैसे रिपोर्ट, पर्चे या एक्स-रे की), तो हम उसे पहले टेक्स्ट में नहीं पढ़ते और उसमें से नाम नहीं हटाते। तस्वीर जैसी है वैसी ही, उसमें
> दिखने वाले किसी भी नाम, फ़ोन नंबर, अस्पताल नंबर या चेहरे के साथ, "आपकी रिपोर्ट कैसे बनती है" में बताई गई AI सेवा को भेजी जाती है। फ़ोटो में आपकी सोच से ज़्यादा कुछ
> दिख सकता है। फ़ोटो लेने से पहले नाम और नंबर ढक दें या कट कर दें।
>
> PDF या टाइप किया टेक्स्ट अलग तरह से संभाला जाता है: उसमें से हम पहले नाम हटाने की कोशिश करते हैं (यह हर चीज़ नहीं पकड़ पाता)।
>
> [ ] मैं समझता/समझती हूँ कि मेरी फ़ोटो, उसमें जो कुछ दिखता है उसके साथ, तस्वीर की तरह AI सेवा को भेजी जाएगी।
>
> [ ] अभी नहीं: सिर्फ़ PDF या टाइप किया टेक्स्ट इस्तेमाल करें।
>
> **[वकील के लिए टिप्पणी: मौजूदा कोड में तस्वीर तभी भेजी जाती है जब सेवा सिर्फ़ नकली (सिंथेटिक) डेटा पर चल रही हो। असली फ़ोटो अभी प्रोसेस नहीं हो सकतीं।
> तब तक ऐप में लिखा जाए: "फ़ोटो अभी उपलब्ध नहीं है। कृपया PDF या टाइप किया टेक्स्ट इस्तेमाल करें।"]**

### A4. Adding a family member or a child

**English**

> **Adding someone else's records**
>
> Add another person only if they have agreed, or if you are their parent or legal guardian. Their records are kept separate from
> yours. We do not send their name or your relationship to them to the AI service; it only learns that the report is "for
> someone else" and the details you give (age, sex, pregnancy). Their documents are processed the same way as yours.
>
> [ ] I have this adult's permission to add their health information to Rohini AI, and they know how it will be used.
>
> [ ] This person is under 18 (or cannot decide for themselves) and I am their parent or legal guardian.
>
> You can remove this person and their records in Settings.
>
> [Counsel to confirm everything here. The app is rated 18+. A parent may add a child's records. For under-18s the DPDP Act s.9
> asks for verifiable parental consent and restricts tracking and targeted advertising; whether a tick is enough, whether a
> healthcare exemption helps a non-clinic app, and whether to remove child profiles until a mechanism exists, are Brief Q9 and Q45.
> Proposed default until counsel answers: no child profile for any real user.]

**Hindi**

> **किसी और के रिकॉर्ड जोड़ना**
>
> किसी और को तभी जोड़ें जब उन्होंने हामी दी हो, या आप उनके माता-पिता या क़ानूनी अभिभावक हों। उनके रिकॉर्ड आपके रिकॉर्ड से अलग रखे जाते हैं। हम उनका नाम या आपसे उनका
> रिश्ता AI सेवा को नहीं भेजते; उसे सिर्फ़ इतना पता चलता है कि रिपोर्ट "किसी और के लिए" है, और वह ब्यौरा जो आप देते हैं (उम्र, लिंग, गर्भावस्था)। उनके दस्तावेज़ भी वैसे ही
> प्रोसेस होते हैं जैसे आपके।
>
> [ ] इस वयस्क की अनुमति मेरे पास है कि मैं उनकी स्वास्थ्य जानकारी Rohini AI में जोड़ूँ, और उन्हें पता है कि इसका उपयोग कैसे होगा।
>
> [ ] यह व्यक्ति 18 साल से कम है (या अपने फ़ैसले ख़ुद नहीं ले सकता) और मैं उसका माता-पिता या क़ानूनी अभिभावक हूँ।
>
> आप सेटिंग्स में इस व्यक्ति को और उनके रिकॉर्ड को हटा सकते हैं।
>
> [वकील पुष्टि करें। ऐप 18+ रेटिंग का है। माता-पिता बच्चे के रिकॉर्ड जोड़ सकते हैं। प्रस्तावित डिफ़ॉल्ट: वकील के जवाब तक किसी असली उपयोगकर्ता के लिए बच्चे की प्रोफ़ाइल नहीं।]

Build note: the existing `family-v1` text says "permission to share their health information" (it does not say with whom). The
version string must change when this wording is adopted. The delete wording "Their earlier reports stay" in
`family.manage.removeSure` (`family-text.ts:65`) conflicts with "remove this person and their records" above: removing a person
keeps their earlier reports. Counsel and the founder must decide which behaviour is intended.

### A5. Sharing with a doctor or clinic (consent v2, `vf2.1`)

**Important gap:** the vf2.1 consent text and `company/engineering/visit-flow-final.md` live on branch
`origin/claude/visit-flow-gaps` and could not be read in this session (no way to read another branch here). The text below is built
only from the design rules in `company/product/visit-flow-v2-plan.md` ("consent in the last step: what is sent, to whom, why, how
long, stop any time; separate consents; revocable") and from the share-link database facts. **Before counsel sees it, the CEO must
reconcile this section line by line with the exact vf2.1 strings and the actual behaviour.**

**English**

> **Send to [CLINIC / DOCTOR NAME, filled by the app]**
>
> You are asking [CLINIC NAME] to see your records for an appointment. This is your choice. Rohini AI does not give them medical
> advice from you, and does not charge them or you for this.
>
> **What they will see (tick each one):**
> [ ] A one-page summary of my report and my questions for the doctor. It does not include the AI's list of possible conditions.
>     [Reconcile with the "doctor brief" as built.]
> [ ] My details: [name / phone / age / sex, exactly the fields the app sends, shown here].
> [ ] The full report. [Only if the full-report route is kept; see open item below.]
>
> **Who will see it:** staff at [CLINIC NAME] who have access to its inbox. [Reconcile: roles; any staff member?]
> **Why:** so the clinic can prepare for your appointment.
> **For how long:** until [DATE, at most 60 days from now], or until you stop it, whichever is first. After that they can no
> longer open it from the link. A clinic may keep a copy it already made. [UNVERIFIED and counsel to confirm: what the clinic does
> with what it has seen; the clinic's own duties; whether the clinic is a separate data fiduciary.]
> **Stop any time:** Settings > Shared with doctors > Stop sharing. [BUILD: patient revoke of clinic shares is in the vf2 plan,
> check it exists.]
>
> The doctor may mark the facts in the brief as confirmed, corrected or not sure. Your report text is not changed by that. [Only
> if the Confirmed Case File feature is turned on; it is OFF by default; see `company/engineering/confirmed-case-file.md`.]
>
> [ ] I agree to send these items to [CLINIC NAME] for this appointment.

**Hindi**

> **[क्लिनिक / डॉक्टर का नाम] को भेजें**
>
> आप [क्लिनिक का नाम] से कह रहे हैं कि वे अपॉइंटमेंट के लिए आपके रिकॉर्ड देखें। यह आपका अपना चुनाव है। Rohini AI आपके बारे में उन्हें कोई चिकित्सा सलाह नहीं देता, और इसके
> लिए आपसे या उनसे शुल्क नहीं लेता।
>
> **वे क्या देखेंगे (हर एक पर टिक करें):**
> [ ] मेरी रिपोर्ट और डॉक्टर के लिए मेरे सवालों का एक पन्ने का सार। इसमें AI की "संभावित स्थितियों" की सूची शामिल नहीं है।
> [ ] मेरा ब्यौरा: [नाम / फ़ोन / उम्र / लिंग, ठीक वही जो ऐप भेजता है]।
> [ ] पूरी रिपोर्ट। [सिर्फ़ तब, जब पूरी रिपोर्ट का रास्ता रखा जाए।]
>
> **कौन देखेगा:** [क्लिनिक का नाम] के वे कर्मचारी जिनके पास इसके इनबॉक्स का अधिकार है।
> **क्यों:** ताकि क्लिनिक आपके अपॉइंटमेंट की तैयारी कर सके।
> **कितने समय तक:** [तारीख़, अधिकतम 60 दिन] तक, या जब आप रोक दें, जो भी पहले हो। उसके बाद वे लिंक से इसे नहीं खोल पाएँगे। जो प्रति क्लिनिक ने पहले ही बना ली हो, वह उनके पास रह सकती है।
> [पुष्टि बाकी / वकील पुष्टि करें: क्लिनिक देखी हुई जानकारी का क्या करता है; क्लिनिक की अपनी ज़िम्मेदारियाँ।]
> **कभी भी रोकें:** सेटिंग्स > डॉक्टरों के साथ साझा > साझा करना रोकें। [BUILD: जाँचें कि मौजूद है।]
>
> [ ] मैं सहमत हूँ कि ये चीज़ें इस अपॉइंटमेंट के लिए [क्लिनिक का नाम] को भेजी जाएँ।

Open items counsel must see (also founder-queue item 68): (1) the older clinic inbox route returns the whole report; should it be
restricted to the brief?; (2) the free-text note to the clinic (200 characters in `reply_note`, patient note) may hold health
details; (3) reschedule; (4) whether "the clinic is a separate fiduciary" is right; (5) a clinic is not a "doctor" for this text
unless a registered doctor is named; do not write "doctor" where a clinic desk reads it. A doctor tapping "Confirmed" is
anonymous (anyone with the link can tap); the patient line "Your doctor reviewed these facts" is therefore an unverified claim
(confirmed-case-file.md section 4, counsel item 1).

### A6. Notifications (push) and optional text-message reminders

**English (push)**

> **Notices on this phone**
> We can send a notice to this phone when your summary is ready or an appointment changes. The notice never contains health
> details; on the lock screen it only says that a notice arrived. To send it we store a code that identifies this phone and pass the
> notice through Google's Firebase service. You can turn this off in your phone settings or in Settings > Notices, and then we
> delete the code. [BUILD: confirm "delete the code on turning off" exists; today a token is dropped on sign-out, on an invalid
> response from Firebase, or when more than 10 phones exist.]
> [ ] Turn on notices

**English (SMS, only if built and approved; flag OFF today; wording already drafted as version v1 in `reminder-channel.md`)**

> [ ] Send me one text message the evening before each appointment I book through Rohini AI. The text will not contain my name or
> health details. I can stop any time by replying STOP or in Settings.

**Hindi**

> **इस फ़ोन पर सूचनाएँ**
> जब आपका सार तैयार हो या अपॉइंटमेंट बदले, हम इस फ़ोन पर सूचना भेज सकते हैं। सूचना में कभी स्वास्थ्य संबंधी ब्यौरा नहीं होता; लॉक स्क्रीन पर सिर्फ़ इतना दिखता है कि सूचना आई है। भेजने के लिए
> हम इस फ़ोन की पहचान वाला एक कोड रखते हैं और सूचना Google की Firebase सेवा से गुज़रती है। आप इसे फ़ोन सेटिंग या ऐप की सेटिंग्स में बंद कर सकते हैं; तब हम वह कोड हटा देते हैं। [BUILD: पुष्टि करें]
> [ ] सूचनाएँ चालू करें
>
> (SMS) [ ] मैं चाहता/चाहती हूँ कि Rohini AI से बुक किए हर अपॉइंटमेंट से एक शाम पहले मुझे एक टेक्स्ट संदेश मिले। संदेश में मेरा नाम या स्वास्थ्य ब्यौरा नहीं होगा। मैं कभी भी STOP लिखकर या सेटिंग्स में इसे रोक सकता/सकती हूँ।

### A7. Take back your permission, and delete

**English**

> **Your choices**
> * **Stop sharing** with a clinic: removes their access to the link. A clinic may keep what it already saw or copied.
> * **Delete one case:** removes that case's files, reports, chat and question lists from our systems. Copies in our backups may
>   remain until they expire: [PERIOD, from the retention schedule; see `retention-and-deletion-draft.md`].
> * **Delete my account:** removes your sign-in and everything you added, as above. We keep: a one-line record that an account was
>   deleted (no content); and, if you bought anything, a record of the payment (amount, date, provider order id) without your
>   account id, because [REASON, counsel to state]. [BUILD: the account-deletion SQL has not been run on a database.]
> * **Take back your permission** (stop us using your records for new reports): [BUILD: does not exist. Defined effect needed:
>   stop new analyses only, or delete? Counsel and founder to decide.]
> * **Download my data** and **correct something**: [BUILD: neither exists.]
> * **Complaint or question:** [GRIEVANCE OFFICER NAME: FOUNDER TO FILL], [EMAIL: FOUNDER TO FILL, a company-domain address if counsel
>   advises against Gmail], [POSTAL ADDRESS: FOUNDER TO FILL]. We will reply within [PERIOD: counsel to set].

**Hindi**

> **आपके विकल्प**
> * **क्लिनिक के साथ साझा करना रोकें:** लिंक से उनकी पहुँच हट जाती है। जो उन्होंने पहले देख या कॉपी कर लिया हो, वह उनके पास रह सकता है।
> * **एक केस हटाएँ:** उस केस की फ़ाइलें, रिपोर्ट, चैट और सवालों की सूचियाँ हमारे सिस्टम से हट जाती हैं। हमारे बैकअप में प्रतियाँ [अवधि, रिटेंशन तालिका से] तक रह सकती हैं।
> * **मेरा खाता हटाएँ:** आपका साइन-इन और आपके जोड़े सब रिकॉर्ड हट जाते हैं। हम रखते हैं: एक पंक्ति का रिकॉर्ड कि खाता हटाया गया (बिना किसी सामग्री के); और अगर आपने कुछ ख़रीदा है तो भुगतान का
>   रिकॉर्ड (रक़म, तारीख़, प्रदाता का ऑर्डर नंबर) बिना आपके खाते की पहचान के, क्योंकि [कारण, वकील बताएँ]। [BUILD: खाता-हटाने का SQL अभी किसी डेटाबेस पर चलाया नहीं गया।]
> * **अनुमति वापस लें:** [BUILD: अभी नहीं है; असर तय होना है।]
> * **मेरा डेटा डाउनलोड करें / कुछ सुधारें:** [BUILD: दोनों अभी नहीं हैं।]
> * **शिकायत या सवाल:** [शिकायत अधिकारी का नाम: FOUNDER TO FILL], [ईमेल: FOUNDER TO FILL], [डाक पता: FOUNDER TO FILL]। हम [अवधि: वकील तय करें] के भीतर जवाब देंगे।

---

## PART B. PRIVACY NOTICE (full text)

*Proposed to replace `docs/legal/privacy-policy.md`. Counsel to restructure to whatever form the law requires.*

### B1. English

**Rohini AI Privacy Notice**
Version: [VERSION ID, set by counsel] | Last updated: [DATE, set when approved]

**Who is responsible for your information.** [FOUNDER TO FILL: legal name and form of the person or entity, for example sole
proprietor or company; counsel to confirm what to write] ("we"), operating the Rohini AI app (app id `ai.rohini.app`).
Address: [FOUNDER TO FILL: registered address]. Whether we are the "data fiduciary", and whether a clinic you send a case to is a
separate one, is for counsel to confirm.

**What Rohini AI is, and is not.** Rohini AI helps you understand your own medical records and prepare questions for your doctor.
It is not a doctor. It does not diagnose, prescribe, or tell you to start, stop or change any medicine. It is not an emergency
service. In an emergency call 112 or 108. It can be wrong.

**What we collect.**
* Account: your email address, how you sign in (Google, or an email code) and the name you choose to show.
* Health records you add: PDFs, photos and typed text; your notes and questions; and, if you tell us, your age or date of birth,
  sex and whether you are pregnant.
* Records of people you add (family members, a child): the same, plus the name and relationship you type, and the fact that you
  ticked permission or guardianship (with the wording version and time).
* What we make for you: your cases, the report, chat messages and question lists, and any "ask about your case" answers.
* Sharing: if you send a case to a clinic, a share link and what you chose to send, the clinic's code, when it was opened, and any
  short note you or the clinic add.
* Appointments: a clinic's code, the time slot, the status, and a short reply note, if you book through the app.
* Notices: for push, a code that identifies your phone (a Firebase registration token) and your language. For text-message
  reminders [only if turned on]: your phone number and the version of the consent you saw.
* Purchases [only if turned on; off today]: the credits you were given and used, and order records (amount, date, provider order
  id). We never see your card or UPI details; the payment company handles them. [UNVERIFIED: confirm for Razorpay and Google Play.]
* Technical records: counts and codes that say what the service did (for example that an analysis ran, how long it took, how many
  credits it used), your network address in a one-way hashed form for abuse checks [confirm: audit IP is stored only as an HMAC,
  `docs/deployment.md` secrets table], and errors. We design our logs to hold codes and counts, not medical content. We do not
  claim this has been checked on the live services yet. [UNVERIFIED: gate `sensitive_log_review_hosting` is not tested.]
* We do not ask for your location, contacts or microphone. We use no advertising tools. We have no analytics tool in the app.
  Google Play may show us crash and performance reports if you allowed that on your phone.

**Why we use it, and who can see it.** To run your account, read your records, prepare your report and answers, send the notices
and appointment messages you ask for, prevent misuse, and keep the service working. We do not sell your information and we do not use
it for advertising. [Counsel to confirm the purposes. Counsel to say whether we may use records to improve the product or to
test the AI, with what consent. Today: no.] Other people see your records only if you send them (see Sharing) or if the law
requires it [counsel to confirm]. Our own staff [FOUNDER TO FILL: who has access to production data and under what rule].

**The companies that help us run Rohini AI.** We use these services. Each may handle your information on our behalf:
* Database, sign-in and file storage: Supabase. [UNVERIFIED: region. Earlier drafts say Tokyo, Japan; confirm in the dashboard.]
* Our server: Render. [UNVERIFIED: earlier drafts say Singapore, but `render.yaml` sets no region; confirm in the dashboard.]
* The AI service that prepares your report: [NAME] ([UNVERIFIED: the code selects OpenAI, model "GPT-6 Luna", through its Chat
  Completions interface, with a request setting `store: false`. Country, retention and training terms are not confirmed. The
  owner states a zero-data-retention arrangement is on; no document proves it.])
* Notices to your phone: Google Firebase Cloud Messaging.
* Sign-in: Google (if you choose it).
* Purchases [only if turned on]: [Razorpay and/or Google Play Billing].
* Workflow service n8n Cloud: [UNVERIFIED: whether it is used live; the setting `ADVISORAI_ORCHESTRATOR=local` in `render.yaml` says
  the backend runs the review itself, but `ADVISORAI_N8N_ENABLED=true` is also set. The docs say n8n handles no document text. Confirm and remove if unused.]
* Source code and encrypted backup files: GitHub. [Counsel to say whether it must be listed.]
The full list with what each one sees is in `subprocessor-register.md`. Some of these services are outside India. [Counsel to
confirm what must be said about transfers abroad; Brief Q28 to Q30.]

**How the AI part works.** [Same text as screen A2 and A3 in this file. The photo paragraph MUST be kept: photos go to the AI as
pictures and names are not removed from them. The old sentence that the original file is not sent MUST NOT be used.]

**Sharing with a clinic or doctor.** Only if you choose, per case and per clinic, on the sharing screen. What is sent is what you
tick there. The link works only for the period you see (never more than 60 days) and you can stop it any time. A clinic may keep what
it saw or copied. We cannot control what a clinic does with it; its own privacy practice applies. [Counsel to confirm: clinic as
separate fiduciary; the exact text of consent `vf2.1`.]

**Children and family.** The app is for adults (18+). A parent or legal guardian may add a child's records and an adult may add
another adult's records only with that person's permission. [Counsel to confirm the consent mechanism for under-18s under DPDP s.9
and the Rules, the Families-policy answer in Play Console, and whether child profiles stay.]

**How long we keep it.** See the schedule: [INSERT the table from `retention-and-deletion-draft.md` once counsel approves it.]
Short version proposed: your records stay while your account exists; you can delete a case or the whole account; backups may keep a
copy until [PERIOD: unverified, see below]. We keep a one-line record that an account was deleted and, for paid orders,
the payment record without your account id, for [PERIOD and REASON: counsel to state].

**Backups.** [UNVERIFIED: the existing text says "about 30 days". The repository shows no scheduled backups on the free
plan, only a manual encrypted copy held by the owner. State the real facts after the plan and schedule are set. Do not publish
"30 days" until it is true.]

**Protection.** Files sit in private storage and open only through short-lived links. Each person's records are limited to that
person's account in the database. Connections use HTTPS. The app keeps your sign-in in its private storage and hides health screens
from screenshots and the recent-apps view. No system is perfect, and we cannot promise that nothing can go wrong. [Counsel to
confirm the wording; do not add "safe" or "secure".]

**Your rights and choices.** You can open your cases, reports and PDFs. You can delete a case or your account in the app. You can
stop sharing with a clinic. [BUILD: ask to download your data, correct something, take back permission, and make a complaint
are not built.] To ask anything or complain: [GRIEVANCE OFFICER NAME: FOUNDER TO FILL], [EMAIL: FOUNDER TO FILL], [POSTAL
ADDRESS: FOUNDER TO FILL]. We will reply within [PERIOD: counsel to set; the old "7 days" promise was removed as unconfirmed]. If
you are not satisfied you may [counsel to state: Data Protection Board of India or other route, and when it applies].

**Something goes wrong.** If your information is exposed, we will [counsel to state: whom we tell, how fast; DPDP and CERT-In
duties; Brief Q5].

**Changes.** If we change this notice we will change the version and date and, for changes that matter, ask you again in the app.
[BUILD: re-consent does not exist.]

**Contact.** [GRIEVANCE OFFICER, ADDRESS, EMAIL: FOUNDER TO FILL]

### B2. Hindi (working draft, native-speaker and counsel review needed)

**Rohini AI गोपनीयता सूचना**
संस्करण: [VERSION ID, वकील तय करें] | अंतिम अद्यतन: [तारीख़, मंज़ूरी पर भरें]

**आपकी जानकारी की ज़िम्मेदारी किसकी है।** [FOUNDER TO FILL: व्यक्ति या संस्था का क़ानूनी नाम और रूप; वकील बताएँ क्या लिखना है] ("हम"), जो Rohini AI ऐप (ऐप आईडी `ai.rohini.app`) चलाते हैं।
पता: [FOUNDER TO FILL: पंजीकृत पता]। हम "डेटा फ़िड्युशरी" हैं या नहीं, और जिस क्लिनिक को आप केस भेजते हैं वह अलग फ़िड्युशरी है या नहीं, यह वकील तय करेंगे।

**Rohini AI क्या है और क्या नहीं।** Rohini AI आपको अपने मेडिकल रिकॉर्ड समझने और अपने डॉक्टर के लिए सवाल तैयार करने में मदद करता है। यह डॉक्टर नहीं है। यह बीमारी की जाँच नहीं करता, दवा नहीं लिखता, और किसी दवा को शुरू करने,
रोकने या बदलने को नहीं कहता। यह आपातकालीन सेवा नहीं है। आपातकाल में 112 या 108 पर कॉल करें। यह ग़लत हो सकता है।

**हम क्या जानकारी लेते हैं।**
* खाता: आपका ईमेल, साइन-इन का तरीका (Google या ईमेल कोड) और आपका चुना हुआ नाम।
* आपके जोड़े स्वास्थ्य रिकॉर्ड: PDF, फ़ोटो और टाइप किया टेक्स्ट; आपके नोट और सवाल; और अगर आप बताएँ तो उम्र या जन्म की तारीख़, लिंग और गर्भावस्था।
* आपके जोड़े लोगों (परिवार, बच्चे) के रिकॉर्ड: यही सब, साथ में आपका लिखा नाम और रिश्ता, और यह कि आपने अनुमति या अभिभावक होने पर टिक किया (शब्दों के संस्करण और समय के साथ)।
* जो हम आपके लिए बनाते हैं: आपके केस, रिपोर्ट, चैट संदेश, सवालों की सूचियाँ और "अपने केस के बारे में पूछें" के जवाब।
* साझा करना: अगर आप क्लिनिक को केस भेजते हैं, तो शेयर लिंक और जो आपने भेजना चुना, क्लिनिक का कोड, कब खोला गया, और आपका या क्लिनिक का जोड़ा छोटा नोट।
* अपॉइंटमेंट: क्लिनिक का कोड, समय, स्थिति और छोटा जवाबी नोट, अगर आप ऐप से बुक करें।
* सूचनाएँ: पुश के लिए आपके फ़ोन की पहचान वाला कोड (Firebase टोकन) और आपकी भाषा। टेक्स्ट रिमाइंडर के लिए [सिर्फ़ चालू होने पर]: आपका फ़ोन नंबर और आपने जो सहमति देखी उसका संस्करण।
* ख़रीदारी [सिर्फ़ चालू होने पर; अभी बंद]: आपको मिले और इस्तेमाल हुए क्रेडिट, और ऑर्डर रिकॉर्ड (रक़म, तारीख़, प्रदाता का ऑर्डर नंबर)। आपके कार्ड या UPI का ब्यौरा हम नहीं देखते; भुगतान कंपनी संभालती है। [पुष्टि बाकी]
* तकनीकी रिकॉर्ड: कोड और गिनती जो बताते हैं कि सेवा ने क्या किया (जैसे विश्लेषण चला, कितना समय लगा, कितने क्रेडिट लगे), दुरुपयोग जाँच के लिए आपके नेटवर्क पते का एकतरफ़ा हैश रूप [पुष्टि करें], और त्रुटियाँ। हम अपने लॉग में कोड और गिनती रखने की रूपरेखा बनाते हैं, चिकित्सा सामग्री नहीं।
  हम यह नहीं कहते कि इसे चालू सेवाओं पर जाँचा जा चुका है। [पुष्टि बाकी]
* हम आपकी लोकेशन, कॉन्टैक्ट या माइक्रोफ़ोन नहीं माँगते। हम विज्ञापन टूल नहीं चलाते। ऐप में कोई एनालिटिक्स टूल नहीं है। अगर आपने फ़ोन में अनुमति दी हो तो Google Play हमें क्रैश और परफ़ॉर्मेंस रिपोर्ट दिखा सकता है।

**हम इसका उपयोग क्यों करते हैं, और कौन देख सकता है।** आपका खाता चलाने, आपके रिकॉर्ड पढ़ने, आपकी रिपोर्ट और जवाब बनाने, आपकी माँगी सूचनाएँ और अपॉइंटमेंट संदेश भेजने, दुरुपयोग रोकने और सेवा चालू रखने के लिए। हम आपकी जानकारी बेचते नहीं और विज्ञापन के लिए
इस्तेमाल नहीं करते। [वकील उद्देश्य पुष्टि करें; उत्पाद सुधारने या AI जाँचने के लिए उपयोग की अनुमति और सहमति पर वकील बताएँ। आज: नहीं।] दूसरे लोग आपके रिकॉर्ड तभी देखते हैं जब आप भेजें ("साझा करना" देखें) या क़ानून माँगे [वकील पुष्टि करें]। हमारे अपने कर्मचारी: [FOUNDER TO FILL: उत्पादन डेटा तक किसकी पहुँच, किस नियम से]।

**वे कंपनियाँ जो Rohini AI चलाने में मदद करती हैं।**
* डेटाबेस, साइन-इन और फ़ाइल भंडारण: Supabase। [पुष्टि बाकी: क्षेत्र]
* हमारा सर्वर: Render। [पुष्टि बाकी: क्षेत्र]
* आपकी रिपोर्ट बनाने वाली AI सेवा: [नाम] ([पुष्टि बाकी: कोड OpenAI, मॉडल "GPT-6 Luna" चुनता है; देश, रिटेंशन और ट्रेनिंग की शर्तें पक्की नहीं; मालिक के अनुसार ज़ीरो डेटा रिटेंशन चालू है, कोई दस्तावेज़ नहीं])
* फ़ोन पर सूचनाएँ: Google Firebase Cloud Messaging।
* साइन-इन: Google (अगर आप चुनें)।
* ख़रीदारी [सिर्फ़ चालू होने पर]: [Razorpay और/या Google Play Billing]।
* वर्कफ़्लो सेवा n8n Cloud: [पुष्टि बाकी: चालू उपयोग में है या नहीं]
* सोर्स कोड और एन्क्रिप्टेड बैकअप फ़ाइलें: GitHub। [वकील बताएँ]
इनमें से कुछ सेवाएँ भारत के बाहर हैं। [विदेश भेजने पर क्या लिखना है: वकील पुष्टि करें]

**AI वाला हिस्सा कैसे काम करता है।** [वही पाठ जो स्क्रीन A2 और A3 में है। फ़ोटो वाला अनुच्छेद रखना ज़रूरी है: फ़ोटो तस्वीर के रूप में AI को जाती हैं और उनसे नाम नहीं हटाए जाते। "मूल फ़ाइल नहीं भेजी जाती" वाला पुराना वाक्य इस्तेमाल न करें।]

**क्लिनिक या डॉक्टर के साथ साझा करना।** सिर्फ़ आपकी पसंद से, हर केस और हर क्लिनिक के लिए, साझा करने की स्क्रीन पर। जो भेजा जाता है वही है जिस पर आप वहाँ टिक करते हैं। लिंक सिर्फ़ उतने समय चलता है जितना आप देखते हैं (60 दिन से ज़्यादा कभी नहीं) और आप कभी भी रोक सकते हैं। क्लिनिक जो देख या कॉपी कर चुका हो वह रख सकता है। क्लिनिक उसका क्या करता है यह हमारे नियंत्रण में नहीं; उसकी अपनी गोपनीयता नीति लागू होती है। [वकील पुष्टि करें]

**बच्चे और परिवार।** ऐप वयस्कों (18+) के लिए है। माता-पिता या क़ानूनी अभिभावक बच्चे के रिकॉर्ड जोड़ सकते हैं, और एक वयस्क दूसरे वयस्क के रिकॉर्ड तभी जोड़ सकता है जब उस व्यक्ति ने अनुमति दी हो। [वकील पुष्टि करें]

**हम कब तक रखते हैं।** [वकील की मंज़ूरी के बाद `retention-and-deletion-draft.md` की तालिका यहाँ डालें।] प्रस्तावित संक्षेप: आपके रिकॉर्ड खाते के रहने तक रहते हैं; आप केस या पूरा खाता हटा सकते हैं; बैकअप में प्रति [अवधि: पुष्टि बाकी] तक रह सकती है। हम "खाता हटाया गया" की एक पंक्ति का रिकॉर्ड और, भुगतान वाले ऑर्डर के लिए, आपके खाते की पहचान के बिना भुगतान का रिकॉर्ड [अवधि और कारण: वकील बताएँ] तक रखते हैं।

**बैकअप।** [पुष्टि बाकी: पुराने पाठ में "लगभग 30 दिन" है; रिपॉज़िटरी में मुफ़्त प्लान पर कोई निर्धारित बैकअप नहीं दिखता। असली तथ्य तय होने के बाद लिखें। "30 दिन" तब तक न छापें जब तक वह सच न हो।]

**सुरक्षा के उपाय।** फ़ाइलें निजी भंडारण में हैं और सिर्फ़ थोड़े समय वाले लिंक से खुलती हैं। डेटाबेस में हर व्यक्ति के रिकॉर्ड उसी के खाते तक सीमित हैं। कनेक्शन HTTPS से होते हैं। ऐप आपका साइन-इन अपने निजी भंडार में रखता है और स्वास्थ्य स्क्रीन को स्क्रीनशॉट और हालिया ऐप्स की झलक से छिपाता है। कोई भी व्यवस्था पूरी तरह दोषमुक्त नहीं होती, और हम यह वादा नहीं कर सकते कि कुछ ग़लत नहीं होगा। [वकील शब्द पुष्टि करें]

**आपके अधिकार और विकल्प।** आप अपने केस, रिपोर्ट और PDF खोल सकते हैं। आप ऐप में केस या खाता हटा सकते हैं। आप क्लिनिक के साथ साझा करना रोक सकते हैं। [BUILD: अपना डेटा डाउनलोड करना, कुछ सुधारना, अनुमति वापस लेना और शिकायत दर्ज करना अभी नहीं बने हैं।] कुछ पूछने या शिकायत के लिए: [शिकायत अधिकारी का नाम: FOUNDER TO FILL], [ईमेल: FOUNDER TO FILL], [डाक पता: FOUNDER TO FILL]।
हम [अवधि: वकील तय करें] के भीतर जवाब देंगे। संतुष्ट न हों तो [वकील बताएँ: भारतीय डेटा संरक्षण बोर्ड या अन्य रास्ता, और कब]।

**कुछ ग़लत हो जाए।** अगर आपकी जानकारी उजागर हो जाए, तो हम [वकील बताएँ: किसे और कितनी जल्दी बताएँगे] करेंगे।

**बदलाव।** अगर हम यह सूचना बदलते हैं तो संस्करण और तारीख़ बदलेंगे और ज़रूरी बदलावों पर ऐप में फिर से आपकी सहमति माँगेंगे। [BUILD: दोबारा सहमति अभी नहीं है]

**संपर्क।** [शिकायत अधिकारी, पता, ईमेल: FOUNDER TO FILL]

---

## PART C. Questions this draft raises for counsel (full list in `counsel-handoff-index.md`)

1. Regime now (SPDI Rules 2011 vs DPDP Act) and the form consent must take; one tick or per purpose; re-consent on change.
2. Whether the notice may name the AI provider by category only; what cross-border text is needed.
3. Photos: acceptable at all once ZDR evidence exists, given the image cannot be de-identified; what text; what the clinical lead needs.
4. Children: mechanism, or remove child profiles; Play Families/target-audience answer.
5. Clinic sharing: fiduciary roles; exact vf2.1 text; the whole-report route; free-text notes; doctor "Confirmed" wording.
6. Whether "we try to remove names" is acceptable wording at all, given its coverage is unmeasured (Brief Q8).
7. Grievance officer: whether a Gmail address is acceptable, who must be named, response times.
8. Whether any statement about backups can be made before a backup plan exists.
