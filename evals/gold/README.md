# Gold set

Synthetic cases for measuring what Agent Jenny shows. **Not medical accuracy**: the cases are made up, the extraction is a
scripted stand-in for the model, and no clinician has reviewed the ground truth. They measure the pipeline's own
correctness and catch regressions.

```
evals/gold/
  generate.py            writes cases/<ID>/input.json and expected.json (deterministic; run from the repo root)
  cases/<ID>/input.json  documents as text, the person's own words, the facts a good extraction returns
  cases/<ID>/expected.json
                         every lab value, unit, printed range and status; every medicine with dose, frequency, duration,
                         course end and purpose; symptoms with the source wording; timeline facts; case type;
                         acceptable possible conditions; forbidden outputs; acceptable question words; noise planted
```

Run: `backend/.venv/bin/python backend/scripts/gold_eval.py --fail-list` (add `--gate` for the release gate, `--out f.json`).
Report: `backend/.venv/bin/python backend/scripts/accuracy_report.py` writes `docs/accuracy.md`.

To grow it to 200+: add a scenario to `build()` in `generate.py` (a new layout, medicine, shorthand or kind of case) and
regenerate. A mistake found in a real report becomes a regression case first (`evals/regressions`), then a gold scenario.
