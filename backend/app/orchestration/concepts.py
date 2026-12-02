"""Same-meaning detection for short clinical phrases, so one symptom or condition is stated once.

A person's own words and a document often name the same thing differently ("finger pain" and "pain in the right
index finger"; "reduced ability to bend and straighten the finger fully" and "difficulty bending and straightening the
finger"). Showing both reads as two problems, and a question built from both repeats itself. This module decides
"same thing" by a small set of explicit clinical concepts first and by shared word stems second. It is deterministic,
uses no model, and never changes what a source says: it only decides which phrases are one statement.
"""

import re
from collections.abc import Callable, Sequence

_CONCEPTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "pain",
        re.compile(
            r"\b(pain|painful|ache|aching|aches|hurt|hurts|hurting|sore|soreness|tender|tenderness)\b", re.I
        ),
    ),
    ("swelling", re.compile(r"\b(swell|swells|swollen|swelling|puffy|puffiness|oedema|edema)\b", re.I)),
    (
        "movement",
        re.compile(
            r"\b(bend|bending|straighten|straightening|movement|move|moving|mobility|range of motion|stiff|stiffness|"
            r"flex|flexion|extend|extension|grip|gripping|clench)\b",
            re.I,
        ),
    ),
    ("bruising", re.compile(r"\b(bruise|bruises|bruised|bruising|discolou?ration)\b", re.I)),
    (
        "scratches",
        re.compile(r"\b(scratch|scratches|scratched|graze|grazes|abrasion|abrasions|scrape|scraped)\b", re.I),
    ),
    ("numbness", re.compile(r"\b(numb|numbness|tingling|pins and needles)\b", re.I)),
)
_STEM = 5  # letters kept of a word when comparing phrases ("fractured" and "fracture" both become "fract")
_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "or",
        "and",
        "in",
        "on",
        "at",
        "to",
        "for",
        "with",
        "from",
        "my",
        "your",
        "i",
        "you",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "has",
        "have",
        "had",
        "it",
        "its",
        "this",
        "that",
        "still",
        "not",
        "fully",
        "completely",
        "right",
        "left",
        "more",
        "less",
        "very",
    ]
)


def concept(label: str) -> str:
    """The clinical concept(s) a phrase names ("pain", "movement+swelling"), or "" when none of the known ones."""
    hits = sorted(name for name, pattern in _CONCEPTS if pattern.search(label))
    return "+".join(hits)


def stems(label: str) -> frozenset[str]:
    return frozenset(w[:_STEM] for w in re.findall(r"[a-z]+", label.lower()) if w not in _STOP and len(w) > 2)


def same_meaning(a: str, b: str) -> bool:
    ca, cb = concept(a), concept(b)
    if ca and cb:
        return ca == cb
    sa, sb = stems(a), stems(b)
    if not sa or not sb:
        return a.strip().lower() == b.strip().lower()
    return len(sa & sb) / len(sa | sb) >= 0.6


def group_by_meaning[T](items: Sequence[T], label: Callable[[T], str]) -> list[list[T]]:
    """Items in first-seen order, each group holding everything that means the same thing."""
    groups: list[list[T]] = []
    for item in items:
        for g in groups:
            if same_meaning(label(g[0]), label(item)):
                g.append(item)
                break
        else:
            groups.append([item])
    return groups


KEY_FINDING = re.compile(
    r"\b(fracture|displace|angulat|dislocat|tear|torn|rupture|lesion|mass|nodule|opacity|effusion|stenosis|"
    r"infarct|haemorrhage|hemorrhage|thrombus|clot|perforation|abscess|tumou?r|narrowing|osteophyte|occlusion|"
    r"calcification|degenerat|arthritis|joint space)",
    re.I,
)
NOT_A_FINDING = re.compile(
    r"\b(cannot|can not|unable|no definite|no evidence|not seen|not identified|within normal|unremarkable|"
    r"without comparison|comparison with)\b",
    re.I,
)
# "no fracture", "without effusion", "negative for mass": a negative statement is not a finding.
NOT_A_FINDING = re.compile(
    NOT_A_FINDING.pattern
    + r"|^\W*(?:no|nil|not|without|negative for)\b"
    + r"|\b(?:no|nil|without|absent|ruled out)\s+(?:\w+\s+){0,2}?"
    + KEY_FINDING.pattern,
    re.I,
)
FRACTURE = re.compile(r"\b(fracture|fractured|break|broken|crack|cracked)\b", re.I)


def is_key_finding(label: str) -> bool:
    """A statement of something found (a fracture, a mass), as opposed to a limitation or a negative."""
    return bool(KEY_FINDING.search(label)) and not NOT_A_FINDING.search(label)


def imaging_kind(blob: str) -> str:
    for word, name in (
        (r"x-?ray|radiograph", "X-ray"),
        (r"\bmri\b|magnetic resonance", "MRI"),
        (r"\bct\b|computed tomography", "CT"),
        (r"ultrasound|sonograph", "ultrasound"),
    ):
        if re.search(word, blob, re.I):
            return name
    return "imaging"
