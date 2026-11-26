# On-device redaction: feasibility spike

Status: spike only. Branch `claude/redaction-spike`. Nothing merged, deployed or wired into the app. Synthetic data only.
Author: engineering bot. Date: 2026-11-26. Every figure marked "estimate" is unmeasured and must not leave the company.

Question: can we remove names and other direct identifiers from a person's record on their phone, before anything goes to our
backend or to an AI provider, and can we then say so truthfully?

Short answer: partly. Identifiers with a fixed shape (phones, 12/14-digit IDs, PAN, e-mail) and labelled fields can be removed on
the phone with modest effort. A name inside a photo, handwriting, or a name written in free text cannot be removed reliably by
any option here. So the truthful claim is about reducing what is sent, never about guaranteeing that nothing identifying is sent.
See sections 4 to 6.

## 0. What the repo does today (read first)

| Finding | Where |
| --- | --- |
| Removal is server-side and rule-based (regex plus labelled and titled names plus the person's known identifiers). It runs on text segments just before the model call, and the gateway refuses to send if an email, URL, ID or phone still matches. The module itself says it is "a safety net, not a guarantee". | `backend/app/safety/deidentify.py`, `backend/app/ai/gateway.py:417-424`, ADR 0011 |
| So our servers already hold the unredacted text and the original file. On-device redaction can only reduce what reaches the AI provider (and, if we choose, what we store); it cannot make our own backend blind unless we stop uploading originals. | `docs/security.md` (private bucket, signed URLs) |
| Photos go to the vision model as pixels. "Pixels cannot be scrubbed", so images are only sent while the deployment is `synthetic_only`; for real data the gateway raises `images_need_synthetic_data`. This is the real blocker for real patient photos, and server-side text removal does nothing for it. | `backend/app/ai/gateway.py:201-204`, `backend/app/orchestration/image_evidence.py:795` |
| Image uploads have no OCR at all today: `extractor="image-no-ocr"`, scanned PDFs come back with `has_text_layer=False`, `needs_ocr=True`. Tesseract is only "supported by the interface if installed" and was not added (512 MB Render instance). | `backend/app/docintel/extract.py`, `docs/image-pipeline.md` |
| The counsel brief says "images are OCR'd locally, raw files not sent". That contradicts the two rows above. Counsel must be told the correct position before relying on it. | `company/legal/lawyer-brief.md:78` vs the code |
| The public claim is already softened ("We try to remove names and contact details ... may not catch everything"), but the Play data-safety doc still says "names and contact details removed first". | `frontend/src/content/public-pages.ts:119`, `company/legal/claims-audit.md` item 15, `docs/launch/play-data-safety.md:72` |
| The app is a Capacitor WebView shell around the static frontend. Uploads are `<input type="file">` and a `capture="environment"` camera input; the manifest uses the system picker and system camera (no camera permission). Native code is three small Java classes (`MainActivity`, `PlayBilling`, `PushNotifications`), so a custom native plugin is an established pattern here. | `mobile/capacitor.config.ts`, `mobile/android/app/src/main/AndroidManifest.xml`, `frontend/src/components/case/camera-capture.tsx`, `frontend/src/lib/upload-rules.ts` |
| `company/strategy/borrow-and-differentiate.md` does not exist in the repo; I could not read it. Strategy files present: `recommendation.md` (marked a draft), `research-*.md`. | n/a |
| The QA audit's "unprovable" point is right: nothing measures how often a name survives. The only measurement in this spike is on 20 invented texts (section 3). | `company/launch/qa-report.md` |

## 1. What must be redacted, and what must not

Principle: remove what identifies the person or lets someone contact or trace them; keep what a reader needs to understand the
clinical picture. Decisions, with reasons:

| Item | Decision | Why |
| --- | --- | --- |
| Patient name (English, Devanagari, and OCR-mangled forms) | Redact | Direct identifier. Hardest item; see section 4. |
| Relative / guardian names (father, husband, S/o, W/o, C/o, informant) | Redact | Identify the patient indirectly and are common on Indian forms. |
| Doctor names | Redact by default, option to keep | They are not the patient, but together with a clinic they narrow identification; the AI does not need them. Keep is offered because a doctor's name helps the user's own view and some references ("follow-up with Dr X"). Founder/counsel to confirm the default. |
| Hospital / lab / clinic name | Keep (v1) | Low identifying power alone, useful context (which lab, reference ranges differ). Revisit with counsel; combined with a date and a small town it can narrow identity. |
| Phone numbers (+91, 0-prefix, 10 digits, spaced, landline with STD code, Devanagari digits) | Redact | Direct contact identifier. |
| E-mail, URLs, ABHA address | Redact | Direct identifier. |
| Aadhaar-like 12 digits, 16-digit virtual ID, 14-digit ABHA number, PAN, voter ID | Redact | Government identifiers; Aadhaar numbers carry legal handling duties. Reject by shape, plus by label. |
| Hospital MRN / UHID / IP-OP / lab and sample numbers, registration numbers | Redact when labelled | They link back to the hospital's record. Unlabelled numeric strings are not touched (lab values look the same). |
| Street address, PIN code | Redact address when labelled ("Address:", "पता:", "R/o"); PIN when labelled or after a place name | A bare 6-digit number is not redacted because "Platelets 150000" is a lab value. This leaves unlabelled PINs. |
| Date of birth | Redact (labelled) | Strong identifier; backend already does so. |
| Age and sex | Keep | Clinical value is high, identification value low. |
| Dates of visit, collection, discharge, prescription | Keep | Needed for the timeline and trends. A rare combination of date plus place can still identify; accepted and stated, not hidden. |
| Lab values, units, reference ranges, doses, drug names, diagnoses, vitals | Keep | The whole point of the product. |
| Photos of the person, signatures, stamps, QR codes, barcodes | Cannot be handled by text rules | Barcodes and QR on lab reports often encode the patient or sample ID. Needs an image step; out of scope for the prototype. |
| Free-text notes the person typed | Redact what the rules find, and warn | Cannot be made reliable. |

Indian-format notes: names are often in capitals on printouts; surnames can be common words; Devanagari needs Unicode-aware word
boundaries (`\b` fails) and Devanagari digits (०-९) must be treated as digits; "नाम" (name) must only act as a label at the start
of a field, as "Drug name:" and "Test name:" are not people.

## 2. Options

Scale for effort: engineer-weeks, one engineer who knows this repo; all are estimates.

| Option | What it is | Pros | Cons | Effort (estimate) | APK size (estimate, unmeasured) | Speed on a low-end phone | Licence | Offline | Accuracy risk |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A. Google ML Kit text recognition v2, bundled model, via a small custom Capacitor plugin | Native OCR returning text plus a bounding box per line/word | Runs on device, no network at inference. v2 has a separate Devanagari recogniser (besides Latin); good on printed text, and boxes allow burning black rectangles into a derived image. Fits the existing custom-plugin pattern. | Proprietary SDK (free to use, Google terms, not open source), Android-specific (an iOS app would need the iOS SDK). Handwriting is poor. Devanagari accuracy on lab-report scans is unmeasured. Adds the Google dependency to a "privacy" feature; counsel/Play data-safety to read the SDK's data handling. | 3 to 4 weeks for plugin, box mapping and the review screen | Each script model adds a few MB when bundled (estimate); measure with `bundletool` before deciding | Typically about a second or two per photo on mid-range hardware (estimate); unknown on 2 GB RAM devices, to be measured on real low-end test phones | Proprietary (Google ML Kit terms); needs legal read | Yes (bundled variant). The "unbundled" variant downloads the model through Play services and is not guaranteed offline. | Printed Latin: moderate risk. Devanagari: higher. Handwriting: not usable. |
| B. Tesseract compiled to WASM in the WebView (tesseract.js) | OCR in JavaScript inside the app | Pure web, no native code, works for the browser build as well as the app. Apache-2.0. Hindi supported with language data. | New dependency (not allowed in this spike). Slow and memory-hungry in a WebView on a low-end phone (seconds to tens of seconds per page, estimate); language data files are large; accuracy on phone photos is generally below ML Kit's (general knowledge, not measured here). Big photos would have to be downscaled. | 2 to 3 weeks | Several MB for the WASM core plus per-language data, Hindi data is large (estimate, measure) | Slowest option | Apache-2.0 | Yes, if the data files are bundled | Higher than A on skewed, low-light photos |
| C. OCR (A or B) followed by rule-based plus heuristic name detection (this spike's module) | Text rules on the OCR output, boxes of matched lines blacked out | Cheap, explainable, testable, deterministic, no model download. Every redaction can be shown to the user. | Only finds what has a label, title or known value. An OCR error in the label ("Narne:") defeats it (shown in the prototype). | 1 to 2 weeks beyond A or B (rules exist in prototype) | Negligible | Instant | Ours | Yes | Medium: high on labelled fields, poor on free text |
| D. On-device NER model (small multilingual transformer, TFLite/ONNX) | Statistical name/place detection | Can find unlabelled names. | Needs a model that handles Indian names in English and Devanagari, with a licence we can use commercially, trained or fine-tuned on data we do not have (real records are forbidden). Tens of MB, slow on low-end phones, and still false-negative-prone. Cannot be validated without real or realistic labelled data. | 8+ weeks and a labelled set | Tens of MB (estimate) | Seconds | Depends on model; unverified | Yes | Unknown until measured; do not promise |
| E. PDF text-layer redaction (pdf.js in the WebView, or native) | Read the text layer, find identifiers, then produce a NEW PDF or send only redacted text | Exact positions; no OCR error; cheap and fast for digitally-generated reports (many lab PDFs). | A black rectangle over text in a PDF does NOT remove the text underneath; the text must be removed from the content stream, or the page rasterised to an image and the boxes burned in. Rasterising loses selectable text, which is why the AI needs the redacted TEXT, not the file. New dependency (pdf.js, Apache-2.0). Scanned PDFs have no text layer and fall to the photo path. | 2 to 3 weeks | pdf.js adds a few MB (estimate) | Fine | Apache-2.0 | Yes | Low for text, but images inside the PDF (logos, stamps, scanned signature) remain |
| F. Scanned photo redaction by burning black boxes into a DERIVED image | OCR gives boxes; matched boxes are painted black in a canvas copy; the copy is exported (re-encoded, EXIF dropped) and uploaded | The only way to stop a vision model from reading a name that is in the pixels. The original stays on the phone. | Depends on A or B finding the name; a miss means the name is sent as pixels. Handwriting not found. Needs a review screen. Redacted image changes what the vision model can read (blacked-out header only, if it is accurate). | 2 to 3 weeks on top of A | Negligible | Canvas work is fast; OCR dominates | Ours | Yes | As A |
| G. Do not send photos to the AI at all; send only OCR text that was redacted | Remove the pixel path for real data | Smallest identifier surface. | Loses what the vision read provides (marks, layout, prescriptions); OCR text of a phone photo is worse than the vision read. | 1 week to switch off | None | n/a | n/a | n/a | Product quality drops |

Not recommended in any form: server-side-only redaction as the answer to "on device". It is what exists and it cannot be proved.

## 3. Prototype (green: code on a branch, pure functions, nothing imported)

Files:

* `/home/user/sevoai/.claude/worktrees/agent-a551fe8454815e592/frontend/src/lib/redaction/redact.ts` (the module; `redact`, `restore`)
* `/home/user/sevoai/.claude/worktrees/agent-a551fe8454815e592/frontend/src/lib/redaction/eval-set.ts` (20 invented texts with inline gold markup)
* `/home/user/sevoai/.claude/worktrees/agent-a551fe8454815e592/frontend/src/lib/redaction/evaluate.ts` (scoring)
* `/home/user/sevoai/.claude/worktrees/agent-a551fe8454815e592/frontend/src/__tests__/lib/redaction.test.ts` (19 tests)

No new dependencies; `package.json` untouched. Not imported by any app code and no UI. Pure TypeScript, deterministic, no network.

What it does: on already-extracted text it replaces labelled names (English and Hindi labels), titled names (Mr, Mrs, Ms, Smt, Shri,
Kumari, Master, Late, श्री, श्रीमती, सुश्री, कुमारी), relative names (father/husband/S/o and Hindi equivalents), doctor names
(`Dr`, `डॉ.`; switchable), 10-digit Indian mobiles in common formats, STD landlines, 12-digit and 16-digit IDs, 14-digit ABHA,
PAN, voter ID, e-mails, URLs, labelled record numbers (MRN, UHID, IP/OP, lab, reg, Hindi forms), labelled date of birth, labelled
addresses, and PINs (labelled, or after a place name). A name found once is also removed wherever it recurs (full string and words
of 4+ letters). Tokens are stable (`[NAME_1]`), and `restore` puts the user's own values back for their own screen from a map that
must stay on the phone. Devanagari digits are handled; offsets are preserved.

What it deliberately leaves: ages, visit dates, lab values, doses, units, hospital names, unlabelled 6-digit numbers.

### Results on the fictional set (n stated; no claim beyond it)

* n = 20 invented documents (14 English, 5 Hindi, one of the English with no identifiers), 50 identifier occurrences (gold), 51 must-keep clinical strings.
* Gold identifiers fully removed: 47 of 50 (recall 94 %, on n = 50). The 3 misses are the three cases I deliberately wrote as
  hard: an unlabelled English first name in free text ("The patient, Imran, reported ..."), a name behind an OCR-damaged label
  ("Narne: Gopal Krishna Das"), an unlabelled Hindi name ("रवि को बुखार है").
* Redactions made: 47, of which 47 touched a gold identifier (precision 100 %, on n = 47).
* Must-keep strings damaged: 0 of 51.

How to read this: the texts and the gold labels were written by the same person who wrote the rules, and the rules were adjusted
after a first run (two fixes: relative-name overlap, Devanagari record values; three more after unit tests: S/o without a colon,
phone-before-ID ranking, a date after "Visit:" mistaken for a record number). The set is far too small and too friendly to estimate
any real-world rate. The 94 % is a regression pin, not an accuracy figure; do not quote it outside this document, and do not
quote it to counsel or users as if it described real records. Real labelled data (consented, synthetic-realistic, or lawyer-approved
de-identified) is needed before any rate is stated.

Problems the tests exposed (all fixed, or documented): a "Visit:" label made the rules black out a visit date as a record number
(that is the over-redaction failure in section 4 happening to a date the product needs); "Patient: stable" is still turned into
`Patient: [NAME_1]` (documented false positive pinned by a test); a 6-digit lab value (platelets 150000) is deliberately not treated
as a PIN, which leaves some real PINs unredacted.

## 4. The hard parts, honestly

1. **Handwritten prescriptions.** Neither ML Kit nor Tesseract reads handwriting well enough to find a name; the vision model reads
   it but we cannot stop it reading the name. Handwritten photos cannot be redacted on device. Choices: block them for real data,
   or ask the person to cover the name with their thumb or tape before photographing (guidance, not control), or accept sending
   them with an explicit disclosure. I recommend "disclose and ask", never "we remove".
2. **Names inside images.** Letterheads, stamps, signatures, wristbands, QR and barcodes carry names. OCR finds some printed text; it
   does not find signatures, stamps or codes. A black box only covers what was detected.
3. **Names in free text.** "Imran reported ..." has no label. Only an NER model or the person's known names catch it; the former is
   not validated for Indian names, the latter only covers names we are told. The prototype leaks these on purpose (pinned tests).
4. **Over-redaction destroys meaning.** Seen in the spike: a visit date blacked out by a label rule. Also: names that are ordinary
   words, drug names that look like surnames, "Kumar"-type common parts (propagation skips a few, but the list is a guess), a
   family member's name appearing as history ("father had diabetes") that the clinical reading wants. Every aggressive rule costs
   clinical content; a review screen is the only safety valve.
5. **Mapping back for the user's own view.** Tokens keep the map on the phone (`restore`). The report generated from redacted text
   will say "[NAME_1]"; the app must substitute at display time, locally, and never store the map on the server. If the phone is
   lost or the app reinstalled, the map is gone. Also: tokens inside AI prose may be mangled or paraphrased and fail to map back.
6. **Family profiles.** One phone, several people (parent, child). Known identifiers must come from the selected profile, not the
   account holder; mixing them either leaves the child's name in or removes the wrong word. A child's data raises the counsel
   questions already in the brief (DPDP Sec. 9).
7. **False assurance.** The biggest risk. A green "names removed" label makes people stop checking their own photo. If the
   review screen shows what was found and what was not, the person is protected by their own eyes; if it only says "done" it
   teaches the wrong thing. The same applies to our own staff and to the Play data-safety form.
8. **We still receive the original.** Unless we change storage, our backend keeps the original file (private bucket). The honest
   scope is "less goes to the AI provider", not "we never see it". A product that never uploads the original is a different
   design (on-device encrypted vault) and a larger project.
9. **Verification.** Even a perfect module cannot be proven on real data without real data, which we are forbidden to use. Any
   promise rests on a measured synthetic or consented set, with n stated.
10. **Other:** the OCR SDK itself (data handling terms, APK bloat, iOS parity), low-end phone speed and memory (unmeasured), and
    the HEIC/EXIF path (the backend already drops metadata; a derived image must too).

## 5. What we could truthfully claim, and the wording rules

Counsel must confirm every sentence below before use (red: not published or sent by me).

Allowed only if built, tested and measured as described:

* "Before text is sent to an AI provider, the app tries to remove names, phone numbers, ID numbers and similar details. It can miss
  some, especially handwriting and names written in notes. Check your photos and cover anything you do not want shared."
* "You can see what was hidden before you send it." (only if the review screen exists)
* Data minimisation framing (DPDP Act 2023: collect and send only what is needed for the stated purpose): "We aim to send only what is
  needed to prepare your report."

Never say:

* "anonymised", "de-identified" (as an outcome), "safe", "secure by design for your data", "private", "no personal data leaves
  your phone", "names removed", "we never see your name", "HIPAA/DPDP compliant", or any percentage, unless the percentage was
  measured on a stated set and counsel has approved it.
* Never imply the AI or the product is a doctor, or that redaction makes a record safe to share in public.

Rules for wording:

1. Verbs of effort ("tries to", "aims to"), never of result.
2. Always name what it misses (handwriting, images, free-text names) in the same breath.
3. Say what is sent: text, or a copy of the photo with boxes over what was found; the original also stays in our private storage
   unless that changes.
4. The in-app label mirrors the policy line word for word; Play data-safety and the policy are updated in the same change.
5. No number on a user-facing surface until measured on a documented set; state n.
6. Until built: keep today's softened policy line, and fix `docs/launch/play-data-safety.md:72` (still "names and contact details
   removed first") and the counsel brief line about local OCR (section 0).

## 6. Recommendation

**Build narrow, in stages. Do not build the full "remove everything" promise.**

Reason: the identifier shapes and labelled fields are cheap and fast to remove on the phone and they matter (DPDP data
minimisation, and they are exactly what a breach or provider mistake would expose). Names in images and free text are not solvable
within our constraints, so the claim must stay about effort and the user must stay in the loop. The photo path is also the largest
exposure today, because images are sent as pixels and are only permitted while data is synthetic.

Smallest first version (about 3 weeks, estimate):

1. Wire the existing module behind a flag into the typed-text path (concern box, chat) and the text of digital PDFs, on the phone,
   with the profile's own name and phone as known identifiers. Show a "what we hid" review list; the person can add words or undo.
2. Keep the server-side `deidentify` and the residual check as a second layer (defence in depth, not a claim).
3. Keep the "no real data" rule and the image block for real data. No photo redaction in v1.
4. Measure: build a consented or fully invented realistic set of at least 100 documents (English and Hindi, printed layouts, noisy OCR text), score
   recall of name leaks per document, publish internal n and results.

Next stage (6 to 8 weeks total, estimate): custom Capacitor plugin around bundled ML Kit (Latin plus Devanagari), burn boxes
into a derived photo, mandatory review screen, handwriting guidance. Decide at that point, with measurements on real low-end
phones (APK delta, seconds per photo, RAM), whether to keep sending photos to the vision model at all (option G).

Cost: engineering time only (estimate 3 weeks for v1; 6 to 8 weeks to the photo path). ML Kit and pdf.js have no per-use fee. A 100-document
labelled synthetic set costs reviewer time (clinician and Hindi reader), and a counsel read of the final wording is a red-level
spend for the founder. Any dependency (pdf.js, tesseract.js, an ML Kit plugin) is a new package and needs listing and licence review
before it is added; this spike added none.

Do not build: an NER-model stage (D) until there is a labelled set to validate it, and any user-facing "anonymised" language.

## 7. Items for the founder (red, queued, not actioned)

* Approve the doctor-name default (redact) and keep-hospital-name decision, then counsel to confirm.
* Counsel: the section 5 wording; the counsel brief's "OCR'd locally" line is wrong against the code; Play data-safety line 72.
* Spend: counsel read, a labelled evaluation set, real low-end test phones.
* Whether to commission the next stage after v1 measurements.
