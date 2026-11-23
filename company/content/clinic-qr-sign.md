# Clinic QR sign: layout brief (words only; DRAFT; do not print or place anywhere yet)

## Status and hold conditions
* The QR in the app (`frontend/src/components/clinic/clinic-qr.tsx`, text in `frontend/src/i18n/clinic-text.ts`) sends a patient to install Rohini AI from Google Play and then enter the clinic code.
* Two holds apply, both red: (1) the Play listing may not be linked until counsel clears it (`claims-audit.md` items 2, 3); (2) a sign in a real waiting room invites real patients, which the gates forbid while the product is synthetic-data-only (`registry/release_gates.yaml`, `plan-90-days.md` section 2).
* So there are two versions. **Version T (test)** may be shown to a clinic owner on a screen or paper in a meeting, to explain the idea. **Version L (live)** is for the waiting room and must not be printed until the gates close, counsel signs the wording, and the founder approves it.
* The sign never names a doctor, never carries a doctor photo, and never uses a hospital or association logo.

## Format
A4 portrait and A5 portrait, print-friendly black-and-teal on white paper (`#ffffff` background, ink `#0e2523`, teal `#0e7c74`), readable from one metre. Hindi and English in separate halves of equal size, Hindi on top (the clinic's patients read it first), English below. Fonts: Instrument Sans and Noto Sans Devanagari. Logo (light version) top centre. QR code in the middle, at least 6 cm wide on A4, white quiet margin around it, never recoloured below contrast.

## Version T (test) wording, top to bottom
1. Small tag at top: "Test version: sample data only" / "परीक्षण संस्करण: केवल नमूना डेटा"
2. Headline HI: "डॉक्टर से मिलने से पहले, अपने सवाल तैयार करें।"
   Headline EN: "Before you see your doctor, get your questions ready."
3. QR placeholder box: "[QR: not active in test version]" / "[QR: परीक्षण संस्करण में चालू नहीं]"
4. Line under QR HI: "स्कैन करें, फिर इस क्लीनिक का कोड डालें: [CLINIC CODE]"
   EN: "Scan, then enter this clinic's code: [CLINIC CODE]"
5. Three short steps (numbered, one line each):
   * EN: "1. Scan the code. 2. Add your records. 3. Send your questions to the clinic before your visit."
   * HI: "1. कोड स्कैन करें। 2. अपने रिकॉर्ड जोड़ें। 3. मुलाक़ात से पहले अपने सवाल क्लीनिक को भेजें।"
   (In Version T, replace "Add your records" with "Add sample records", "नमूना रिकॉर्ड जोड़ें".)
6. Disclaimer block, in both languages, at least half the headline size, never smaller than body text:
   EN: "Rohini AI is a preparation tool, not a doctor. It does not give medical advice. Your doctor decides. It can make mistakes."
   HI: "Rohini AI तैयारी का साधन है, डॉक्टर नहीं। यह मेडिकल सलाह नहीं देता। फ़ैसला आपके डॉक्टर का होता है। इसमें गलतियाँ हो सकती हैं।"
7. Emergency line (needed on anything health-adjacent in a clinic): EN "In an emergency, call your local emergency number or go to the nearest hospital now." HI "आपातकाल में अभी अपने स्थानीय आपातकालीन नंबर पर कॉल करें या नज़दीकी अस्पताल जाएँ।" (Wording matches the Play listing's "Important" paragraph; counsel to confirm.)
8. Footer: "Clinic name: [CLINIC NAME]. Listing here is not an endorsement or a guarantee of care." / "क्लीनिक का नाम: [CLINIC NAME]। यहाँ सूची में होना सिफ़ारिश या देखभाल की गारंटी नहीं है।" (adapted from `claims-audit.md` item 10; counsel to confirm.)

## Version L (live) differences, applied only after the holds clear
* Remove the "Test version" tag and the placeholder QR note; QR points to the counsel-cleared Play listing URL: `[URL: only after counsel clears]`.
* "Add sample records" becomes "Add your records" only when real data is allowed (gates closed).
* Any privacy sentence (for example "your records are private") is omitted unless counsel supplies wording (`claims-audit.md` items 3, 15).

## Do not put on the sign
No doctor names, qualifications, photos or registration numbers; no "approved", "verified", "trusted", "recommended", "free" (clinic terms and price unconfirmed); no number of users or clinics; no speed or accuracy line; no WhatsApp or SMS reminder promise (push notice only); no discount or offer; no Play badge until cleared.

## Production notes
Founder or clinic prints it; bots do not order printing (spend is red). Use the QR generated inside the clinic's own app screen so the clinic code is correct. Test the scan on two phones before any print run. Keep a copy of the approved text in `company/content/` with the date.

Guardrail self-check: G1 pass (preparation wording) | G3 no number | G4 no endorsement, footer says so | G5 Version T states test | G6 both languages | G8/G9 no status or privacy claim | features: QR and clinic code exist; Today and reminders not mentioned | link: placeholder only.
