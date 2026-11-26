# Eka Parrotlet baseline (harness only until someone runs it on a GPU)

Compares a public, Apache-2.0 document-extraction model (`ekacare/parrotlet-v-2.5-pro`) with OUR ground truth on OUR
fictional documents. **Synthetic data only. Not medical accuracy. Not a head-to-head with our product.** Facts about the
model: `company/engineering/eka-baseline-benchmark.md`.

Status: the model has NOT been run (about 11 GB, needs about 11 GB VRAM). Rendering and the scorer are tested.

## Read this before comparing anything

Our own eval (`backend/scripts/gold_eval.py`) uses a **scripted stand-in** for the extraction model. Its 1.0 scores are a
regression floor for our plumbing, not a measure of reading accuracy. Do not put them next to a Parrotlet figure, and
do not declare a winner. A Parrotlet figure from this harness is only: "on n clean renderings of typed synthetic text,
this model read these fields this often".

## Run

```bash
# 1. Anything with Python and Pillow: render the sample, no model
python3 run_parrotlet.py --out /scratch/eka_run1 --dry-run

# 2. On a GPU box (>= 12 GB VRAM, 12 GB disk), in a throwaway venv, scratch OUTSIDE the repo
python3 -m venv /scratch/venv && /scratch/venv/bin/pip install -r requirements.txt
HF_HOME=/scratch/hf /scratch/venv/bin/python run_parrotlet.py --out /scratch/eka_run1 --limit 20 --stride 15

# 3. Score (standard library only)
python3 -I score.py --run /scratch/eka_run1 --out /scratch/eka_run1/report.json

# Check the scorer itself (fabricated outputs, not the model)
python3 -I score.py --selftest
```

* Sample: every 15th of the 312 gold cases (deterministic), lab and prescription documents only (about 31 pages).
  Raise `--limit` and lower `--stride` for more; report n whatever you choose.
* The runner pins the model revision, loads safetensors only and does not enable `trust_remote_code`. Weights and images
  stay in the scratch directory; `--out` inside the repo is refused. Never commit weights, images or outputs.
* Scoring reads untrusted model text only as JSON; run it with `-I`.

## What is scored (same rules as `backend/app/casemodel/goldscore.py`)

Precision = correct shown / shown; recall = found present / present; n always printed.
`lab_name`, `lab_value`, `lab_unit`, `med_name`, `med_dose`, `med_frequency`, `med_duration`, `doc_date` (recall only).
A test or medicine the model returns that is not in the document counts against `lab_name` / `med_name` precision (this
includes the planted "Internal control line"). The failure list names the case and the expected versus returned value.

Not scored: lab status and ranges, medicine purpose, course end, symptoms, case type, questions. These are product
reasoning, not extraction.

## Known limits

* Clean rendering, not photographs; English only; no handwriting. Real photos will score lower.
* Ground truth is engineer-written and unreviewed by clinicians.
* The prescription JSON keys are not documented on the model card. `score.py` accepts several spellings (`ALIASES`). On the
  first live run, open `outputs.jsonl`, confirm the keys, and extend `ALIASES` before reading any number. A non-zero
  `unparsed pages` means the model output was not valid JSON.
* The gold set was written by us for our reader; Eka's model was trained on Indian records, not on this generator, which
  helps neither side in a way we can quantify.
