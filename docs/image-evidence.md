# Medical images as evidence

AdvisorAI prepares a person for a conversation with a doctor. A photograph or scan is **evidence the pipeline can
read**, not an attachment and not a diagnosis. This page describes how an uploaded image becomes evidence, how all 51
specialists see it, and what keeps it from becoming a claim it cannot support.

The model is the existing Gemini model (registry `gemini`, the same id as every other task). No provider or model was
added or changed: `image_analysis` is one more task routed to the same model.

## Supported formats

| Type | Accepted | How it is checked |
| --- | --- | --- |
| JPEG, PNG | yes | real type from the first bytes; PNG header/trailer, JPEG end marker |
| WEBP | yes | `RIFF…WEBP` header and a size that fits the file |
| HEIC, HEIF | yes | `ftyp` brand (`heic/heix/hevc/hevx` or `mif1/msf1/heim/heis`) and box size |
| PDF | yes (as before) | page count, encryption |
| anything else | no | refused with a plain note, never stored |

HEIC and HEIF are **not decoded on our servers**: the bytes go to Gemini as they are. The server checks the container
header only, so a damaged file is refused early with a plain note ("It may be damaged. Please upload another copy").
This was tested with fictional files and a scripted model; it has **not** been run against the live Gemini API.

Limits are unchanged: 20 MB per file, up to 30 documents per case, a few files at a time in the browser. The browser
sends the type it knows; where a browser leaves it empty (common for HEIC) the file extension fills it in.

## The flow

```
upload ──► document_text stage ──► image read by Gemini (one call per image, concurrent, one time budget)
              │                         │
              │                         ▼
              │              ImageAnalysisOutput (model)  ──► deterministic checks ──► ImageEvidence (artifact `image_evidence`)
              │                                                                          │
              ▼                                                                          ▼
   an "observation page" (one line per observation) ◄────────────────────── observations quoted line by line
              │
              ▼
   verified facts (category `imaging_finding`; no second model call) ──► case.v1 investigations.imaging
              │
              ▼
   ALL 51 specialists (each sees the image facts + an image addendum) ──► verification ──► cross-review ──► synthesis
              │
              ▼
   journey analysis (image entries, text-vs-image cross-check, questions) ──► quality gate ──► report.v2 ──► PDF
```

* **One record per image**, `image_evidence.v1`: `image_id` (`IMG-001`, in upload order), `doc_id`, `mime_type`, `status`
  (`ok` or `failed` with a fixed `reason_code`), `image_type` (wound, skin, xray, ct, mri, ultrasound, dental_oral,
  eye, pathology_image, report_photo, other_medical, unknown), `classification_confidence`, `quality`
  (`adequate` / `limited` / `insufficient` plus what limits it), `observations[]` (each `kind: observation`, with a
  confidence), `limitations[]`, `dropped` (counts of refused sentences, by code) and `created_at`.
* **Observation first.** An observation says what appears to be visible. The checks refuse, and count by code, a
  sentence that states a diagnosis, gives a measurement (a photograph has no scale), sounds certain, gives advice,
  carries an identifying detail, is not phrased as an appearance, or is too long to be quoted.
* **Quality first.** An `insufficient` image keeps **no** observation; the record says "The image quality is
  insufficient for reliable assessment."
* **Unsure type = `unknown`.** The type is never guessed.
* **A photograph of a report** may carry a transcription; it goes through the normal fact extraction, labelled as an
  automated reading that may contain mistakes.

## All 51 specialists

Every case, with or without an image, goes to all 51 specialists (`specialists.plan: all_enabled`, unchanged). Image
observations are ordinary facts of the case, so every specialist receives them; relevance decides depth, not whether a
specialist runs. A case that has an image adds `prompts/image_addendum_v1.md` to every specialist prompt: read
observations as appearances, never turn one into a diagnosis, keep the sources apart (the person's words, a document,
an image, your inference), report a difference between the person's words and an image as a contradiction and never
call the person wrong, apply the image's limitation lines to everything said about it. A case with no image gets
exactly the prompt it always had.

A specialist with nothing to add about an image returns the existing valid "no material concern for this
perspective" answer; it is never made to invent a concern. A specialist that cannot complete is named in the report.
No specialist sees another's output (independence is unchanged); disagreement is kept, never resolved.

## Evidence kinds

The report keeps these apart (`meta.source_type`, the wording and the section):

| Kind | Where it comes from | Example |
| --- | --- | --- |
| patient-reported | the person's own description | "You describe: wound looks worse." |
| document-derived | an uploaded document, quoted from its page | "Metformin 500 mg twice daily" |
| image-observed | an image, quoted from its observation page | "IMG-001 (wound photograph): … appears to show redness …" |
| specialist inference | a specialist's finding, with the ids it cites | "Dermatology: … a clinician should assess …" |
| possible concern / missing / unknown | prioritised issues, missing items, "cannot be determined" | |

An image observation is never shown as a document fact, a test or a medicine; a specialist's reading is never a
patient fact.

## Cross-checking text and image

`image_crosscheck.py` (rule-based, no model) sets what the person wrote against what an image appears to show:

* a **contradiction**: the description says a sign is absent ("There is no discharge") while an observation appears
  to show it. The report says both, says the image alone cannot establish what it is, asks a clinician to look, and
  never says the person is wrong. It is a high-priority issue and a question for the current doctor.
* a **reinforcement**: the description says it is getting worse and an observation appears to show a fitting sign
  (redness, swelling, discharge, …). Two sources pointing the same way is a reason to show the doctor, not a finding.

Contradictions between specialists, and between records, are kept as before (cross-review and the records section).

## Quality gate

`quality_gate.py` runs on the finished report. It **fixes** what it can safely fix (removes a sentence about an image
that asserts a diagnosis or certainty; drops a duplicated specialist point) and **marks the report `needs_review`**
with a fixed code for what it cannot: `image_finding_lost`, `image_limits_missing`, `important_finding_lost`,
`question_not_specific`, `false_reassurance`. It never rewrites a claim into a stronger one and never publishes a
report with an open finding as a clean final report. Upstream, the claim verifier, the traceability gate and the output
lint still apply to everything.

## Failures

A corrupt, unsupported or oversized file is refused at upload. If reading an image fails (model unreachable, refusal,
invalid answer, out of time) the image is recorded as `failed` with a fixed code and the report says so ("Image
analysis could not be completed for IMG-001. Specialist review continued using the other available case
information."); the 51 specialists still run on everything else. Images are read concurrently inside one budget
(`timeouts.image_analysis_seconds`, 120 s); an image still unread then is recorded as not analysed.

## Privacy and security

* An image is sent **only** to the Gemini adapter, only while the deployment is `synthetic_only`. In `real_data` mode
  the gateway refuses (`images_need_synthetic_data`): pixels cannot be de-identified (a name or record number can be
  burned into a photo). Gemini remains synthetic-only (`registry/models.yaml`); this is unchanged.
* Image bytes are never logged, never part of a repr, never stored by the gateway or the usage ledger, and never in an
  artifact: only the structured record (ids, types, observation sentences, codes) is stored. Tests assert it.
* No public image URL is made; uploads stay in the private bucket and are read by the backend only.
* Instructions written inside an image are ignored (the prompt says so, and the checks only trust structure).

Migration `20261015000001_image_mime_types.sql` widens the documents table and the private bucket to the same six
types. Apply it before enabling the new formats; until then WEBP/HEIC/HEIF uploads are refused by storage.

## Testing

* `tests/unit/test_image_evidence.py`: upload checks per format, damaged files, observation validation (each refusal
  code), cross-check, the Gemini request shape, privacy (real-data refusal, no bytes in ledger or logs).
* `tests/unit/test_image_reports.py`: ten fictional end-to-end cases through the whole pipeline, offline: wound,
  skin, X-ray, text + document + image, several images and formats, poor quality, vision failure, a description that
  differs from the photo, medicines + symptoms + photo, almost no information; plus a time-budget case and a
  text-only non-regression case. Each asserts all 51 specialists ran, traceability, safety, readability, the PDF, and
  that no image data is stored or logged.
* `frontend/src/__tests__/ui/upload-validation.test.ts`: what the picker accepts and the friendly messages.

## What is not measured yet

No accuracy figure is claimed. The architecture keeps what is needed to measure later: per-image records with
observation confidence, drop counts per code, specialist outcomes, the quality-gate codes and the trace from every
report statement to its source. Useful measures once a reviewed set exists: image-observation accuracy, finding
precision and recall, unsupported-claim and hallucination rate, false reassurance, uncertainty calibration, critical
error rate, specialist agreement, and question usefulness. Live-model behaviour (including HEIC/HEIF through Gemini)
has not been validated.
