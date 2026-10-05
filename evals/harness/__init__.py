"""Deterministic evaluation harness for the offline, synthetic pipeline.

WHAT IT MEASURES: properties the pipeline guarantees regardless of which model answers (every statement traces to a
page, an unsupported claim is removed, uncertainty and contradiction survive to the specialists, output passes the
safety lint, the report meets its reading level, the questions cover what is uncertain, missing, disputed or about
a medicine). It runs the REAL stages with the scripted offline provider; no model is called.

WHAT IT DOES NOT MEASURE: clinical correctness, model quality, or whether a specialist reasons well. Its cases are
synthetic and authored by an engineer, not clinician-reviewed, so nothing it prints is `benchmarked`,
`clinically_reviewed` or clinical validation. It defines the metrics and the result structure that a future
clinician review (and a real-provider run) will fill in.
"""
