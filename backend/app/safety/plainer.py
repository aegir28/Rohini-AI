"""A deterministic plain-language pass: shorter sentences and everyday words, no model, no new facts.

It is the fallback when the model rewrite of a hard report sentence is unavailable or was rejected, so
a report
never has to keep a long formal sentence just because a call failed. It only does two safe things:

* splits a long sentence at a clause boundary where both halves can stand alone (`; `, `, and the ...`,
  `, but it ...`, `, which means ...`), and
* swaps a formal word for an everyday one from a short fixed list.

It never removes, adds or changes a number, a negation, a medical term, a name or a date. The caller
still runs
the faithfulness check (`_faithful_rewrite`) on the result, and keeps the original wording if it fails.
"""

import re

# A clause can stand alone when it begins with a subject-like word. A list ("takes A, and B") never does.
_SUBJECT = (
    r"(?:the|this|that|these|those|it|he|she|they|we|you|your|his|her|their|its|there|a|an|some|many|most|"
    r"no|one|each|all|both|another|doctors?|results?|tests?|reports?|records?)"
)
_SPLITS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r";\s+(?=[A-Za-z])"), ". "),
    (re.compile(rf",\s+and\s+(?={_SUBJECT}\b)", re.I), ". "),
    (re.compile(rf",\s+but\s+(?={_SUBJECT}\b)", re.I), ". But "),
    (re.compile(rf",\s+so\s+(?={_SUBJECT}\b)", re.I), ". So "),
    (re.compile(r",\s+which\s+(?=means\b|shows\b|suggests\b|can\b|may\b|is\b|was\b)", re.I), ". This "),
    (re.compile(rf",\s+while\s+(?={_SUBJECT}\b)", re.I), ". Meanwhile, "),
)
_LONG = 22  # words; a shorter sentence is left alone
_MIN_HALF = 5  # words on each side of a split

# Formal word -> everyday word. Whole words only, lower-case; case of the first letter is kept.
_WORDS: dict[str, str] = {
    "utilize": "use",
    "utilise": "use",
    "utilized": "used",
    "utilised": "used",
    "demonstrates": "shows",
    "demonstrate": "show",
    "demonstrated": "showed",
    "indicates": "shows",
    "indicated": "showed",
    "approximately": "about",
    "subsequently": "later",
    "commence": "start",
    "commenced": "started",
    "terminate": "end",
    "terminated": "ended",
    "additional": "more",
    "numerous": "many",
    "sufficient": "enough",
    "insufficient": "not enough",
    "obtain": "get",
    "obtained": "got",
    "regarding": "about",
    "prior to": "before",
    "in order to": "to",
    "due to the fact that": "because",
    "in the event that": "if",
    "a number of": "several",
    "at this time": "now",
    "currently": "now",
    "is able to": "can",
    "are able to": "can",
    "assistance": "help",
    "individual": "person",
    "individuals": "people",
    "initially": "at first",
    "therefore": "so",
    "consequently": "so",
    "furthermore": "also",
    "moreover": "also",
    "nevertheless": "still",
    "however": "but",
    "whether or not": "whether",
    "in addition": "also",
    "in conjunction with": "together with",
    "is recommended that": "should",
    "appears to be": "seems",
    "appear to be": "seem",
}
_WORD_RX = re.compile(
    r"\b(" + "|".join(sorted((re.escape(k) for k in _WORDS), key=len, reverse=True)) + r")\b", re.I
)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _swap(match: re.Match[str]) -> str:
    original = match.group(0)
    new = _WORDS[original.lower()]
    return new[:1].upper() + new[1:] if original[:1].isupper() else new


def _capitalise(sentence: str) -> str:
    return sentence[:1].upper() + sentence[1:] if sentence else sentence


def _split_long(sentence: str) -> list[str]:
    """Split one long sentence at the first boundary that leaves two real sentences; recurse on the rest."""
    if len(sentence.split()) <= _LONG:
        return [sentence]
    for rx, joiner in _SPLITS:
        for m in rx.finditer(sentence):
            head, tail = sentence[: m.start()].rstrip(), sentence[m.end() :].lstrip()
            if len(head.split()) < _MIN_HALF or len(tail.split()) < _MIN_HALF:
                continue
            lead = joiner.strip()
            start = "" if lead == "." else lead[1:].strip() + " "  # ". But " -> "But "
            first = head if head.endswith((".", "!", "?")) else head + "."
            return [first, *_split_long(_capitalise(start + tail))]
    return [sentence]


def plain(text: str) -> str:
    """The same sentence in shorter sentences and plainer words; the text itself when nothing safe applies."""
    swapped = _WORD_RX.sub(_swap, text)
    parts = [p for p in _SENTENCE_END.split(swapped.strip()) if p]
    out: list[str] = []
    for part in parts:
        out.extend(_split_long(part))
    result = " ".join(out)
    if result and result[-1] not in ".!?" and text.strip()[-1:] in ".!?":
        result += text.strip()[-1]
    return result
