# Brand kit notes (DRAFT for founder approval, nothing published)

Owner: growth-content bot. Sources: `docs/design-direction.md`, `frontend/src/app/globals.css`, `frontend/src/app/layout.tsx`,
`frontend/public/brand/`, `company/playbooks/marketing-guardrails.md`, `company/legal/claims-audit.md`.

## 1. What the brand is for (one line)
Rohini AI helps a person, or a clinic, get ready for a doctor's visit: records understood, questions written down.
We prepare. The doctor decides.

## 2. Voice
Calm, plain, honest, slightly warm. Like a careful clinic letter, not an ad.

| Do | Do not |
| --- | --- |
| Short sentences. One idea per post. | Hype words: "revolutionary", "game-changing", "instant", "smart health". |
| Say what we are not, early ("not a doctor", "test version"). | Say or imply the product knows, checks, confirms, or decides anything medical. |
| Admit what is unfinished or unmeasured. | Any number we did not measure: users, accuracy, time saved, clinics, "trusted by". |
| Hindi and English that say the same thing. | Different promises in the two languages. |
| Talk about the problem first, product second. | Health tips, symptom talk, "ask us about your report". |
| Build in public: what we did, what we got wrong. | Testimonials, before/after stories, doctor names, photos, logos, quotes, endorsements. |
| Use "preparation", "your own records", "questions to ask", "your doctor decides". | Doctor-like labels for the software ("AI doctor", "AI Interim Doctor"), "second opinion" as something we give. |

Words allowed only in these forms: "doctor" appears in the not-a-doctor disclaimer, "your doctor decides", "questions for your
doctor", and when describing a visit or real doctors as a third party (never as endorsers). The words diagnose, treat,
prescribe, cure, "safe", "accurate", "validated", "trusted", "faster", "better outcomes" are not used at all in our own copy.
If an outside post says one of them about us, do not repeat or amplify it.

## 3. Tone by channel
* **Instagram (@ai.rohinicorp):** visual, one idea per card, short caption, Hindi and English in the same caption (English first, Hindi below). Low volume.
* **X (@therohiniai):** build-in-public log. Plain, 1 to 3 sentences. English post, Hindi in a reply or in the same post if it fits; the pair must say the same thing.
* **LinkedIn (company page, founder-led):** first person from the founder, a bit longer, aimed at clinic owners and health-tech people. English paragraph then Hindi paragraph.

## 4. Mandatory lines (copy exactly, do not paraphrase)
* **Disclaimer EN:** "Rohini AI is a preparation tool, not a doctor. Your doctor decides. Test version: sample data only."
* **Disclaimer HI:** "Rohini AI तैयारी का साधन है, डॉक्टर नहीं। फ़ैसला आपके डॉक्टर का होता है। यह परीक्षण संस्करण है: केवल नमूना डेटा।"
* Required on every post that touches records, reports, visits or the patient side. Clinic-tool and pure process posts still carry the short form "Test version: sample data only. / परीक्षण संस्करण: केवल नमूना डेटा।"
* Counsel has not yet confirmed the final disclaimer wording (`claims-audit.md` item 7). Treat this text as draft; when counsel gives wording, replace it everywhere in one pass.

## 5. Colours (from `globals.css`, light theme)
| Role | Hex | Use on social |
| --- | --- | --- |
| Canvas (paper) | `#f6f8f7` | Main background |
| Card | `#ffffff` | Inner panels, mock screens |
| Sidebar tint | `#eaf0ee` | Secondary panels, quiet bands |
| Ink | `#0e2523` | Headlines and body text |
| Muted text | `#5b6866` | Captions on cards (large text only) |
| Border | `#d9e0de` | Thin rules |
| Brand teal | `#0e7c74` | Accent, links, one highlight per card |
| Logo amber (dot) | `#e39a1c` | Only the logo dot and, rarely, one small marker |
| Info blue | `#2a559f` | Optional small tags |

Dark variant (for story backgrounds, optional): canvas `#0b1a19`, card `#132b2a`, text `#f4f7f6`, accent `#2ec4b6`, amber `#f2b84b`.

Rules: colour is meaning, not decoration. No gradients, no glass, no stock-photo blur. Do not use red or green for anything
(design direction: nothing should read as "right" or "wrong"; red belongs only to the in-app emergency screen and is never used in
marketing). The in-app semantic colours (slate blue "from your records", violet "AI interpretation", amber "uncertain", plum
"perspectives differ") may appear on a mock screen only when the tag text is visible next to the colour; never colour alone.
Check text contrast before export; do not put muted text on the teal.

## 6. Typography (as built, `layout.tsx`)
* **Instrument Sans** (400/500/600): body and most headings.
* **Newsreader 400** (serif): greetings and report-style titles only, one per card at most.
* **Baloo 2** (600/700/800): wordmark and brand moments only.
* **Noto Sans Devanagari**: all Hindi text. Never mix a Latin display face over Devanagari.
* Note: `docs/design-direction.md` names Fraunces and Geist; the built app uses the fonts above. Use the built app's fonts. (Question for founder: update the design doc?)
* Sizes for cards: headline large, one line of support, nothing smaller than the caption size that stays readable on a phone. Hindi runs longer; leave room.

## 7. Logo usage
Files: `frontend/public/brand/rohini-logo-light.svg` (for light backgrounds), `rohini-logo-dark.svg` (for dark backgrounds),
app icons `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`. Logo colours: line `#0e2523`, dot `#e39a1c`, "AI" `#0e7c74`
(dark theme: `#f4f7f6`, `#f2b84b`, `#2ec4b6`).
* Use the supplied files only. Do not redraw, recolour, stretch, rotate, outline, add effects, or put it on a busy photo.
* Keep clear space around it of at least the height of the dot (designer to confirm); on cards, bottom-left, small.
* Profile picture: the app icon (`icon-512.png`) cropped to a circle by the platform; use the same image on all three channels. Set once, do not change during the first 30 days.
* Do not use a doctor, stethoscope-and-AI-brain, DNA, heart-with-pulse-line, or robot-in-a-white-coat image. These signal "AI doctor".
* Trademark: a search for "Rohini AI" is still open (founder queue item 13). Do not add (TM) or (R).

## 8. Imagery rules
* Allowed: typographic cards, paper-style mock documents, screens of the app with sample data and a visible "SAMPLE DATA" strip, simple line icons (calendar, document, bell, question mark), hand-drawn style diagrams.
* Mock records must be obviously fictional: names like "Sample Patient", placeholder dates, no real lab or hospital letterhead, no real phone numbers.
* Release builds block screenshots (FLAG_SECURE). Use a debug build, the web build, or mock screens (`frontend/src/mocks/`); check the screen shows only synthetic data before export.
* Not allowed: any photo of a doctor, patient, clinic staff or clinic building; stock "doctor with tablet" images; any real report; any Play Store badge or link until counsel clears the listing; any third-party logo (hospital, association, Google, Meta) that could suggest endorsement.
* Alt text on every image, in the post language.

## 9. Do and do not (summary card for anyone drafting)
Do: lead with the problem; say "test version, sample data only"; keep Hindi and English identical in meaning; point to nothing we cannot show; log every material change.
Do not: name or hint at any doctor, clinic or hospital as a user or supporter; state a number; give health advice; promise WhatsApp or SMS reminders (not built; push notice only); mention prices (clinic price not confirmed); mention the 30-day trial or pilot terms publicly (not approved); link the Play listing; buy followers, use pods, automation, or follow/unfollow tactics.

## 10. Features we may describe (checked against the repo, 2026-11-23)
Exist, in the test version: a patient report with plain-language summary and a list of questions to ask; clinic "Today" list of confirmed appointments with Came / Did not come; clinic-set open hours and request limits; one push notice the evening before ("You have an appointment tomorrow", no names or health details); sending a case to a clinic inside the app; Hindi and English; clinic QR sign generated in the app (`clinic-qr.tsx`).
Do not describe as existing: WhatsApp or SMS reminders (design only, `product-direction.md` order of work step 3), ABHA/ABDM, "Doctor check" or any doctor review inside the product, voice notes, payments for clinics, any accuracy or speed claim. Do not use the "51 specialists" figure until counsel decides (`claims-audit.md` item 1).
