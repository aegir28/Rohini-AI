# 9. Medical File & Modality Support Matrix

Basis: code and tests in this repository on 2026-10-10 (synthetic and scripted-model tests only). **No modality is
`SUPPORTED_AND_VALIDATED`**: that status needs qualified-clinician evaluation on authorised data, which has not been
done. "Upload succeeds" and "a model can describe the image" are not validation.

Upload path: allowed types are PDF, JPEG, PNG, WebP, HEIC, HEIF, identified from the file's first bytes (not the
declared type), with size, page and image-side limits. Anything else is refused with a fixed message
(`tests/unit/test_unsupported_modalities.py`).

| File / modality | Status | What actually happens | Not covered / required before real use |
|---|---|---|---|
| PDF with a text layer | LIMITED_SUPPORT | Text read; each fact needs a verbatim quote on its page or it is dropped and counted; document state `ready` / `partially_read` | accuracy on real layouts; multi-column and table edge cases |
| Scanned PDF | LIMITED_SUPPORT | Pages without text go to OCR (local Tesseract when installed). Low confidence or empty → `needs_attention`; engine crash → `failed`; mixed → `partially_read` | OCR accuracy on real scans; languages beyond English |
| Laboratory reports | LIMITED_SUPPORT | Value, unit, date and flag kept only when quoted on the page; trend chart only from extracted values | reference-range variants; unit conversion is deliberately never done |
| Printed prescriptions | LIMITED_SUPPORT | Medicine, dose, frequency kept only if quoted; a legible dose with an unreadable name is never turned into a medicine; unread prescriptions produce "could not be read" and a request for a clearer copy or clinician confirmation | real-world print variety; brand/generic mapping is not attempted |
| Handwritten prescriptions | UPLOAD_ONLY_NOT_CLINICALLY_VALIDATED | Image is stored and read by the vision/OCR path; no handwriting accuracy has been measured | clinician-graded handwriting evaluation; must always ask for confirmation |
| Discharge summaries, clinician notes | LIMITED_SUPPORT | Same text path as PDFs; conflicting statements are kept side by side, never resolved | long free-text and abbreviations are not validated |
| Ultrasound **reports** (text) | LIMITED_SUPPORT | Findings, measurements and impression extracted with quotes; impression stays "may be compatible with" (tested on a synthetic report) | only one synthetic report type tested |
| Ultrasound **images** | UPLOAD_ONLY_NOT_CLINICALLY_VALIDATED | Vision model writes cautious "appears to show" observations; no diagnosis, no measurement; insufficient quality keeps no observation | no modality validation; a radiologist/sonographer must review |
| X-ray images | UPLOAD_ONLY_NOT_CLINICALLY_VALIDATED | As above (photo or exported image only) | no validation; not a radiology read |
| CT / MRI **images** (JPEG/PNG exports) | UPLOAD_ONLY_NOT_CLINICALLY_VALIDATED | As above; a single exported image cannot represent a study | no validation; series context absent |
| DICOM files, multi-frame studies, image series | NOT_YET_SUPPORTED | Refused at upload with a fixed message. Nothing is silently flattened | DICOM parsing, de-identification of headers, series handling, viewer |
| TIFF, GIF, archives, other formats | NOT_YET_SUPPORTED | Refused at upload | — |
| ECG as an image/PDF | UPLOAD_ONLY_NOT_CLINICALLY_VALIDATED (printed report text: LIMITED_SUPPORT) | Printed interpretation text can be extracted; the waveform is not interpreted | waveform analysis is NOT_YET_SUPPORTED |
| Injury / wound / skin photographs | UPLOAD_ONLY_NOT_CLINICALLY_VALIDATED | Appearance observations only; no size (a photo has no scale), no diagnosis | dermatology/surgical review; skin-tone coverage not evaluated |
| Several documents, incomplete or contradictory | LIMITED_SUPPORT | Conflicts preserved with sources; missing items named; unread documents counted and shown by state | clinician-graded evaluation of real conflicts |

Rules that apply to every row: never guess unreadable medicine details, findings, anatomy, dates or measurements;
every AI observation is labelled AI output; a qualified clinician must review before any clinical use.
