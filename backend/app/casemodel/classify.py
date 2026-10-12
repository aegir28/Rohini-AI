"""Stage 2, plain code: what kind of document is this? Used when the upload does not say, and measured by the eval.

Deterministic keyword scoring over the first page. A document that scores nothing is "other": it is never forced into
a type. An image with no readable text stays "image" (the vision stage handles it)."""

import re

_SCORES: dict[str, tuple[re.Pattern[str], ...]] = {
    "lab": (
        re.compile(
            r"\(ref\b|reference (?:range|interval)|\bg/dl\b|\bmg/dl\b|\bmmol/l\b|\bmiu/l\b|\bng/ml\b", re.I
        ),
        re.compile(
            r"\b(?:blood count|panel|profile|hba1c|urine report|electrolytes|collection date)\b", re.I
        ),
    ),
    "imaging_report": (
        re.compile(
            r"\b(?:radiology report|radiograph|x-?ray report|mri report|ct report|ultrasound report|photograph (?:report|reviewed))\b",
            re.I,
        ),
        re.compile(r"\bfindings?\s*:|\bimpression\s*:|\bviews?\b", re.I),
    ),
    "prescription": (
        re.compile(
            r"\b(?:prescription|\brx\b|tab(?:let)?s?\.?|cap(?:sule)?s?\.?|syp\.?|syrup|medicine \d)\b", re.I
        ),
        re.compile(
            r"\b(?:once|twice|thrice) daily\b|\b(?:od|bd|tds|qid|hs)\b|\d+\s?(?:mg|mcg)\b|\b[0-3]-[0-3]-[0-3]\b",
            re.I,
        ),
    ),
    "discharge": (
        re.compile(r"\bdischarge summary\b|\bdate of (?:admission|discharge)\b|\badmitted on\b", re.I),
        re.compile(r"\bcourse in hospital\b|\bdischarge (?:advice|medication)\b", re.I),
    ),
    "note": (
        re.compile(r"\b(?:consultation|clinic note|follow-?up|visit|case history|history)\b", re.I),
        re.compile(r"\bplan\s*:|\bexamination\s*:|\bpresenting\b", re.I),
    ),
}
_ORDER = ("prescription", "discharge", "lab", "imaging_report", "note")  # ties go to the more specific type


def classify(text: str, declared: str | None = None) -> str:
    """The document kind. A declared kind other than 'other'/'unknown' is kept as the uploader gave it."""
    body = text.strip()
    scores = {k: sum(1 for p in _SCORES[k] if p.search(body)) for k in _ORDER} if body else {}
    if declared and declared not in ("other", "unknown", ""):
        # What the document SAYS beats what the uploader said: a prescription uploaded as "imaging" is a prescription.
        if (
            declared in ("imaging_report", "other", "note")
            and scores.get("prescription", 0) >= 2
            and scores["prescription"] > scores.get(declared, 0)
        ):
            return "prescription"
        return declared
    if not body:
        return "image"
    best, best_score = "other", 0
    for kind in _ORDER:
        if scores[kind] > best_score:
            best, best_score = kind, scores[kind]
    return best if best_score else "other"
