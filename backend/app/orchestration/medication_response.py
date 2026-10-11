"""Medication response assessment from documented evidence only. Deterministic; no model; no guessing.

An outcome is an EVIDENCE SUMMARY for a clinician to review, never a verdict that a prescription is right or wrong and never
advice to start, stop or change a medicine. Rules (all must hold for anything but "cannot assess"):

* A start date is documented for the medicine.
* There is a documented symptom or finding BEFORE or ON that date and a documented one AFTER it, about the same thing
  (they share a content word, for example "pain"), each with its own verified source.
* Laboratory results are never used as response evidence (an unrelated blood test says nothing about this medicine's effect).

Improvement of a symptom is not improvement of an injury: when the case documents an injury or fracture, a symptom-only
improvement carries an explicit note and is never described as healing. Patient-reported side effects or an unclear
adherence take priority over any improvement claim.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final, Literal

from app.docintel.dates import parse_date
from app.docintel.normalize import NormalizedFact

Outcome = Literal["improvement", "no_clear_improvement", "safety_concern", "cannot_assess"]

LABEL: Final[dict[str, str]] = {
    "improvement": "Evidence suggests improvement",
    "no_clear_improvement": "No clear improvement documented",
    "safety_concern": "Potential safety concern requiring clinician review",
    "cannot_assess": "Cannot assess with available information",
}
DISCLAIMER: Final = (
    "This summarises what your records say. It is not a judgement that the medicine is right or wrong. "
    "Please do not start, stop or change any medicine on your own: your prescriber decides."
)

_IMPROVE = re.compile(
    r"\b(improv\w*|better|reduc\w*|less|relief|relieved|resolv\w*|settl\w*|subsid\w*|eas\w*|decreas\w*|lessen\w*)\b",
    re.I,
)
_NO_CHANGE = re.compile(
    r"\b(no improvement|not improv\w*|unchang\w*|same|persist\w*|still|no change|worse\w*|worsen\w*|continu\w*|ongoing|no relief)\b",
    re.I,
)
_SIDE_EFFECT = re.compile(
    r"\b(side effects?|nausea|nauseous|vomit\w*|rash|itch\w*|bleed\w*|dizz\w*|drows\w*|stomach (?:pain|ache|upset)|"
    r"(?:felt|feel|feeling) sick|sick to my stomach|heartburn|black stools?|allerg\w*|swelling of (?:face|lips))\b",
    re.I,
)
_ADHERENCE = re.compile(
    r"\b(not taking|stopped taking|stopped the|missed (?:doses?|tablets?)|forgot|ran out|skipping|skipped|not able to take)\b",
    re.I,
)
_INJURY = re.compile(r"\b(fractur\w*|broken|break|injur\w*|sprain\w*|tear|torn|dislocat\w*|crack\w*)\b", re.I)
_STOP = frozenset(
    [
        "the",
        "a",
        "an",
        "of",
        "in",
        "on",
        "at",
        "to",
        "for",
        "and",
        "or",
        "is",
        "was",
        "are",
        "were",
        "has",
        "have",
        "had",
        "with",
        "without",
        "after",
        "before",
        "since",
        "from",
        "by",
        "this",
        "that",
        "it",
        "its",
        "my",
        "your",
        "pain-free",
        "mild",
        "moderate",
        "severe",
        "slight",
        "some",
        "much",
        "more",
        "very",
        "now",
        "today",
    ]
)


@dataclass(frozen=True)
class ResponseAssessment:
    outcome: Outcome
    basis: list[str] = field(default_factory=list)  # short, source-backed sentences
    fact_ids: list[str] = field(default_factory=list)
    limitation: str | None = None

    @property
    def label(self) -> str:
        return LABEL[self.outcome]


def _day(f: NormalizedFact) -> str | None:
    return f.date.start if f.date and f.date.known else None


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _STOP}


def _same_thing(a: NormalizedFact, b: NormalizedFact) -> bool:
    return bool(_words(a.label) & _words(b.label))


def _say(f: NormalizedFact) -> str:
    when = f" ({f.date.text})" if f.date and f.date.text else ""
    return f"{f.label.rstrip('.')}{when}"


def assess(
    *,
    start: str | None,
    indication: str | None,
    facts: Sequence[NormalizedFact],
    safety_statements: Sequence[str] = (),
    conflicting: bool = False,
    injury_context: bool = False,
) -> ResponseAssessment:
    """`facts` are the case's verified facts (any category); only symptom, history and encounter facts are ever used."""
    if safety_statements:
        return ResponseAssessment(
            "safety_concern", [s.rstrip(".") + "." for s in list(safety_statements)[:2]]
        )
    if conflicting:
        return ResponseAssessment(
            "safety_concern", ["Your records give conflicting details for this medicine."], limitation=None
        )
    begun = parse_date(start)
    begun_day = begun.start if begun.known else None
    if begun_day is None:
        return ResponseAssessment(
            "cannot_assess", limitation="No start date for this medicine is documented."
        )

    usable = [f for f in facts if f.category in ("symptom", "history", "encounter") and _day(f)]
    before = [f for f in usable if (_day(f) or "") <= begun_day]
    after = [f for f in usable if (_day(f) or "") > begun_day]
    if not after:
        return ResponseAssessment(
            "cannot_assess", limitation="Nothing documented after the start date shows how things changed."
        )

    # Patient-reported side effects and adherence problems come before any claim about benefit.
    effects = [f for f in after if _SIDE_EFFECT.search(f.label)]
    if effects:
        return ResponseAssessment(
            "safety_concern",
            [f"You report: {_say(f)}." for f in effects[:2]],
            [f.fact_id for f in effects[:2]],
        )
    if any(_ADHERENCE.search(f.label) for f in after):
        return ResponseAssessment(
            "cannot_assess",
            limitation="It is not clear that the medicine was taken as prescribed, so its effect cannot be judged.",
            fact_ids=[f.fact_id for f in after if _ADHERENCE.search(f.label)][:2],
        )

    pairs = [(b, a) for a in after for b in before if _same_thing(a, b)]
    if not pairs:
        return ResponseAssessment(
            "cannot_assess",
            limitation="There is no matching before-and-after description of the same symptom.",
        )
    worse = [(b, a) for b, a in pairs if _NO_CHANGE.search(a.label)]
    if worse:
        b, a = worse[0]
        return ResponseAssessment(
            "no_clear_improvement",
            [f"Before: {_say(b)}. After: {_say(a)}."],
            [b.fact_id, a.fact_id],
        )
    better = [(b, a) for b, a in pairs if _IMPROVE.search(a.label)]
    if not better:
        return ResponseAssessment(
            "cannot_assess",
            limitation="What is documented after the start date does not say whether things changed.",
        )
    b, a = better[0]
    limitation = None
    if injury_context or _INJURY.search(indication or ""):
        has_followup_exam = any(
            f.category in ("imaging_finding", "procedure") and (_day(f) or "") > begun_day for f in facts
        )
        if not has_followup_exam:
            limitation = "Less pain does not show that the injury has healed. No scan or examination dated after the start is documented."
    return ResponseAssessment(
        "improvement", [f"Before: {_say(b)}. After: {_say(a)}."], [b.fact_id, a.fact_id], limitation
    )
