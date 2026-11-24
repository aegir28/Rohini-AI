# Proposed bios (DRAFT, not applied, founder applies)

Character counts are hand counts with margin; the platform's own counter is the final check. Limits used: Instagram bio 150,
X bio 160, LinkedIn page tagline 120, LinkedIn About 2,600 (verify current limits in each app before pasting).
Rules: no medical claims, no number, no "trusted/accurate/safe", not-a-doctor wording where it fits, no Play link, no prices.
Instagram: set once and do not edit for at least 30 days (the previous account was disabled after rapid username changes).
Do not change the username, name or profile photo repeatedly; each of those is a risk signal on a new account.

## Instagram @ai.rohinicorp
Name field (30): `Rohini AI` (9 chars)

**Bio, English (about 110 chars):**
```
Prepares your questions for your doctor from your own records. Not a doctor. Test version, sample data only.
```
**Bio, Hindi (about 100 chars), use as a second language line in the first pinned post and Story highlight, not in the bio field,** because 150 characters cannot hold both without dropping the disclaimer:
```
अपने रिकॉर्ड से डॉक्टर के लिए सवाल तैयार करता है। डॉक्टर नहीं। परीक्षण संस्करण, केवल नमूना डेटा।
```
Alternative single bilingual bio, only if the founder wants Hindi in the field (about 135 chars, check the counter):
```
Questions for your doctor, from your records. Not a doctor. Test version.
डॉक्टर नहीं। परीक्षण संस्करण, नमूना डेटा।
```
Link field: leave empty until counsel clears the Play listing and a website exists. Category: none or "Software" (do not pick a medical or health category; it invites health-claim review). Contact button: founder decides whether to show the company email (see questions).

## X @therohiniai
**Bio, English (about 144 chars):**
```
Prepares your questions for your doctor from your own reports. Not a doctor, no medical advice. Test version, sample data only. Hindi + English.
```
**Bio, Hindi (about 105 chars), for the pinned Hindi reply, since X allows one bio:**
```
अपनी रिपोर्ट से डॉक्टर के लिए सवाल तैयार करता है। डॉक्टर नहीं, मेडिकल सलाह नहीं। परीक्षण संस्करण, केवल नमूना डेटा।
```
Location: India (do not name a city unless the founder chooses). Website: empty for now. Display name: `Rohini AI`.
Note: the claims audit (`claims-audit.md` item 18) is still waiting for the live bio text; paste it and the bot will compare it with this draft.

## LinkedIn company page (founder-led)
**Tagline (about 90 chars):**
```
Questions for your doctor, prepared from your own reports. Test version, sample data only.
```
**Tagline HI (about 75 chars), put as first line of the About section's Hindi paragraph:**
```
अपनी रिपोर्ट से डॉक्टर के लिए सवाल। परीक्षण संस्करण, केवल नमूना डेटा।
```
**About (EN, about 800 chars):**
```
Rohini AI is a preparation tool. It reads your own records and drafts questions to take to your doctor, so a visit starts with
understanding instead of confusion. It is not a doctor and does not give medical advice. Your doctor decides.

For clinics we are testing a simple daily "Today" list of appointments, your own open hours, and a day-before reminder.

We are early. This is a test version and it works on sample, fictional data only. We do not publish numbers we have not measured,
and we do not use anyone's name or photo without written consent. We build in public and write in Hindi and English.

Founder-led. Clinics and health-tech people who want to see it or talk about it: message the page.
```
**About (HI):**
```
Rohini AI तैयारी का साधन है। यह आपके अपने रिकॉर्ड पढ़कर डॉक्टर से पूछने लायक सवाल तैयार करता है, ताकि मुलाक़ात उलझन से नहीं,
समझ से शुरू हो। यह डॉक्टर नहीं है और मेडिकल सलाह नहीं देता। फ़ैसला आपके डॉक्टर का होता है।

क्लीनिकों के लिए हम रोज़ की "आज" सूची, अपने खुलने के समय और एक दिन पहले की याद दिलाने की सुविधा का परीक्षण कर रहे हैं।

हम अभी शुरुआत में हैं। यह परीक्षण संस्करण है और केवल नमूना, काल्पनिक डेटा पर चलता है। जो आँकड़े हमने नापे नहीं, वे हम नहीं
छापते, और किसी का नाम या फ़ोटो लिखित सहमति के बिना इस्तेमाल नहीं करते। हम खुले में बनाते हैं, हिन्दी और अंग्रेज़ी में लिखते हैं।

संस्थापक के नेतृत्व में। जो क्लीनिक या हेल्थ-टेक से जुड़े लोग इसे देखना या बात करना चाहें, वे पेज को संदेश भेजें।
```
Page details: industry "Software Development" (not hospitals or health care providers); size "1" or "2-10" (true value, founder confirms); no founded-year claim until the entity details are confirmed; no website until one exists.

## Bio check (guardrail self-check)
| Item | G1 no doctor-like claim | G3 no number | G4 no endorsement | G5 test version | G6 not-a-doctor | G8 no legal-status claim | G9 no privacy claim |
| --- | --- | --- | --- | --- | --- | --- | --- |
| IG bio | pass | pass | pass | pass | pass | pass | pass |
| X bio | pass | pass | pass | pass | pass | pass | pass |
| LinkedIn tagline and About | pass | pass | pass | pass | pass | pass | pass |

Stretch flagged: the bios contain the word "doctor" (in "your doctor" and "not a doctor"), which the task rule says to avoid, but the
guardrail file lists "Prepares your questions for your doctor" and the not-a-doctor disclaimer as allowed wording.
The "We do not publish numbers we have not measured ... written consent" sentence in LinkedIn About is a promise; keep only if the founder agrees to be held to it.
