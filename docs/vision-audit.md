# Reading documents and photos: audit and plan

## What exists (built on, not rebuilt)
| Piece | Where | What it does |
| --- | --- | --- |
| Quality check | `casemodel/imagequality.py` | blur, darkness, tilt, cut-off edges, glare, **uneven light / shadow (new)** |
| Repair (derived copy only) | `docintel/imagerepair.py` | EXIF orientation, resize (down/up), deskew, brighten, contrast, denoise, sharpen, **shadow evening (new)** |
| Text layer / OCR | `docintel/extract.py`, `ocr.py` | PDF text first, OCR for pages without text |
| Vision model reading | `orchestration/image_evidence.py` | one structured record per image, prescription lines, observations only (no diagnosis) |
| Cross-checks | `casemodel/crosscheck.py`, `labparse.py`, `rxparse.py` | code reads the text a second time and compares field by field; disagreement is `unreadable`, never guessed |
| Fact Ledger, medicine registry | `casemodel/ledger.py`, `registry/medicines.yaml` | verified facts only; a near-match medicine name becomes a question for the doctor |

## Changed in this round
- A reading that FAILED (time, provider, bad model answer) is retried once automatically; if it still fails the document
  says "reading failed, please add it again" and is never called an unclear photo.
- A photo that is truly too dark or blurry (after repair) gets a note that names the fix (new reasons `image_dark`,
  `image_blurry`, `image_cut_off`, `image_screen` in migration `20261025000001_specific_photo_notes.sql`; if the migration
  is not applied yet the generic note is used, nothing breaks).
- Shadow across a page is evened out before reading (Pillow only).
- Tests: shadow, dark, blur, tilt, low-res, huge, corrupt, truncated, fake extension, blank page (nothing is drawn).

## Not done (gaps) and why
| Gap | Why not now |
| --- | --- |
| Perspective correction (document edge detection), CLAHE, glare reduction, deconvolution | needs OpenCV/numpy; not added because no live gold images exist here to show it improves reading. Add `opencv-python-headless` (Apache-2.0, about 50 MB) only after a before/after on real photos |
| Splitting a photo with two pages | needs the pipeline to read two images from one upload; design: split in `imagerepair`, read both, label IMG-001a/b |
| Photo-of-a-screen detection (moire) | needs a frequency analysis (numpy); the note text and reason code `image_screen` already exist |
| Reading by crops (handwriting line by line, lab tables by row), second reading of a disagreeing region (max 2) | needs live-model testing; the present double reading (model + code) already marks a disagreeing field unreadable |
| DICOM (pixel data, identifiers stripped) | needs `pydicom` (MIT); not added; DICOM files are refused as an unsupported type today |
| Cache of reads by file hash | re-analysis already reuses stored readings of the same case; a cross-case hash cache is not built |
| Measured word-error-rate / field accuracy before and after repair | needs real photographs; synthetic scores are a regression guard, not proof |

## Heavy local models (not added; free instance has 512 MB RAM)
| Model | Licence | RAM / hardware | Use | Expected gain |
| --- | --- | --- | --- | --- |
| MONAI (PyTorch) | Apache-2.0 | 2 GB+ (GPU for speed) | X-ray / CT classification | unproven without clinical validation |
| SAM / SAM 2 | Apache-2.0 | 4 GB+, GPU | region outlining on photos | helps region references only |
| YOLO (Ultralytics) | AGPL-3.0 (commercial licence needed) | 1 GB+ | finding stamps, tables, lines | better crops; licence cost |
| Tesseract (already used) | Apache-2.0 | small | OCR | baseline |

Prices are not quoted here; check each vendor's own page.

## Honest limits
Synthetic image scores are a regression guard. Real-world reading quality has not been measured (no live model run or real
photographs were available).
