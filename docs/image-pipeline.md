# Image and document reading pipeline

What Agent Jenny does with an uploaded photo, scan or PDF, what was added on 14 Oct 2026, and what is honestly not
there yet.

## Audit: what already existed

| Step | Where | Status |
|---|---|---|
| Upload checks: real file type from the bytes, size limit, damaged files refused | `app/docintel/validate.py` | existing |
| HEIC/HEIF converted to JPEG before a model call (location and device data dropped) | `app/ai/image_convert.py` | existing |
| Text PDFs read from their text layer; scanned pages through OCR when an engine is installed | `app/docintel/extract.py`, `ocr.py` | existing |
| Photo quality check: blur, darkness, tilt, glare, cut-off edges | `app/casemodel/imagequality.py` | existing |
| Vision-model reading of each image into a strict schema (type, observations, prescription lines, transcript), with confidence floors and "UNREADABLE" never guessed | `app/orchestration/image_evidence.py` | existing |
| Safety filters: no diagnosis, no advice, no identifying details in observations | `image_evidence.py` | existing |
| Image findings given to all 51 specialists and the Interim Doctor, cited by `IMG-00n` | `service.py` (image addendum) | existing |
| Photo vs. what the person wrote: contradictions shown, never resolved by guessing | `image_crosscheck.py` | existing |

## Gaps found (live case AC-HMYX, 14 Oct)

1. A poor photo was **refused without any attempt to repair it**.
2. Photos were sent to the model **as uploaded** (a 2.4 MB PNG), which made reading slow.
3. When reading **ran out of time**, the photo was recorded as "unreadable", so the person was told the
   photo was unclear and asked for a clearer copy, which was not true.

## Added

1. **Automatic repair** (`app/docintel/imagerepair.py`, Pillow only, no new dependency):
   camera orientation → size (big photos down to 2200 px, tiny scans up to 2×) → deskew (±12°, half-degree
   search) → lighten (gamma) and contrast stretch → denoise (median) → sharpen (unsharp mask).
   The original upload is never changed. A repair only makes existing marks clearer; it never adds writing.
2. The **repaired copy is what is judged and read**. A photo is refused only if it is *still* unreadable after
   repair, with the message "We cleaned up this photo automatically, but it is still too unclear…".
   A clean photo is not re-saved (the original is sent).
3. Every repair is stored for the admin view as artifact `image_repair` (codes and numbers only).
4. A photo that **runs out of time** is now recorded as `read_failed` ("reading failed, add it again"),
   never as "unclear". Image budget raised from 80 s to 150 s (document stage 100 s → 180 s).
5. Switch: `ADVISORAI_IMAGE_REPAIR=false` turns repair off (photos are read exactly as uploaded).

Tests: `tests/unit/test_image_repair.py` (tilt both ways, dark, blur, huge, tiny, EXIF rotation, blank page gets no
marks, original untouched, repairable photo read, still-bad photo refused), plus the timeout assertion in
`test_image_reports.py`.

## Not done, and why (no claims beyond what is built)

| Requested | Decision |
|---|---|
| PaddleOCR / EasyOCR / handwriting models | Not added. They need roughly 1–2 GB RAM and their model weights; the Render free instance has 512 MB. Tesseract is supported by the existing OCR interface when the binary is installed. Revisit on a paid instance, measured on the gold set. |
| YOLO, SAM, CLIP, ViT, MONAI models | Not added. None is validated for Agent Jenny's tasks; they need a GPU or large RAM; several have licences that need checking for commercial use. General models must not be presented as diagnostic. |
| DICOM / CT / MRI series | Not supported yet. Needs `pydicom`, de-identification of DICOM headers, and series handling. A sensible next step. |
| Region-level evidence (boxes on the image) | Partly: the existing `marks` field records regions the model points to. No detector was added. |
| Measured OCR accuracy (CER/WER), sensitivity, specificity | Not measured: there is no governed, labelled image set yet. The synthetic tests check behaviour, not real-world accuracy. |

## Recommended next steps

1. Collect 30–50 de-identified, consented prescription and lab-report photos with hand-checked expected values;
   measure per-field accuracy before and after repair.
2. On a paid instance, add Tesseract (`tesseract-ocr` + `hin` language) as a second, independent read for printed
   reports, and compare it field by field with the vision read (the "read twice" rule).
3. Add DICOM support with header de-identification.
