# Eka baseline benchmark (parrotlet-v-2.5-pro): status and facts

Date checked: 2026-11-26. Owner: engineering bot. Status: **harness built and self-tested; the model was NOT downloaded
or run** (it does not fit the "under about 5 GB, runs without a GPU" rule). No result against Eka's model exists yet.

Note: `company/strategy/competitor-workflow-data.md`, cited in the brief, is not on `develop` in this checkout, so the
model facts below come only from the Hugging Face model card and API read on the date above.

## Model facts (from the model card and the Hugging Face API)

| Item | Value |
| --- | --- |
| URL | https://huggingface.co/ekacare/parrotlet-v-2.5-pro |
| Licence | **Apache-2.0** (card front matter `license: apache-2.0`; API `cardData.license: apache-2.0`). The card says the base model, `google/gemma-4-E2B-it`, is also Apache-2.0, and points to Google's Prohibited Use Policy for the Gemma 4 family, which we should read before any commercial use |
| What it is | Fine-tune of Gemma 4 E2B (~2B effective parameters), architecture `Gemma4ForConditionalGeneration`; image plus a tag (`<prescription>`, `<invoice>`, `<lab_report>`, `<discharge_summary>`, `<pii>`) returns structured JSON; language: English only |
| Size | One `model.safetensors` of 11,014,161,470 bytes (about 11.0 GB, bf16). Repo total reported by the API: 32.1 GB `usedStorage` (includes history, not the download) |
| Hardware (card) | ~11 GB download, ~10.7 GiB peak VRAM in bf16. `transformers>=5.14` (below 5.6 lacks the architecture, 5.5.0 loads with re-initialised layers) |
| Revision seen | `6e17f083f761e04fb3ec165285cac4f42eb2025a` (last modified 2026-08-11); the runner pins it |
| Eka's own evidence | Internal held-out set (1,147 pages, five document types, LLM rubric judge). Not independent, not our documents, not our metrics. Card itself says it is not benchmarked on out-of-distribution layouts, other languages or non-Indian formats, and that it is a parsing model, not a clinical tool |
| Not used | BODHI (CC BY-NC) and Lo-INcly (AGPL): not touched, as instructed |

## Why it was not run here

* Download is about 11 GB: over the 5 GB rule.
* 4 CPU cores, 15 GB RAM, no GPU in this environment. A ~2B-parameter bf16 vision-language model needs about 11 GB of
  memory for weights alone and CPU generation would be impractically slow for a sample of documents. Disk would have
  allowed it (54 GB free); memory and the stated rule do not.
* So the deliverable is the harness plus the requirements, as the brief specified for this case.

## What was built (`evals/baselines/eka_parrotlet/`)

* `run_parrotlet.py`: renders our synthetic gold documents (text pages in `evals/gold/cases/*/input.json`) to clean PNGs
  in a scratch directory and runs the model with the tag. `--dry-run` renders only (run here, works). Refuses an
  output directory inside the repo. Safetensors only, no `trust_remote_code`, revision pinned.
* `score.py`: field-by-field precision/recall with n, plus a plain failure list, using the same matching rules as
  `backend/app/casemodel/goldscore.py` (value within 0.6 %, unit and name normalised, dose string without spaces,
  frequency per day, duration days). `--selftest` proves the scorer on fabricated outputs (not model output).
* `README.md`, `requirements.txt` (dev-only, not in `pyproject.toml`).

Fields scored: lab name, value, unit; medicine name, dose, frequency, duration; document date (recall only). Not scored:
lab status, medicine purpose, course end, symptoms, case type, questions (a pure extractor does not produce them).

## Our own reader: context only, and what it is NOT

`backend/scripts/gold_eval.py` was run offline here on the 312 synthetic gold cases (no model, no network):
shown-fact accuracy 1.0, completeness 1.0, 0 hallucinations, 12 of 12 regression cases. **This is a regression floor,
not accuracy.** The extraction in that eval is a scripted stand-in for the model and the expected values come from the
same generator that printed the text, so a perfect score is expected and says nothing about how a live model, or our
live reader, reads a real photo. It must not be set beside any Parrotlet number as a head-to-head. There is no winner.

## Honest limits of any future Parrotlet number

* Inputs are **clean renderings of typed synthetic text**; the gold set has no photographed, skewed, handwritten or
  Hindi documents (the repo has two small OCR PNG fixtures, not used here). Real phone photos will be harder.
* English only for the model; our product is bilingual.
* n is small by design (default sample of 20 cases, about 30 pages; 53 lab rows, 44 medicines). Report n with every
  figure; do not quote a percentage without it.
* The ground truth is engineer-written, not clinician-reviewed. Never call any score medical accuracy.
* The JSON key names of the prescription output are not documented on the card; the extractor accepts several spellings
  and the first live run must check `unparsed_pages` and the raw output before any number is read.
* Brand-name handling: gold prescriptions use Indian brands (Crocin, Azee). Matching accepts brand or generic.

## What needs a live run

A GPU machine with at least 12 GB VRAM (one-off rental or the founder's own; spending is a founder decision and goes to
`founder-queue.md`), 12+ GB of disk for the weights, and the steps in the README. No paid API and no model key is needed;
the model is open weights. Our own live reader with a real model key was not run (no key, and paid calls are out of scope).

## Risks

* Licence: Apache-2.0 allows the use, but any use of Eka's name or numbers in marketing is a claims question for the
  founder; we hold no measured result and must not imply one.
* Supply chain: weights are untrusted downloads. The runner uses safetensors, pins the revision and does not enable
  remote code; run it in a throwaway environment with the weights outside the repo.
* Using their outputs for product decisions risks tuning to clean synthetic text.
