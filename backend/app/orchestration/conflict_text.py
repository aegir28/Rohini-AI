"""When two statements describe the same conflict between records. The same dose conflict is reported by many
perspectives in different words; the reader needs it once, with both values kept."""

import re
from collections.abc import Collection, Iterable

_DOSE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|µg|g|ml|iu|units?)\b", re.I)
_WORD = re.compile(r"[a-z]{5,}")
# Words every conflict statement uses; they say nothing about WHICH medicine is in conflict.
_GENERIC = frozenset(
    [
        "records",
        "record",
        "medicine",
        "medicines",
        "differ",
        "differs",
        "different",
        "disagree",
        "reviews",
        "review",
        "listed",
        "lists",
        "list",
        "twice",
        "daily",
        "once",
        "dose",
        "doses",
        "version",
        "versions",
        "kept",
        "chosen",
        "neither",
        "explain",
        "settle",
        "hospital",
        "clinic",
        "paper",
        "prescription",
        "which",
        "current",
        "tablet",
        "tablets",
        "after",
        "before",
        "meals",
        "morning",
        "night",
    ]
)


def doses(text: str) -> frozenset[str]:
    """The dose values a text states ("500 mg"), spelled one way."""
    return frozenset(
        f"{n.rstrip('0').rstrip('.') if '.' in n else n} {u.lower()}" for n, u in _DOSE.findall(text)
    )


def subjects(text: str, names: Iterable[str] = ()) -> frozenset[str]:
    """The medicine-like words of a text: the known medicine names it mentions, else its long non-generic words."""
    low = text.lower()
    known = {n.lower() for n in names if n and n.lower() in low}
    if known:
        return frozenset(known)
    return frozenset(w for w in _WORD.findall(low) if w not in _GENERIC)


def restates(text: str, shown: Collection[str], names: Iterable[str] = ()) -> bool:
    """Whether `text` only repeats conflicts already `shown`: it states doses, every dose and every medicine it
    names is already in the shown statements. A statement with a new dose or a new medicine is never a repeat."""
    d = doses(text)
    if not d or not shown:
        return False
    names = list(names)
    seen_doses = frozenset().union(*(doses(s) for s in shown))
    seen_subjects = frozenset().union(*(subjects(s, names) for s in shown))
    own = subjects(text, names)
    return d <= seen_doses and bool(own) and own <= seen_subjects


def clip(text: str, limit: int) -> str:
    """At most `limit` characters, cut at a word boundary and marked, never in the middle of a word."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return (cut or text[: limit - 1]) + "…"
