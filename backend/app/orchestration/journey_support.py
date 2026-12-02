"""Helpers, limits and small records shared by the journey builder (text shaping, near-duplicate tests, cards)."""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

from app.docintel.normalize import MedicationDetail, NormalizedFact
from app.orchestration.contracts import CaseContext
from app.orchestration.image_evidence import ImageEvidence
from app.orchestration.interim_doctor import InterimAssessmentArtifact, InterimComparisonArtifact
from app.orchestration.journey_models import (
    JourneyNode,
)
from app.schemas.cross_review import CrossReviewData
from app.schemas.specialist_report import SpecialistReport
from app.schemas.synthesis import Synthesis

_PRIORITY_ORDER: dict[str, int] = {"high": 0, "medium": 1, "low": 2}
MAX_ISSUES = 12
MAX_SPECIALIST_FINDINGS = 8  # the most points shown when none is high importance
MIN_OTHER_SPECIALIST_FINDINGS = 3  # lower-importance points always shown beside the high ones
MAX_HIGH_SPECIALIST_FINDINGS = 16  # a hard ceiling for high-importance groups; overflow is one traceable line
# Section 5 (missing information) shows at most this many items. Every perspective may list what it wishes it had
# seen, and 51 of them together would bury the few gaps that matter; the rest are named in one closing line.
MAX_MISSING_ITEMS = 5  # only what changes the assessment or blocks a reliable conclusion
MAX_GAP_PRIORITIES = (
    3  # missing-information lines shown among the priorities (the full list is its own section)
)
MAX_INTERIM_FINDINGS = 6  # the Interim Doctor's own lines per kind in the default report
MAX_REVIEW_MISSING = 3  # new missing lines a reviewer's synthesis may add after the ranked list
_FILLER = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "or",
        "and",
        "by",
        "for",
        "to",
        "in",
        "on",
        "at",
        "with",
        "from",
        "about",
        "regarding",
        "any",
        "current",
        "previous",
        "your",
        "my",
        "records",
        "record",
        "documentation",
        "document",
        "report",
        "reports",
        "results",
        "result",
        "information",
        "details",
        "detail",
    ]
)
_HEAD_END = re.compile(r"\s(?:regarding|of|for|from|about|on|in|such as|including|with|by)\s|[(,]")
_RECORD_VERBS = {
    "procedure": "A procedure in your records",
    "surgery": "A surgery in your records",
    "hospitalization": "A hospital stay in your records",
    "encounter": "A visit in your records",
    "history": "Your records mention",
    "allergy": "An allergy in your records",
    "treatment_history": "Past treatment in your records",
    "recommendation": "A recommendation in your records",
}
_INJURY = re.compile(
    r"\b(fracture|fractured|broken|sprain|dislocat|injur|accident|crash|collision|laceration|wound|burn|trauma)",
    re.I,
)
MAX_CITED_FACTS = 5  # the facts one image-limit line cites (it never cites a whole image's worth)
_HIGH_CONCERNS = ("possible_interaction", "possible_duplication", "documented_conflict")


@dataclass(frozen=True)
class JourneyInputs:
    context: CaseContext
    reports: Sequence[SpecialistReport] = ()
    unavailable: Sequence[str] = ()
    names: Mapping[str, str] = field(default_factory=dict)
    cross: CrossReviewData | None = None
    removed_claims: Collection[str] = frozenset()
    synthesis: Synthesis | None = (
        None  # the reviewer's verified items: they add to the journey, never replace it
    )
    images: Sequence[ImageEvidence] = ()  # one record per uploaded image (read, failed or not read in time)
    own_text: str = (
        ""  # the person's own words, for comparing what they wrote with what an image appears to show
    )
    # The Interim Doctor's two passes (validated artifacts; None when that pass did not run).
    interim_assessment: InterimAssessmentArtifact | None = None
    interim_comparison: InterimComparisonArtifact | None = None


_FIRST_PERSON = (
    (re.compile(r"\bI am\b"), "you are"),
    (re.compile(r"\bI\b"), "you"),
    (re.compile(r"\b[Mm]y\b"), "your"),
    (re.compile(r"\b[Mm]e\b"), "you"),
)


def plain(label: str) -> str:
    """A fact's wording turned from the person's own voice into ours ("when I stand up" -> "when you stand up")."""
    for pattern, repl in _FIRST_PERSON:
        label = pattern.sub(repl, label)
    return lower_first(label)


_PLAN_PREFIX = re.compile(r"^(?:proposed treatment|treatment plan|plan)\s*:\s*", re.I)


def _a(phrase: str) -> str:
    """ "a" or "an" for a phrase ("an X-ray image", "an eye photograph", "a wound photograph")."""
    return "an" if phrase[:1].lower() in "aeiou" or phrase.lower().startswith(("x-ray", "mri")) else "a"


def _sym_label(group: str) -> str:
    """A symptom group's key in plain words ("thirst_urination" -> "thirst and passing urine more often")."""
    return {"thirst_urination": "thirst and passing urine more often"}.get(group, group.replace("_", " "))


@dataclass
class MedCard:
    id: str
    name: str
    phrase: str
    source: str  # records | description | both
    evidence: list[str]
    missing: list[str]
    absent_tests: list[str]
    reason: str | None
    dose: str | None
    freq: str | None
    fact: str
    conflict: bool
    unread: bool = False  # the name could not be read (a smudged or cut-off prescription line)


@dataclass
class TestRow:
    __test__ = False  # not a pytest class

    tid: str | None
    result: str
    name: str
    fact: str
    shown: bool = True  # False: an unrelated result that is not shown or explained


@dataclass
class GapSlot:
    display: str
    tid: str | None
    mandatory: bool = False  # raised by at least one perspective the plan marked mandatory
    whys: list[str] = field(default_factory=list)
    raisers: list[str] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)
    meds: list[str] = field(default_factory=list)
    source: list[str] = field(default_factory=list)


# ── small helpers ────────────────────────────────────────────────────────────────────────────────
def join(items: Sequence[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def lower_first(text: str) -> str:
    """Lower-case the first letter unless the first word is an acronym or a mixed-case name (HbA1c, ECG, BMI)."""
    first = text.split(" ", 1)[0]
    return text if any(c.isupper() for c in first[1:]) else text[:1].lower() + text[1:]


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


_FREQUENCY_WORDS = re.compile(
    r"\b(once|twice|thrice|daily|weekly|nightly|hourly|every|per day|a day|times|at night|bd|bid|od|tds|qid)\b",
    re.IGNORECASE,
)


def dose_and_frequency(dose: str | None, freq: str | None) -> tuple[str | None, str | None]:
    """The dose and the frequency as the record wrote them, without the same words twice.

    An extracted "dose" that is really a schedule ("twice daily") is a frequency: it is moved there, never
    shown as a dose, and never repeated beside an identical frequency. Nothing is invented: if the record has
    no strength, the dose stays empty ("not written")."""
    dose = dose.strip() if dose and dose.strip() else None
    freq = freq.strip() if freq and freq.strip() else None
    if (
        dose
        and _FREQUENCY_WORDS.search(dose)
        and not re.search(r"\d\s*(mg|mcg|g|ml|iu|units?)\b", dose, re.I)
    ):
        if freq is None or freq.lower() == dose.lower():
            return None, dose
        return None, f"{dose}; {freq}" if dose.lower() not in freq.lower() else freq
    if dose and freq and freq.lower() in dose.lower():
        return dose, None  # the dose text already carries the schedule
    return dose, freq


def text_key(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split())


def near_duplicate(a: str, b: str) -> bool:
    """Two missing-information items that ask for the same thing in different words: they share at least two
    content words and three quarters of the shorter one's content words ("clinical assessment of the wound" and "wound
    assessment by a clinician")."""
    x, y = _content_words(a), _content_words(b)
    shared = x & y
    return len(shared) >= 2 and len(shared) / min(len(x), len(y)) >= 0.75


_SENTENCE = re.compile(
    r"^(no|not|there is no|there are no|the records?|the record)\b|\b(do|does|did|is|are|was|were|has|have)\s+not\b|"
    r"\b(is|are|was|were|has|have)\s+(documented|recorded|included|shown|written|stated|listed|available|given|"
    r"mentioned|reported|clear)\b",
    re.I,
)


def is_sentence_like(text: str) -> bool:
    """A statement ("No stress test is documented") rather than the name of a thing that can be looked for."""
    return bool(_SENTENCE.search(text)) or len(text.split()) > 14


_SAMPLE_DATE = re.compile(r"\b(sample|specimen|collect|report date|reported)", re.I)
_NEGATION = re.compile(r"\b(no|not|never|without|denies|deny|none|unclear|unknown|cannot|can't)\b", re.I)


def covered_by(text: str, pool: Collection[str], threshold: float = 0.75) -> bool:
    """Whether (nearly) every content word of `text` is already said by the texts in `pool`: a restatement, not a
    new point. Text with a negation is never covered ("no chest pain" is not "chest pain"); at least three
    content words are needed, so a short, specific statement is never dropped."""
    words = _content_words(text)
    if len(words) < 3 or _NEGATION.search(text):
        return False
    have: set[str] = set()
    for t in pool:
        have |= _content_words(t)
    return len(words & have) / len(words) >= threshold


_INTERPRETIVE = re.compile(
    r"\b(suggest\w*|may|might|could|risk\w*|important|concern\w*|associated|indicat\w*|likely|possible|because|"
    r"contradict\w*|conflict\w*|differ\w*|however|but)\b",
    re.I,
)
_REVIEWER_RAISED = ("j_persp_", "medconcern_")  # ids of points a reviewer rated a material concern


def _content_words(text: str) -> set[str]:
    return {w.rstrip("s") if len(w) > 3 else w for w in text_key(text).split() if w not in _FILLER}


def is_plural_noun_phrase(phrase: str) -> bool:
    """Whether a noun phrase is plural ("details regarding the procedure", "pain scores or a description",
    "systemic symptoms such as fever"), so the sentence around it can say "are" and "Have". Only the head is read:
    the words up to the first preposition, and the noun just before an "or" / "and" inside it."""
    head = _HEAD_END.split(f" {phrase.strip()} ", 1)[0].split()
    nouns = [head[-1]] if head else []
    nouns += [w for w, nxt in pairwise(head) if nxt.lower() in ("or", "and")]
    return any(_plural_word(w) for w in nouns)


def _plural_word(word: str) -> bool:
    w = word.lower()
    return w.endswith("s") and not w.endswith(("ss", "us", "is", "ics", "ous"))


def similar(a: str, b: str) -> bool:
    x, y = set(text_key(a).split()), set(text_key(b).split())
    if not (x and y) or len(x & y) / min(len(x), len(y)) < 0.8:
        return False
    # Different numbers mean different facts ("20 mg and 40 mg" versus "500 mg and 1000 mg"), not a repeat.
    nx, ny = {w for w in x if w.isdigit()}, {w for w in y if w.isdigit()}
    return not (nx and ny and nx != ny)


def ev(fact_id: str) -> str:
    return f"ev_{fact_id}"


def _sentence(text: str) -> str:
    text = text.strip()
    return text if text.endswith((".", "?", "!")) else text + "."


def _when(f: NormalizedFact) -> str:
    return f" ({lower_first(f.date.text)})" if f.date.text else ""


def _value(f: NormalizedFact) -> str:
    return " ".join(p for p in (f.value, f.unit) if p)


def _names_of(text: str) -> list[str]:
    return [
        UNREAD_NAME if is_unread_name(x) else x for x in (y.strip() for y in re.split(r",| and ", text)) if x
    ]


def _detail_start(f: NormalizedFact) -> str | None:
    d = f.detail
    return d.start.text if isinstance(d, MedicationDetail) and d.start is not None else None


def _med_key(name: str) -> str:
    return text_key(name).split(" ")[0] if text_key(name) else name.lower()


def _node(
    id: str,
    section: int,
    text: str,
    kind: str,
    derived: Sequence[str] = (),
    *,
    flag: str | None = None,
    priority: str | None = None,
    meta: Mapping[str, str] | None = None,
) -> JourneyNode:
    """A node; optional fields are left out (never null) as the wire contracts require."""
    extra: dict[str, object] = {}
    if flag:
        extra["flag"] = flag
    if priority:
        extra["priority"] = priority
    return JourneyNode(
        id=id,
        section=section,
        text=text,
        kind=kind,  # type: ignore[arg-type]
        derived_from=list(dict.fromkeys(derived)),
        meta=dict(meta or {}),
        **extra,  # type: ignore[arg-type]
    )


UNREAD_NAME = "a medicine whose name could not be read"
_BROKEN_NAME = re.compile(r"_{2,}|\?{2,}|\.{3,}|\[\s*illegible|\bunreadable\b", re.I)


def is_unread_name(name: str) -> bool:
    """A medicine name with blanks or placeholders in it ("____fol 5 mg"): never shown as if it were a name."""
    return bool(_BROKEN_NAME.search(name)) or name.strip().upper() == "UNREADABLE"


_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def range_direction(value: str | None, reference_range: str | None) -> tuple[str, str] | None:
    """("above" | "below", the range as printed) when the value lies outside the reference range PRINTED in the
    document. No printed range, or no number, gives None: an outside range is never used."""
    if not value or not reference_range:
        return None
    from app.casemodel.labs import parse_range

    m = _NUMBER.search(value.replace(",", ""))
    if not m:
        return None
    num = float(m.group(0))
    rng = parse_range(reference_range, num)
    if rng is None:
        return None
    if rng.high is not None and num > rng.high:
        return "above", rng.text
    if rng.low is not None and num < rng.low:
        return "below", rng.text
    return None


def missing_question(text: str) -> str:
    """A missing-information statement ("no diagnosis or medicine list is recorded") as a question a person can
    ask, never the statement itself wrapped in a question mark."""
    stated = text.strip().rstrip(".?")
    return (
        f"My records say that {lower_first(stated)}. Could you tell me whether this information is available, "
        "and what it shows?"
    )
