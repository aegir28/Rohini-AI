"""Names on documents: the same person written in different ways (case, titles, spacing, a small spelling slip, an
initial, a handwritten reading). Fixed rules, unit-tested."""

import re
from difflib import SequenceMatcher

_TITLES = frozenset(
    {
        "mr",
        "mrs",
        "ms",
        "miss",
        "mx",
        "dr",
        "doctor",
        "master",
        "baby",
        "shri",
        "shree",
        "smt",
        "sri",
        "late",
        "prof",
    }
)
_SEX_AGE = re.compile(
    r"\b\d{1,3}\s*(?:y|yrs?|years?|m|f|male|female|/\s*[mf])\b|\b[mf]\s*/\s*\d{1,3}\b", re.I
)
_B_O = re.compile(r"\b(?:s/o|d/o|w/o|c/o|son of|daughter of|wife of)\b.*$", re.I)
FUZZY = 0.82


_LOOKALIKE = str.maketrans({"1": "l", "0": "o", "5": "s", "8": "b"})
_IN_WORD_DIGIT = re.compile(r"(?<=[^\W\d_])[0158]+(?=[^\W\d_])")


def tokens(name: str) -> list[str]:
    """The words of a name: lower case, titles and ages removed, punctuation gone. A digit inside a word is scan noise
    for the letter it looks like ("Anja1i" is "Anjali")."""
    text = _B_O.sub(" ", name)
    text = _SEX_AGE.sub(" ", text)
    text = _IN_WORD_DIGIT.sub(lambda m: m.group(0).translate(_LOOKALIKE), text)
    words = re.findall(r"[^\W\d_]+", text.casefold())
    return [w for w in words if w not in _TITLES]


def _close(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) == 1 or len(b) == 1:  # an initial: "R" for "Rahul"
        return a[0] == b[0]
    return SequenceMatcher(None, a, b).ratio() >= FUZZY


def same_person(a: str | None, b: str | None) -> bool:
    """True when two written names can be the same person. Two names are only "different" when no reading of
    them matches: every word of the shorter name has to find a close word in the longer one."""
    if not a or not b:
        return True  # nothing to compare: never a conflict
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return True
    short, long_ = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    used: set[int] = set()
    for w in short:
        hit = next((i for i, x in enumerate(long_) if i not in used and _close(w, x)), None)
        if hit is None:
            return False
        used.add(hit)
    return True
