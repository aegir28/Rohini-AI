# Reminder channel: design, cost budget, registrations (DRAFT for founder review)

Status: designed and built behind flags that are OFF. Nothing is registered, nothing is sent, no migration is applied to any live
database. Scope set by the founder on 2026-11-24: **WhatsApp is out** (no Meta Business verification, no template work). Channels:
in-app push (exists, stays the default), SMS in India (optional second channel), email (possible third, design only).

Honesty rule: every price below is an ESTIMATE from third-party vendor pages summarised in `company/finance.md` and
`company/finance/cost-model.csv` section 9. None was measured. Regulatory points are from general knowledge and are marked
UNVERIFIED until counsel or the official source confirms them (the TRAI/DLT documents were not opened for this note).

## 1. Channel comparison

| | In-app push (built) | SMS in India (stub built) | Email (design only) |
| --- | --- | --- | --- |
| Reaches | Android app users who allowed notices | Any phone number the patient gave | Patients with an email on their account |
| Cost per message incl. 18 % GST | INR 0 (FCM is a no-cost product, `finance.md`) | INR 0.12 / 0.24 / 0.35 (low / base / high; vendor blogs, UNVERIFIED) | about INR 0.01 or less through a bulk email service (UNVERIFIED, no source read; confirm on the chosen vendor's page) |
| One-off set-up | none | DLT registration about INR 5,900 incl. GST (vendor blogs, UNVERIFIED), plus founder time | domain sender authentication (SPF, DKIM, DMARC); no regulator step known |
| Approval needed | none | Principal entity registration, sender id (header) and content template approval on an operator's DLT portal; each template gets an id | none from a regulator; the vendor may review the account |
| Consent rule we apply | per phone, per account (exists) | explicit opt-in in the app, number stored only with the consent record | explicit opt-in in the app (same table design, a later channel value) |
| Read by | only the phone owner | anyone holding the phone: the text must reveal nothing | anyone with the mailbox open |
| Weak points | patient must have the Android app and allow notices; iOS not built | Hindi text is Unicode: 80 characters is two SMS parts (see 2), so about double the cost; DLT delays; carrier delivery not guaranteed | low open rates, mailbox is shared in many families; not built |
| Recommendation | default for everyone | optional, patient chooses it in the app; ship only after DLT is complete | later, only if SMS cost or reach proves a problem |

WhatsApp was compared in the first draft (utility template about INR 0.115 Meta fee plus a provider markup, `finance.md`) and
is dropped by founder decision.

## 2. Cost budget (SMS), per clinic per month

Formula: reminders x cost per message. One reminder per confirmed appointment, evening before only.

| Reminders per clinic per month | Low (0.12) | Base (0.24) | High (0.35) |
| ---: | ---: | ---: | ---: |
| 200 | INR 24 | INR 48 | INR 70 |
| 300 (model default low) | INR 36 | INR 72 | INR 105 |
| 600 | INR 72 | INR 144 | INR 210 |

* All of the above assumes every reminder goes by SMS in one part. In practice only patients who chose SMS get it; the rest get
  the free push, so this is a ceiling for the 200-reminder case, not an expected cost.
* **Hindi doubles it.** The Hindi sentence is 80 characters; Unicode SMS fits 70 in one part and 67 per part when joined, so it is
  two parts (UNVERIFIED rule of thumb; confirm with the gateway). English is 91 characters in the basic character set (160 per
  part): one part. Budget the Hindi reminder at twice the figures above, or shorten the Hindi wording until it fits 70.
* Plus one-off DLT about INR 5,900 incl. GST (UNVERIFIED). Gateway minimum recharge or monthly fees are unknown: ask the vendor.
* A clinic plan of INR 1,999 a month (net of GST about INR 1,694) carries INR 24 to 210 here: not a margin risk unless volume or the
  Hindi share is far higher than assumed.
* Guard rails in code: per-clinic daily cap (default 100 external reminders a day, `ADVISORAI_REMINDER_DAILY_CAP_PER_CLINIC`);
  one reminder per appointment ever; every claimed message writes a ledger row (`reminder_cost_ledger`) with the estimated cost
  in paise, summed by `reminder_cost_summary`. Reconcile the ledger against the vendor's invoice monthly; the ledger is an
  estimate until then (`basis = estimate`).
* Estimated unit costs live in settings (`ADVISORAI_REMINDER_COST_PAISE_SMS`, default 24 = the base case) and must be replaced with
  the invoiced rate.

## 3. Consent, opt-in and opt-out model

* **Opt-in is the patient's own act, in the app**, per account: they choose push, SMS or none, enter the number, and see the
  consent wording. The migration records `consent_at` and `consent_version` (which wording they saw) with the number; a database
  constraint makes an SMS preference without a number and a consent record impossible. A clinic can never enter or see a patient's
  number; booking an appointment is NOT consent to SMS.
* Default is push only. No external message goes to anyone who did not choose SMS.
* **Opt-out, three ways:** (1) reply STOP (also unsubscribe, cancel, end, quit and the Hindi words in `messages.py`), handled by
  the webhook: it sets the account to "none" and erases the stored number and consent; (2) switch to push or none in the app,
  which erases the number too; (3) account deletion cascades. After STOP only the patient, in the app, can opt in again.
* Every SMS ends with the STOP instruction. Whether an inbound reply path exists depends on the sender (a header-only DLT sender
  often cannot receive replies): UNVERIFIED, and a real risk for this design. If the chosen gateway cannot receive STOP replies,
  the text must instead point to the app ("turn off in Settings") and the template and webhook change accordingly. Decide this
  before registering the template.
* Consent wording (version `v1`, draft, English; Hindi to be checked by a native speaker): "Send me one SMS the evening before
  each appointment I book through Rohini AI. The SMS will not contain my name or health details. I can stop any time by replying
  STOP or in Settings." Counsel to review.

## 4. Quiet hours (India time)

* The day-before job runs only 17:00 to 20:00 IST (existing rule). The dispatcher adds its own rule: no external message before
  09:00 or from 20:00 IST. India has no daylight saving, so a fixed +05:30 offset is exact.
* Reminders for tomorrow are sent once, that evening. Nothing is sent on the day, nothing is repeated, a missed window is not
  caught up in the morning.
* TRAI limits promotional SMS to roughly 09:00 to 21:00 and these are not promotional, but we keep to the stricter window
  (UNVERIFIED, counsel to confirm which category an appointment reminder is).

## 5. One reminder, exact approved text

One reminder per appointment, the evening before, ever. Fixed text, no variables: no name, no clinic, no time, no doctor, no
health detail. The same sentence is submitted as the DLT content template (no variable slots, so approval should be simple).

| Language | Text (template key `appointment_day_before_v1`) |
| --- | --- |
| English | Reminder: you have an appointment tomorrow. To stop these reminders reply STOP. - Rohini AI |
| Hindi (draft, native-speaker check pending) | याद दिलाना: कल आपका अपॉइंटमेंट है। ये संदेश रोकने के लिए STOP लिखें। - Rohini AI |

Residual privacy point: even this text tells whoever sees the phone that the person has an appointment and that "Rohini AI"
is involved. It names no clinic and no condition. Counsel question 4 asks whether the brand name should be dropped from the SMS.
Tests pin the English text and check both texts for digits, variable slots and medical words.

## 6. How it works in code (all flags OFF)

```
existing job (appointment_reminders.py, 17:00-20:00 IST, marks reminder BEFORE sending)
   └─ if ADVISORAI_REMINDER_CHANNEL_ENABLED and a provider is set:
        ReminderDispatcher.dispatch(appointment, patient)
          1 quiet hours (09:00-20:00 IST)        -> else nothing
          2 reminder_target_for(patient)          -> no consent / opted out => in-app push as before
          3 reminder_delivery_claim(...)          -> ONE row per appointment (unique), daily cap, cost ledger row, all in one call
          4 provider.send(fixed text)             -> reminder_delivery_result(sent | failed)
   └─ otherwise: in-app push exactly as before
provider webhook -> POST /webhooks/reminders/sms   (mounted only if flag on AND ADVISORAI_REMINDER_WEBHOOK_SECRET set)
          HMAC-SHA256 signature checked before the body is read; events: delivery status (forward only), inbound STOP
```

* Providers: `FakeProvider` (tests), `LogProvider` (dry run, logs by type only, never number or text), `SmsProvider` (stub: builds
  the request, refuses to send without key, sender id and an injected transport; no HTTP client exists in the code, so nothing
  can leave until someone writes and reviews a transport).
* Failure rules: a definite rejection falls back to push; an unknown failure (timeout) is NOT retried and NOT followed by a push,
  because the SMS may have arrived (at-most-once beats double messages). A capped clinic's patients get push instead.
* Migration `supabase/migrations/20261125000001_reminder_channel.sql` (rollback in `supabase/rollback/`, test
  `supabase/tests/database/35_reminder_channel.test.sql`): three tables with RLS forced and no grants, eight SECURITY DEFINER
  functions, new system operation `reminders.channel` (ADR 0005 needs a line added when it is applied). It was run only against a
  throwaway local scratch Postgres with stubbed parent tables, then deleted; it has not been run against Supabase.
* The webhook body is a normalised shape; the chosen gateway's real delivery-report format needs a small adapter, and its real
  signature scheme must be confirmed (assumed `sha256=<hex HMAC of raw body>` in header `x-signature-256`).
* Not built (needs the app team, not this task): the Settings screen where the patient chooses SMS, enters the number and sees the
  consent wording, and the privacy policy and Play Data safety updates (a phone number becomes personal data we hold).

## 7. What the founder must register and configure (red: founder acts)

1. Decide whether SMS is wanted at all before spending: budget in section 2, one-off about INR 5,900 (UNVERIFIED).
2. Choose a DLT-registered SMS gateway (it usually guides registration). Ask it: price per part in INR incl. GST for English and
   Unicode, minimum recharge, delivery-report format and signature, whether STOP replies can be received, API for sending.
3. **DLT:** register the principal entity (Udyam certificate, PAN, authorised person) on one operator's DLT portal; get the entity
   id. Registration fee and time: UNVERIFIED.
4. **Sender id (header):** a 6-letter alphabetic sender, for example a short form of Rohini; register under the transactional/
   service category; get it approved.
5. **Content templates:** submit the English and Hindi sentences in section 5 exactly (Hindi as Unicode) as service/transactional
   templates; get a template id for each. Any later wording change means re-approval.
6. Hand the gateway key, sender id, entity id and template ids to the backend only as environment variables on the host, never in
   the repo: `ADVISORAI_REMINDER_SMS_API_KEY`, `..._SMS_SENDER_ID`, `..._SMS_DLT_ENTITY_ID`, `..._SMS_DLT_TEMPLATE_ID_EN`,
   `..._SMS_DLT_TEMPLATE_ID_HI`, `ADVISORAI_REMINDER_WEBHOOK_SECRET`. Then `ADVISORAI_REMINDER_PROVIDER=sms` and
   `ADVISORAI_REMINDER_CHANNEL_ENABLED=true`, only after steps 7 to 9.
7. Review and approve applying migration `20261125000001` to Supabase (red); first try `ADVISORAI_REMINDER_PROVIDER=log` on a test
   clinic with synthetic accounts.
8. Counsel sign-off on the consent wording and privacy policy update (section 8).
9. A reviewed transport (the actual HTTP call to the gateway) must be written and tested against the gateway's sandbox with fake
   numbers; this is engineering work that waits for steps 2 to 5.
10. No Meta Business verification, no WhatsApp number, no template submission: removed from scope.

## 8. Questions for counsel (do not send; founder decides whether and to whom)

1. DPDP Act and Rules: is a patient's phone number, held to send appointment reminders, covered by the consent we describe, and
   what must the notice say (purpose, withdrawal, grievance contact)? Which regime applies before the main DPDP duties commence
   (SPDI Rules or DPDP)? Does storing the number alongside "has appointments" make it sensitive health data?
2. Is consent captured in the app (checkbox plus wording version plus timestamp) enough evidence, and how long must we retain it
   after the patient opts out or deletes the account? (We erase the number on opt-out; we keep no consent record afterwards.)
3. TRAI Telecom Commercial Communications Customer Preference Regulations and DLT: is an appointment reminder a transactional
   or service message category? Does it need the patient to be off or on the DND register, and may it be sent when the number is
   on DND? What sender-id and template rules apply, and what are the penalties for a mismatch?
4. Does the words "Rohini AI" in an SMS to a patient about an appointment disclose health information, given the product name? Would
   a generic sender be safer?
5. Is a STOP reply mandatory for transactional messages, and is pointing to in-app settings an acceptable alternative where the
   sender cannot receive replies?
6. Can a clinic's patient give consent for messages that mention an appointment made at a clinic, when Rohini AI, not the clinic,
   sends them? Who is the data fiduciary and who the processor (clinic, Rohini AI, SMS gateway)? Does the gateway need a data
   processing agreement, and is it acceptable that it processes the number outside India (cross-border rule)?
7. Quiet hours: are there any binding time limits for service SMS beyond those we apply (09:00 to 20:00)?
8. Minors: appointments for a child are booked by a parent; whose number and consent apply (DPDP verifiable parental consent)?

## 9. Risks

* DLT approval can take days and be rejected; the Hindi template adds Unicode handling and doubles cost per message.
* STOP replies may be impossible on a header-only sender (section 3).
* The SMS reveals the existence of an appointment to anyone with the phone.
* Unit costs are unverified vendor-blog ranges; the ledger is an estimate until reconciled with an invoice.
* Delivery reports are not guaranteed; "sent" does not mean read.
* One backend instance is still assumed by the job; the database claim makes a second instance safe against double SMS, but the
  push path keeps its earlier limit.
