"""Build the patient-journey analysis from verified artifacts (deterministic; no model; nothing invented).

Inputs: the structured case with its facts, the specialist reports, the cross-review and the synthesis. Output: nodes
for the twelve report sections (see `journey_models`), each carrying the ids it rests on, plus the outcome of every
perspective. What the records do not say stays missing: a medicine's purpose is the one the record states, never one
implied by the medicine's name or by a condition the person describes; a test is raised as "ask whether this has been
checked" only when a specialist raised it, the case structuring found the gap, or a documented medicine is usually
reviewed with it (registry/clinical_context.yaml, general background, said to be background).
"""

import re
from collections import Counter, defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

from app.docintel.normalize import MedicationDetail, NormalizedFact
from app.orchestration import clinical_context as cc
from app.orchestration import image_crosscheck, medication_response
from app.orchestration.concepts import group_by_meaning, imaging_kind, is_key_finding
from app.orchestration.conflict_text import restates
from app.orchestration.contracts import CaseContext
from app.orchestration.image_evidence import ImageEvidence, definitive_claim, unsupported_image_statement
from app.orchestration.interim_doctor import InterimAssessmentArtifact, InterimComparisonArtifact
from app.orchestration.journey_models import (
    JOURNEY_SCHEMA_VERSION,
    S_ISSUES,
    S_MEDICINES,
    S_MISSING,
    S_RECORDS,
    S_SAFETY,
    S_SOURCES,
    S_SPECIALISTS,
    S_SUMMARY,
    S_SYMPTOMS,
    S_TESTS,
    JourneyAnalysis,
    JourneyNode,
    Priority,
    SpecialistOutcome,
)
from app.orchestration.outcomes import classify_all, interpretations, medication_concerns
from app.orchestration.own_description import is_own_description
from app.schemas.case import Medication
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
    return [x.strip() for x in re.split(r",| and ", text) if x.strip()]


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


class _Builder:
    def __init__(self, inp: JourneyInputs) -> None:
        self.inp = inp
        self.ctx = inp.context
        self.case = inp.context.case
        self.images: dict[str, ImageEvidence] = {e.doc_id: e for e in inp.images}
        # What an image appears to show is kept apart from what a document states: it has its own entries, so it is
        # not mixed into the records, the tests or the medicines.
        self.img_facts = [
            f
            for f in self.ctx.facts
            if f.verified and f.doc_id in self.images and f.category == "imaging_finding"
        ]
        image_fact_ids = {f.fact_id for f in self.img_facts}
        self.facts: dict[str, NormalizedFact] = {
            f.fact_id: f for f in self.ctx.facts if f.verified and f.fact_id not in image_fact_ids
        }
        self.own = [f for f in self.facts.values() if is_own_description(f.doc_id)]
        self.rec = [f for f in self.facts.values() if not is_own_description(f.doc_id)]
        self.nodes: list[JourneyNode] = []
        self.ids: set[str] = set()
        self.issues: list[tuple[Priority, str, str, list[str]]] = []  # priority, text, why, derived_from
        self.symptoms = [f for f in self.facts.values() if f.category == "symptom"]
        self.conditions = [f for f in self.facts.values() if f.category in ("diagnosis", "condition")]
        self.removed = set(inp.removed_claims)
        self.reports = list(inp.reports)
        self.med_cards: list[MedCard] = []
        self.test_rows: list[TestRow] = []
        self.present_tests: set[str] = set()
        self.symptom_groups: list[str] = []
        self.dropped_image_claims = 0
        self._dropped_image_texts: set[str] = set()
        self._key_finding_ids: set[str] = set()

    def _restated_record_node(self, statement: str, *, strict: bool) -> JourneyNode | None:
        """The records-section entry that already says all of `statement`, if it only restates a record fact.
        A sentence that interprets ("suggests", "may", "risk", "important") is a finding, never a restatement."""
        if _INTERPRETIVE.search(statement):
            return None
        pool = [
            n
            for n in self.nodes
            if n.section in (S_SUMMARY, S_RECORDS, S_MEDICINES, S_TESTS, S_SYMPTOMS)
            and n.kind == "patient_fact"
        ]
        if not covered_by(statement, [n.text for n in pool], 0.9 if strict else 0.75):
            return None
        words = _content_words(statement)
        return max(pool, key=lambda n: len(words & _content_words(n.text)), default=None)

    def drop_image_claim(self, text: str) -> None:
        """Count a sentence about an image that was left out (the same sentence reaching us twice counts once)."""
        key = " ".join(text.lower().split())
        if key not in self._dropped_image_texts:
            self._dropped_image_texts.add(key)
            self.dropped_image_claims += 1

    # node plumbing
    def add(self, node: JourneyNode) -> JourneyNode:
        if node.id not in self.ids:
            self.ids.add(node.id)
            self.nodes.append(node)
        return node

    def issue(self, priority: Priority, text: str, why: str, derived: Sequence[str]) -> None:
        if not any(similar(text, t) for _, t, _, _ in self.issues):
            self.issues.append((priority, text, why, list(dict.fromkeys(derived))))

    def nodes_ids_for_prescribed(self) -> list[str]:
        return [
            ev(f.fact_id)
            for f in self.facts.values()
            if f.category == "treatment_history"
            and re.search(r"prescri|medicine|tablet|medication", f.label, re.I)
        ]

    def _says_prescribed(self) -> bool:
        """The records or the person's own words say medicines were prescribed (whether or not they are named)."""
        return any(
            f.category == "treatment_history"
            and re.search(r"prescri|medicine|tablet|medication", f.label, re.I)
            for f in self.facts.values()
        )

    def _medication_facts(self) -> list[tuple[Medication, NormalizedFact]]:
        out = []
        for m in self.case.medications:
            f = self.facts.get(m.fact_ref)
            if f is not None:
                out.append((m, f))
        return out

    # ═══ 1. case summary ═══
    def summary(self) -> None:
        # One statement per MEANING. A symptom or condition named in the records and again in the person's own words
        # ("finger pain" / "pain in the right index finger") is one statement that cites both sources, not two.
        for same in group_by_meaning(self.symptoms, lambda f: f.label):
            from_own = [f for f in same if is_own_description(f.doc_id)]
            from_rec = [f for f in same if not is_own_description(f.doc_id)]
            shown = (from_own or from_rec)[0]
            who = (
                "Your records and your own words both mention:"
                if from_own and from_rec
                else "You describe:"
                if from_own
                else "Your records mention:"
            )
            self.add(
                _node(
                    f"fact_{same[0].fact_id}",
                    S_SUMMARY,
                    _sentence(f"{who} {plain(shown.label)}{_when(shown)}"),
                    "patient_fact",
                    [ev(f.fact_id) for f in same],
                    meta={
                        "role": "symptom",
                        "from": "both"
                        if from_own and from_rec
                        else ("description" if from_own else "records"),
                        "label": lower_first(shown.label),
                    },
                )
            )
        for same in group_by_meaning(self.conditions, lambda f: f.label):
            from_own = [f for f in same if is_own_description(f.doc_id)]
            from_rec = [f for f in same if not is_own_description(f.doc_id)]
            f = (from_rec or from_own)[0]
            if from_rec and from_own:
                text = f"Your records document {plain(f.label)}, and you describe it too"
            elif from_own:
                text = f"You describe: {plain(f.label)}"
            elif f.certainty == "suspected":
                text = f"Your records mention {plain(f.label)} as a possibility"
            else:
                text = f"Your records document {plain(f.label)}"
            self.add(
                _node(
                    f"fact_{same[0].fact_id}",
                    S_SUMMARY,
                    _sentence(text),
                    "patient_fact",
                    [ev(x.fact_id) for x in same],
                    meta={
                        "role": "condition",
                        "from": "description" if (from_own and not from_rec) else "records",
                        "label": lower_first(f.label),
                    },
                )
            )
        # The headline finding of an imaging report belongs in the summary, once (section 2 then skips it).
        kind = imaging_kind(" ".join(f"{f.label} {f.snippet}" for f in self.ctx.facts))
        for f in self.rec:
            if f.category == "imaging_finding" and is_key_finding(f.label):
                label = lower_first(f.label).rstrip(".")
                self.add(
                    _node(
                        f"key_{f.fact_id}",
                        S_SUMMARY,
                        _sentence(f"The {kind} report describes {_a(label)} {label}"),
                        "patient_fact",
                        [ev(f.fact_id)],
                        meta={"role": "key_finding"},
                    )
                )
                self._key_finding_ids.add(f.fact_id)
                break
        listed = [c for c in self.med_cards if c.source != "description"]
        own_only = [c for c in self.med_cards if c.source == "description"]
        for group, lead, node_id in (
            (listed, "The medicines in your records are", "sum_treatment"),
            (own_only, "You say you also take", "sum_treatment_own"),
        ):
            if group:
                self.add(
                    _node(
                        node_id,
                        S_SUMMARY,
                        # A long list keeps to names (the doses are in the medicine section) so it stays easy to read.
                        _sentence(f"{lead} {join([c.phrase if len(group) <= 3 else c.name for c in group])}"),
                        "patient_fact",
                        [x for c in group for x in c.evidence],
                        meta={"role": "treatment"},
                    )
                )

    # ═══ 2. what the records show ═══
    def records(self) -> None:
        measures: list[NormalizedFact] = []
        for f in self.rec:
            if f.category in ("measurement", "vital_sign"):
                measures.append(f)
            elif f.category == "imaging_finding":
                if f.fact_id in self._key_finding_ids:
                    continue  # already the headline of the summary
                self.add(
                    _node(
                        f"fact_{f.fact_id}",
                        S_RECORDS,
                        _sentence(f"Your imaging report states: {lower_first(f.label)}{_when(f)}"),
                        "patient_fact",
                        [ev(f.fact_id)],
                        meta={"role": "imaging_report"},
                    )
                )
            elif f.category in _RECORD_VERBS:
                self.add(
                    _node(
                        f"fact_{f.fact_id}",
                        S_RECORDS,
                        # "Proposed treatment: chemotherapy" under "A recommendation in your records:" says it twice.
                        _sentence(f"{_RECORD_VERBS[f.category]}: {_PLAN_PREFIX.sub('', f.label)}{_when(f)}"),
                        "patient_fact",
                        [ev(f.fact_id)],
                        meta={"role": "record_statement"},
                    )
                )
        # Symptoms, conditions, medicines and tests have their own sections; the summary names the symptoms and
        # conditions, so they are not repeated here.
        if measures:
            parts = [f"{lower_first(f.label)} {_value(f)}".strip() for f in measures]
            self.add(
                _node(
                    "sum_measurements",
                    S_RECORDS,
                    _sentence(f"Measurements in your records: {'; '.join(parts)}"),
                    "patient_fact",
                    [ev(f.fact_id) for f in measures],
                )
            )
        for c in self.ctx.conflicts:
            high = c.kind in ("medication", "lab")
            text = _sentence(c.description)
            self.add(
                _node(
                    f"conf_{c.id}",
                    S_RECORDS,
                    text,
                    "interpretation",
                    [ev(x) for x in c.fact_ids],
                    flag="disagreement",
                    priority="high" if high else "medium",
                )
            )
            self.issue(
                "high" if high else "medium",
                text,
                "When records disagree, a doctor needs to say which one is right.",
                [f"conf_{c.id}"],
            )

    # ═══ 3. medicines ═══
    def medicines(self) -> None:
        by_key: dict[str, dict[str, list[tuple[Medication, NormalizedFact]]]] = defaultdict(
            lambda: {"rec": [], "own": []}
        )
        order: list[str] = []
        for m, f in self._medication_facts():
            key = _med_key(m.name)
            if key not in order:
                order.append(key)
            by_key[key]["own" if is_own_description(f.doc_id) else "rec"].append((m, f))
        first_seen = {k: i for i, k in enumerate(order)}
        order.sort(key=lambda k: (0 if by_key[k]["rec"] else 1, first_seen[k]))
        own_names = [m.name for m, f in self._medication_facts() if is_own_description(f.doc_id)]
        registry = cc.load()
        for key in order:
            rec, own = by_key[key]["rec"], by_key[key]["own"]
            m, f = (rec or own)[0]
            source = "both" if rec and own else ("records" if rec else "description")
            m_dose, m_freq = dose_and_frequency(m.dose, m.freq)
            phrase = " ".join(p for p in (m.name, m_dose, m_freq.lower() if m_freq else None) if p)
            evidence = [ev(x.fact_id) for _, x in rec + own]
            missing = [
                label
                for label, present in (
                    ("the reason it is used", m.indication),
                    ("the dose", m_dose),
                    ("how often it is taken", m_freq),
                    ("how long it has been taken", m.duration),
                )
                if not present
            ]
            related: list[str] = []
            absent: list[str] = []
            for tid in cc.monitoring_for(m.name):
                info = registry.tests[tid]
                row = next((r for r in self.test_rows if r.tid == tid), None)
                if row is not None:
                    related.append(f"{cap(info.short)}: {row.result}")
                else:
                    absent.append(tid)
                    related.append(f"{cap(info.short)}: not in your records")
            concerns: list[str] = []
            safety: list[str] = []  # only the serious kinds count toward a "potential safety concern" outcome
            first_word = text_key(m.name).split(" ")[0]
            for r in self.reports:
                for c in medication_concerns(r):
                    stmt = str(c.get("statement", ""))
                    if stmt and first_word in stmt.lower() and not any(similar(stmt, x) for x in concerns):
                        concerns.append(stmt)
                        if c.get("kind") in _HIGH_CONCERNS:
                            safety.append(stmt)
            conflict = any(c.kind == "medication" and f.fact_id in c.fact_ids for c in self.ctx.conflicts)
            card = MedCard(
                id=f"med_{m.fact_ref}",
                name=m.name,
                phrase=phrase,
                source=source,
                evidence=evidence,
                missing=missing,
                absent_tests=absent,
                reason=m.indication,
                dose=m_dose,
                freq=m_freq,
                fact=f.fact_id,
                conflict=conflict,
            )
            self.med_cards.append(card)
            not_written = "Not written in your records"
            meta = {
                "medicine": m.name,
                "dose": m_dose or not_written,
                "frequency": m_freq or not_written,
                "duration": m.duration or not_written,
                "reason": m.indication or not_written,
                "reason_documented": "yes" if m.indication else "no",
                "from": source,
                "quote": f.snippet,
                "missing": "; ".join(missing)
                if missing
                else "Nothing further is missing about this medicine.",
                "related_results": "; ".join(related)
                if related
                else "No usual follow-up test is on Agent Jenny's background list for this medicine.",
            }
            if concerns:
                meta["points_raised"] = " ".join(concerns[:2])
            injury = any(
                re.search(r"fractur|injur|sprain|tear|dislocat", plain(f.label), re.I)
                for f in [*self.conditions, *self.symptoms]
            ) or any(
                f.category == "imaging_finding" and re.search(r"fractur", f.label, re.I)
                for f in self.facts.values()
            )
            response = medication_response.assess(
                start=m.start or _detail_start(f),
                indication=m.indication,
                facts=list(self.facts.values()),
                safety_statements=safety,
                conflicting=conflict,
                injury_context=injury,
            )
            meta["response"] = response.label
            meta["response_code"] = response.outcome
            if response.basis:
                meta["response_basis"] = " ".join(response.basis)
            if response.limitation:
                meta["response_limit"] = response.limitation
            meta["response_note"] = medication_response.DISCLAIMER
            if source == "records" and own_names:
                meta["note"] = "You did not mention this medicine in your own description."
            if source == "description":
                meta["note"] = "You mention this medicine, but it is not in your uploaded records."
            self.add(_node(card.id, S_MEDICINES, _sentence(phrase), "patient_fact", evidence, meta=meta))
        rx_uploaded = "prescription" in self.ctx.unreadable_kinds or any(
            d.type == "prescription" for d in self.ctx.documents
        )
        if rx_uploaded and not any(c.source in ("records", "both") for c in self.med_cards):
            # A prescription was uploaded but no medicine could be confirmed from it: say so; never "none prescribed".
            self.add(
                _node(
                    "med_unread",
                    S_MEDICINES,
                    "A prescription was uploaded, but its medicine names, doses and timings could not be read with certainty, so whether the medicines are safe or helping cannot be assessed yet.",
                    "interpretation",
                    [],
                    flag="uncertain",
                )
            )
            self.issue(
                "high",
                "The medicines on your prescription could not be read clearly.",
                "Please upload a clearer photo, or ask your doctor or pharmacist to confirm what was prescribed.",
                ["med_unread"],
            )
        if not self.med_cards and not rx_uploaded and self._says_prescribed():
            # Medicines were prescribed according to the records or the person, but no prescription is available: the
            # medicines cannot be identified, so nothing about their safety or effect is judged, and "none were
            # prescribed" is never said.
            self.add(
                _node(
                    "med_unlisted",
                    S_MEDICINES,
                    "You say a doctor prescribed medicines. No prescription is in your records, so the medicines "
                    "and doses cannot be identified. Their safety, interactions and effect cannot be assessed "
                    "yet. Your prescriber or pharmacist can confirm what you were given.",
                    "interpretation",
                    [x for x in (self.nodes_ids_for_prescribed())],
                    flag="uncertain",
                )
            )
            self.issue(
                "medium",
                "The medicines you were prescribed are not identified in your records.",
                "Without the prescription, their safety, interactions and effect cannot be reviewed.",
                ["med_unlisted"],
            )
        unlisted = [c for c in self.med_cards if c.source == "records"]
        if own_names and unlisted:
            names = join([c.name for c in unlisted])
            self.add(
                _node(
                    "disc_medicines",
                    S_RECORDS,
                    _sentence(
                        f"In your own description you name {join(own_names)}. Your records also list {names}"
                    ),
                    "interpretation",
                    [x for c in unlisted for x in c.evidence],
                    flag="disagreement",
                )
            )
            self.issue(
                "medium",
                _sentence(f"Your records list {names}, which you did not mention in your own description"),
                "A doctor should confirm which medicines you really take.",
                ["disc_medicines"],
            )
        noreason = [c for c in self.med_cards if not c.reason]
        if noreason:
            self.issue(
                "medium",
                _sentence(f"No reason is written in your records for {join([c.name for c in noreason])}"),
                "Without a written reason, it is hard to judge whether each medicine is still the right one.",
                [x for c in noreason for x in c.evidence],
            )
        for card in self.med_cards:
            if card.conflict:
                self.issue(
                    "high",
                    _sentence(f"Your records give different details for {card.name}"),
                    "Different doses or timings in the records need a doctor's answer.",
                    card.evidence,
                )

    def _document_date(self, fact: NormalizedFact) -> str:
        """The sample or report date written in the same document, for a result whose own row carries none. Only
        when the document states exactly one such date: the date is shown as the document's, never as the row's."""
        found = {
            f.date.text
            for f in self.facts.values()
            if f.doc_id == fact.doc_id
            and f.category == "encounter"
            and f.date.text
            and _SAMPLE_DATE.search(f.label)
        }
        return f"{found.pop()} (the sample date written in the same document)" if len(found) == 1 else ""

    # ═══ 4. tests ═══
    def tests(self) -> None:
        inv = self.case.investigations
        registry = cc.load()
        med_names = [m.name for m, _ in self._medication_facts()]
        hidden: list[str] = []
        injury_context = any(
            _INJURY.search(f.label)
            for f in [*self.conditions, *(x for x in self.facts.values() if x.category == "history")]
        )
        symptom_groups: list[str] = []
        for f in self.symptoms:
            symptom_groups += cc.symptom_groups_of(f.label)
        self.symptom_groups = list(dict.fromkeys(symptom_groups))
        for kind, items in (
            ("lab", inv.labs),
            ("imaging", inv.imaging),
            ("heart tracing", inv.ecg),
            ("pathology", inv.pathology),
        ):
            for it in items:
                fact = self.facts.get(it.fact_ref)
                if fact is None or is_own_description(fact.doc_id):
                    continue
                result = " ".join(p for p in (it.value, it.impression or it.diagnosis) if p) or (
                    "No result is written in the record"
                )
                tid = cc.match_test(it.name)
                info = registry.tests.get(tid) if tid else None
                if tid:
                    self.present_tests.add(tid)
                why = info.role if info else "The records do not say why this was done."
                linked = list(
                    dict.fromkeys(
                        n
                        for n in med_names
                        if info and set(cc.medicine_groups_of(n)) & set(info.reviewed_with)
                    )
                )
                sym = [s for s in (info.symptoms if info else []) if s in self.symptom_groups]
                condition_words = {
                    w for c in self.conditions for w in text_key(c.label).split() if len(w) > 3
                }
                about_condition = bool(condition_words & set(text_key(it.name).split()))
                # A relation is stated ONLY when the case supports it (a documented medicine, a described symptom or a
                # documented condition). Never a generic association from a background list.
                relation = None
                if linked and info:
                    relation = f"Doctors look at it when they review {join(linked)}. {info.why_for_treatment}"
                elif sym and info:
                    relation = f"You describe {join([_sym_label(s) for s in sym])}. {info.why_for_treatment}"
                # A symptom-only link is NOT enough when the symptoms have a documented injury behind them: a normal
                # blood count or kidney value in the same packet as a finger fracture says nothing about the fracture
                # and is not explained. Without an injury the symptom link stands (tiredness and a haemoglobin).
                if sym and info and not linked and injury_context:
                    relation = None
                relevant = bool(it.flag) or relation is not None or about_condition
                meta = {
                    "test": it.name,
                    "result": result,
                    "date": it.date or self._document_date(fact) or "No date in the records",
                    "why": why,
                    "quote": fact.snippet,
                    "kind": kind,
                }
                if relation is not None:
                    meta["relation"] = relation
                if it.reference_range:
                    meta["reference_range"] = it.reference_range
                # The value and unit exactly as the document states them, so a chart can plot a number without
                # re-parsing prose. Never filled in when the document does not state them.
                if it.value:
                    meta["value"] = it.value
                if it.unit:
                    meta["unit"] = it.unit
                if it.flag:
                    meta["marked"] = f"The document marks this result as {it.flag}."
                    self.issue(
                        "high",
                        _sentence(f"Your records mark {it.name} ({result}) as {it.flag}"),
                        "A result the document itself marks as outside the usual range is worth asking about.",
                        [f"test_{it.fact_ref}"],
                    )
                if kind == "imaging":
                    continue  # an imaging report is a finding (section 2), not a result row with a number
                self.test_rows.append(TestRow(tid, result, it.name, it.fact_ref, relevant))
                if not relevant:
                    hidden.append(ev(it.fact_ref))
                    continue  # an unrelated laboratory result is not shown or explained in the patient's report
                self.add(
                    _node(
                        f"test_{it.fact_ref}",
                        S_TESTS,
                        _sentence(f"{it.name}: {result}"),
                        "patient_fact",
                        [ev(it.fact_ref)],
                        meta=meta,
                    )
                )
        if hidden:
            many = len(hidden) > 1
            self.add(
                _node(
                    "tests_not_shown",
                    S_TESTS,
                    f"{len(hidden)} other test result{'s' if many else ''} in your records "
                    f"{'are' if many else 'is'} not marked by the document as outside the usual range and "
                    f"{'are' if many else 'is'} not linked to your current problem, so "
                    f"{'they are' if many else 'it is'} not explained here. The documents are still part of your "
                    "records.",
                    "interpretation",
                    hidden,
                    meta={"role": "tests_not_shown"},
                )
            )
        measures = [f for f in self.rec if f.category in ("measurement", "vital_sign")]
        if measures:
            info = registry.tests["body_size"]
            result = "; ".join(f"{lower_first(f.label)} {_value(f)}".strip() for f in measures)
            self.present_tests.add("body_size")
            for f in measures:
                tid = cc.match_test(f.label)
                if tid:
                    self.present_tests.add(tid)
            self.add(
                _node(
                    "test_measurements",
                    S_TESTS,
                    _sentence(f"Measurements: {result}"),
                    "patient_fact",
                    [ev(f.fact_id) for f in measures],
                    meta={
                        "test": "Height, weight and BMI",
                        "result": result,
                        "date": "No date in the records",
                        "why": info.role,
                        "relation": info.why_for_treatment,
                        "quote": measures[0].snippet,
                        "kind": "measurement",
                    },
                )
            )

    # ═══ 5. missing information ═══
    def missing(self) -> None:
        registry = cc.load()
        slots: dict[str, GapSlot] = {}

        def slot(key: str, display: str, tid: str | None) -> GapSlot:
            if key not in slots:
                if tid is None:
                    # The same thing asked for in different words by another perspective is ONE gap.
                    for other in slots.values():
                        if other.tid is None and near_duplicate(other.display, display):
                            return other
                slots[key] = GapSlot(display=display, tid=tid)
            return slots[key]

        for r in self.reports:
            for m in r.missing_info:
                tid = cc.match_test(m.item)
                if tid and tid in self.present_tests:
                    continue
                s = slot(
                    tid or text_key(m.item),
                    registry.tests[tid].name if tid else m.item.strip().rstrip("."),
                    tid,
                )
                s.whys.append(m.why_it_matters)
                s.raisers.append(r.name)
                s.mandatory = s.mandatory or r.priority == "mandatory"
                s.ids.append(f"miss_{r.specialist}_{m.id}")
        for card in self.med_cards:
            for tid in card.absent_tests:
                if tid in self.present_tests:
                    continue
                s = slot(tid, registry.tests[tid].name, tid)
                s.meds.append(card.name)
                s.ids.append(f"gapmon_{card.fact}_{tid}")
                s.source.append(card.id)
                s.whys.append(registry.tests[tid].why_for_treatment)
        # Every candidate is built first, then ranked and capped (see the end of this method).
        pending: list[
            tuple[tuple[int, ...], JourneyNode, tuple[Priority, str, str, list[str]] | None, bool]
        ] = []
        for order, s in enumerate(slots.values()):
            info = registry.tests[s.tid] if s.tid else None
            meds = list(dict.fromkeys(s.meds))
            raisers = list(dict.fromkeys(s.raisers))
            whys = [w for w in s.whys if w]
            why = whys[0] if whys else "It could change how your doctor reads the rest of your records."
            if info and not meds:
                meds = [
                    c.name
                    for c in self.med_cards
                    if set(cc.medicine_groups_of(c.name)) & set(info.reviewed_with)
                ]
            sym = [x for x in (info.symptoms if info else []) if x in self.symptom_groups]
            if meds:
                decision = f"Your doctor's review of {join(meds)}: whether it still suits you."
            elif sym:
                decision = f"How your doctor understands {join([_sym_label(x) for x in sym])}."
            else:
                decision = "How completely your doctor can review your case."
            lead = f"{s.display}: not found in your records"
            if meds and not raisers:
                lead += f". Doctors usually look at it when they review {join(meds)}"
            node_id = (
                f"j_{s.ids[0]}"
                if s.ids and s.ids[0].startswith("miss_")
                else f"gap_{text_key(s.tid or s.display).replace(' ', '_')[:40]}"
            )
            derived = [i for i in s.ids if not i.startswith("gapmon_")] + s.source
            priority: Priority = "medium" if (meds or len(raisers) >= 2) else "low"
            short = info.short if info else lower_first(s.display)
            plural = info.plural if info else is_plural_noun_phrase(short)
            node = _node(
                node_id,
                S_MISSING,
                _sentence(lead),
                "interpretation",
                derived,
                flag="missing",
                priority=priority,
                meta={
                    "item": s.display,
                    "short": short,
                    "why": why,
                    "decision": decision,
                    # A listed test reads "Has my HbA1c been checked recently...". A free-text item from a
                    # perspective ("details regarding the type of procedure") does not fit "my ...", so it is
                    # asked about in words that fit any noun phrase.
                    "question": (
                        f"{'Have' if plural else 'Has'} my {short} been checked recently, "
                        "and what did it show?"
                        if info
                        else f"Is this available, and what does it show: {short}?"
                        if is_sentence_like(short)
                        else f"I could not find {short} in my records. "
                        + (
                            "Are they available, and what do they show?"
                            if plural
                            else "Is it available, and what does it show?"
                        )
                    ),
                    "raised_by": join(raisers) if raisers else "A review of your medicines",
                },
            )
            are = "are" if plural else "is"
            if re.match(
                r"(?i)(an?|the|any|some)\s", short
            ):  # "a physical examination ..." is not "Your a ..."
                lead_in = (
                    f"Not in your records: {short}"  # a comma inside the item would break "X, for Y is not in ..."
                    if "," in short
                    else f"{short[0].upper()}{short[1:]} {are} not in your records"
                )
            else:
                lead_in = (
                    f"Not in your records: {short}"  # a comma inside the item would break "X, for Y is not in ..."
                    if "," in short
                    else f"Your {short} {are} not in your records"
                )
            issue = (priority, _sentence(lead_in), why, [node_id])
            # Rank: what the plan marked mandatory, what a medicine needs watched, what several perspectives
            # raised, then priority, then the order they were first raised in.
            rank = (
                0 if s.mandatory else 1,
                0 if meds else 1,
                -len(raisers),
                _PRIORITY_ORDER[priority],
                order,
            )
            pending.append((rank, node, issue, False))
        for i, g in enumerate(self.case.missing_information):
            low = g.item.lower()
            if low.startswith("dates for"):
                # A completeness check, not a clinical gap: it changes no assessment, so it is neither listed as
                # something missing nor turned into a question for a doctor.
                continue
            shown, ask = g.item, f"Where in my records is this written: {lower_first(g.item)}?"
            decision, priority = "How your results fit together in time.", "low"
            if mt := re.match(r"the documented purpose of: (.+)", g.item, re.I):
                shown = f"The reason for using {join(_names_of(mt.group(1)))} is not written in your records"
                ask = "What is each of my medicines for, and where is that written in my records?"
                decision, priority = (
                    "Whether each medicine is still the right one for your documented condition.",
                    "medium",
                )
            elif mt := re.match(r"the frequency of: (.+)", g.item, re.I):
                shown = f"How often to take {join(_names_of(mt.group(1)))} is not written in your records"
                ask = "How often should I be taking each of my medicines?"
                decision = "Whether the dose you take matches what was prescribed."
            elif mt := re.match(r"the dose of: (.+)", g.item, re.I):
                shown = f"The dose of {join(_names_of(mt.group(1)))} is not written in your records"
                ask = "What dose of each of my medicines am I meant to be taking?"
                decision = "Whether the dose you take matches what was prescribed."
            elif low.startswith("dates for"):
                shown = g.item.replace("finding(s)", "findings").replace(
                    "1 documented findings", "1 documented finding"
                )
                ask = "Can the missing dates in my records be filled in so my results can be placed in time?"
            elif "could not be read" in low:
                decision, priority = "What those documents might add to your case.", "medium"
                ask = "Could the documents that could not be read be provided in a readable form?"
            node = _node(
                f"cmiss_{i}",
                S_MISSING,
                _sentence(shown),
                "interpretation",
                [],
                flag="missing",
                priority=priority,
                meta={
                    "item": g.item,
                    "short": lower_first(shown),
                    "why": g.why_matters,
                    "decision": decision,
                    "question": ask,
                    "raised_by": "A check of your records",
                },
            )
            # Gaps about unreadable documents always stay; the others compete by priority.
            pending.append(
                (
                    (0 if "could not be read" in low else 2, 1, 0, _PRIORITY_ORDER[priority], 1000 + i),
                    node,
                    None,
                    "could not be read" in low,
                )
            )

        self._add_capped_missing(pending)

        if not self.facts and not self.img_facts:
            self.add(
                _node(
                    "gap_records",
                    S_MISSING,
                    "No medical details could be read from your records or your description",
                    "interpretation",
                    [],
                    flag="missing",
                    priority="high",
                    meta={
                        "item": "Readable medical records",
                        "short": "readable medical records",
                        "why": "Without them, no one can check your medicines, tests or symptoms.",
                        "decision": "Whether a useful review of your case is possible at all.",
                        "question": "Which records do you need from me to review my case?",
                        "raised_by": "A check of your records",
                    },
                )
            )
            self.issue(
                "high",
                "No medical details could be read from your records or your description.",
                "Without them, no one can check your medicines, tests or symptoms.",
                ["gap_records"],
            )

    def _add_capped_missing(
        self,
        pending: list[tuple[tuple[int, ...], JourneyNode, tuple[Priority, str, str, list[str]] | None, bool]],
    ) -> None:
        """Add the ranked missing-information items, at most MAX_MISSING_ITEMS in all, and one closing line naming
        the rest. Image-quality gaps (already added) and unreadable-document gaps are never dropped.

        The order is deterministic: what a mandatory perspective raised, what a medicine needs watched, what
        several perspectives raised, then priority, then the order they came in."""
        already = sum(1 for n in self.nodes if n.section == S_MISSING and n.id.startswith("gap_image_"))
        room = max(0, MAX_MISSING_ITEMS - already)
        ordered = sorted(pending, key=lambda p: p[0])
        keep: list[tuple[tuple[int, ...], JourneyNode, tuple[Priority, str, str, list[str]] | None, bool]] = [
            p for p in ordered if p[3]
        ]
        for p in ordered:
            if not p[3] and len(keep) < room:
                keep.append(p)
        kept_ids = {id(p) for p in keep}
        for p in pending:  # the order they were built in, so the report reads the same way every time
            if id(p) in kept_ids:
                self.add(p[1])
                if p[2] is not None:
                    self.issue(*p[2])
        # Anything beyond the cap is not listed: a long list of absent details does not help the person.

    # ═══ 6. symptoms and treatment ═══
    def symptoms_and_treatment(self) -> None:
        sym_ids = [ev(f.fact_id) for f in self.symptoms]
        if self.symptoms:
            self.add(
                _node(
                    "rel_symptoms",
                    S_SYMPTOMS,
                    _sentence(
                        "Your symptoms, in your records or your own description: "
                        + join(
                            [
                                plain(([f for f in g if is_own_description(f.doc_id)] or g)[0].label)
                                for g in group_by_meaning(self.symptoms, lambda f: f.label)
                            ]
                        )
                    ),
                    "patient_fact",
                    sym_ids,
                )
            )
        cond_ids = [ev(f.fact_id) for f in self.conditions]
        listed = [c for c in self.med_cards if c.source != "description"] or self.med_cards
        med_ids = [x for c in listed for x in c.evidence]
        with_reason = [c for c in listed if c.reason]
        for c in with_reason:
            self.add(
                _node(
                    f"rel_reason_{c.fact}",
                    S_SYMPTOMS,
                    _sentence(f"Your records give “{c.reason}” as the reason for {c.name}"),
                    "patient_fact",
                    c.evidence,
                )
            )
        if listed and len(with_reason) < len(listed):
            cond = [plain(f.label) for f in self.conditions]
            lead = f"You describe {join(cond)}. " if cond else ""
            unexplained = [c for c in listed if not c.reason]
            what = "what each one is for" if len(unexplained) > 1 else "what it is for"
            tail = " So they do not show which medicine is for which condition." if cond else ""
            self.add(
                _node(
                    "rel_none",
                    S_SYMPTOMS,
                    f"{lead}Your records list {join([c.name for c in listed])}. "
                    f"They do not say {what}.{tail}",
                    "interpretation",
                    med_ids + cond_ids + sym_ids,
                    flag="uncertain",
                    priority="medium",
                )
            )
        if self.symptoms and listed:
            self.add(
                _node(
                    "rel_cannot",
                    S_SYMPTOMS,
                    "Your records alone cannot show whether your symptoms fit your treatment. "
                    "They cannot show whether another cause should be considered. A doctor needs to look at this.",
                    "interpretation",
                    sym_ids + med_ids,
                    flag="uncertain",
                    priority="medium",
                )
            )
            self.issue(
                "medium",
                "Your records do not show whether your symptoms fit your current treatment.",
                "Only a doctor who examines you can judge this.",
                ["rel_cannot"],
            )
        if self.symptoms and not listed:
            said_prescribed = self._says_prescribed()
            if said_prescribed:
                # The records themselves say medicines were prescribed: "no medicine" would be false. What is missing
                # is the prescription, so the medicines (and their doses) cannot be identified or reviewed.
                text = (
                    "You say a doctor prescribed medicines after the injury. The prescription is not in your "
                    "records. So we cannot tell which medicines you were given, or whether they suit you or help, "
                    "until it is available."
                )
            else:
                text = (
                    "No medicine is listed in your records, so there is no treatment here to compare your "
                    "symptoms with. A doctor needs to look at what could explain them."
                )
            self.add(
                _node(
                    "rel_notreatment",
                    S_SYMPTOMS,
                    text,
                    "interpretation",
                    sym_ids,
                    flag="uncertain",
                    priority="medium",
                    meta={"prescribed_but_unlisted": "yes" if said_prescribed else "no"},
                )
            )
        registry = cc.load()
        for row in self.test_rows:
            if not row.tid or not row.shown:
                continue
            sym = [s for s in registry.tests[row.tid].symptoms if s in self.symptom_groups]
            if sym:
                self.add(
                    _node(
                        f"rel_test_{row.fact}",
                        S_SYMPTOMS,
                        _sentence(
                            f"{row.name} ({row.result}) is a result doctors look at when a person has "
                            f"{join([_sym_label(s) for s in sym])}. This is general background; "
                            "the records do not say how it relates to your symptoms"
                        ),
                        "interpretation",
                        [ev(row.fact), *sym_ids],
                        flag="uncertain",
                    )
                )
        for f in self.facts.values():
            if f.category in ("recommendation", "treatment_history"):
                label = lower_first(_PLAN_PREFIX.sub("", f.label))
                if f.category == "treatment_history":
                    # What was done, in the person's or the record's words: not "the plan".
                    own = is_own_description(f.doc_id)
                    text = f"{'You say' if own else 'Your records say'} that treatment was given: {plain(label)}{_when(f)}"
                else:
                    text = f"The plan in your records is {label}{_when(f)}"
                self.add(
                    _node(
                        f"rel_plan_{f.fact_id}",
                        S_SYMPTOMS,
                        _sentence(text),
                        "patient_fact",
                        [ev(f.fact_id)],
                    )
                )
        if listed:
            gaps = [c.name for c in listed if c.missing]
            count = {1: "one medicine", 2: "two medicines", 3: "three medicines"}.get(
                len(listed), f"{len(listed)} medicines"
            )
            detail = " For each one, some details are missing." if gaps else ""
            self.add(
                _node(
                    "rel_treatment",
                    S_SYMPTOMS,
                    f"Your records list {count}: {join([c.name for c in listed])}.{detail} "
                    "Ask your doctor what evidence supports each medicine and its dose.",
                    "interpretation",
                    med_ids,
                    priority="medium",
                )
            )

    # ═══ 7. specialists ═══
    def specialists(self) -> list[SpecialistOutcome]:
        outcomes = classify_all(
            self.reports,
            self.inp.unavailable,
            dict(self.inp.names),
            self.removed,
            data_available=bool(self.facts) or bool(self.img_facts),
        )
        by_outcome: dict[str, list[SpecialistOutcome]] = defaultdict(list)
        for o in outcomes:
            by_outcome[o.outcome].append(o)
        counts = {k: len(v) for k, v in by_outcome.items()}
        ran = [o for o in outcomes if o.outcome != "unable_to_complete"]
        if outcomes:
            self.add(
                _node(
                    "spec_counts",
                    S_SPECIALISTS,
                    f"{len(outcomes)} reviews were asked and {len(ran)} completed. "
                    f"{counts.get('material_concern', 0)} raised a material concern, "
                    f"{counts.get('discussion_point', 0)} raised a point to discuss, "
                    f"{counts.get('needs_information', 0)} needed more information, "
                    f"{counts.get('no_material_concern', 0)} found nothing to raise and "
                    f"{counts.get('unable_to_complete', 0)} could not be completed.",
                    "interpretation",
                    [r.id for r in self.reports][:50],
                    meta={k: str(v) for k, v in counts.items()}
                    | {"asked": str(len(outcomes)), "completed": str(len(ran))},
                )
            )
        # Meaningful findings: interpretations (not repeated record facts), merged across perspectives.
        image_fact_ids = {i.fact_id for i in self.img_facts}
        merged: list[tuple[str, int, list[str], list[str]]] = []  # text, importance rank, names, ids
        for r in self.reports:
            for f in interpretations(r, self.removed):
                if unsupported_image_statement(f.statement) or (
                    set(f.fact_refs) & image_fact_ids and definitive_claim(f.statement)
                ):
                    # A photograph or scan cannot support a diagnosis or a certainty: the statement stays in the
                    # specialist's own record but is not shown as a finding.
                    self.drop_image_claim(f.statement)
                    continue
                pid = f"persp_{r.specialist}_{f.id}"
                rank = {"high": 0, "medium": 1, "low": 2}[f.importance]
                restated = self._restated_record_node(f.statement, strict=rank == 0)
                if restated is not None:
                    # Only repeats what the records section already says ("The patient is taking X, Y and Z"):
                    # it adds no finding. Its source is kept on that entry, so it stays traceable, not lost.
                    self.nodes[self.nodes.index(restated)] = restated.model_copy(
                        update={"derived_from": [*restated.derived_from, pid]}
                    )
                    continue
                hit = next((i for i, m in enumerate(merged) if similar(m[0], f.statement)), None)
                if hit is None:
                    merged.append((f.statement, rank, [r.name], [pid]))
                else:
                    t, rk, ns, ids = merged[hit]
                    merged[hit] = (t, min(rk, rank), [*ns, r.name], [*ids, pid])
        # Near-duplicate HIGH-importance groups say the same thing in different words: they become one group (every
        # id is kept), so the list of important points stays short without losing any.
        high_groups: list[tuple[str, int, list[str], list[str]]] = []
        for group in (m for m in merged if m[1] == 0):
            twin = next((i for i, h in enumerate(high_groups) if near_duplicate(h[0], group[0])), None)
            if twin is None:
                high_groups.append(group)
            else:
                t, rk, ns, ids = high_groups[twin]
                high_groups[twin] = (t, rk, [*ns, *group[2]], [*ids, *group[3]])
        rest = [m for m in merged if m[1] != 0]
        rest.sort(key=lambda m: (m[1], -len(m[2])))
        high_groups.sort(key=lambda m: -len(set(m[2])))
        # A high-importance point is never dropped. Lower-importance points are capped; if the high ones alone pass
        # a hard ceiling, the overflow is kept in ONE closing line that still carries every id.
        shown_high, overflow = (
            high_groups[:MAX_HIGH_SPECIALIST_FINDINGS],
            high_groups[MAX_HIGH_SPECIALIST_FINDINGS:],
        )
        shown = [
            *shown_high,
            *rest[: max(MIN_OTHER_SPECIALIST_FINDINGS, MAX_SPECIALIST_FINDINGS - len(high_groups))],
        ]
        for text, rank, names, ids in shown:
            names = list(dict.fromkeys(names))
            priority: Priority = ("high", "medium", "low")[rank]
            self.add(
                _node(
                    f"j_{ids[0]}",
                    S_SPECIALISTS,
                    _sentence(text),
                    "interpretation",
                    ids,
                    priority=priority,
                    meta={
                        "by": join(names),
                        "outcome": "material_concern" if rank == 0 else "discussion_point",
                    },
                )
            )
            if (
                rank == 0
            ):  # lower-rated points stay in the specialist section; only a material concern is also an issue
                self.issue(priority, _sentence(text), f"Raised by {join(names)}.", [f"j_{ids[0]}"])
        if overflow:
            over_names = list(dict.fromkeys(n for g in overflow for n in g[2]))
            over_ids = [i for g in overflow for i in g[3]]
            self.add(
                _node(
                    "spec_more_high",
                    S_SPECIALISTS,
                    _sentence(
                        f"{len(overflow)} more important {'point was' if len(overflow) == 1 else 'points were'} "
                        f"also raised by {join(over_names)}; they are in the perspectives' own records"
                    ),
                    "interpretation",
                    over_ids,
                    priority="high",
                    meta={"by": join(over_names), "outcome": "material_concern"},
                )
            )
        # Medicine concerns (evidence-checked by contract) from any perspective.
        seen: list[str] = []
        for r in self.reports:
            for c in medication_concerns(r):
                stmt = str(c.get("statement", ""))
                if not stmt or any(similar(stmt, x) for x in seen):
                    continue
                seen.append(stmt)
                high = c.get("kind") in _HIGH_CONCERNS
                refs = c.get("fact_refs")
                node_id = f"medconcern_{r.specialist}_{c.get('id')}"
                self.add(
                    _node(
                        node_id,
                        S_SPECIALISTS,
                        _sentence(stmt),
                        "interpretation",
                        [ev(x) for x in refs if isinstance(x, str)] if isinstance(refs, list) else [],
                        priority="high" if high else "medium",
                        meta={"by": r.name, "outcome": "material_concern" if high else "discussion_point"},
                    )
                )
                if high:
                    self.issue("high", _sentence(stmt), f"Raised by {r.name}.", [node_id])
        # Disagreements between perspectives are kept, never settled. Two perspectives that report the same conflict
        # make one entry.
        if self.inp.cross:
            seen_topics: list[str] = []
            med_names = [m.name for m in self.ctx.case.medications]
            # Conflicts already shown (in the records section or above): a reviewer's restatement of one is no news.
            shown_conflicts: list[str] = [c.description for c in self.ctx.conflicts]
            for row in self.inp.cross.rows:
                if row.relationship not in ("disagreement", "medication_conflict"):
                    continue
                reported = row.id.startswith(("mx_con_", "mx_med_"))
                if reported and restates(row.topic, shown_conflicts, med_names):
                    continue
                if any(similar(row.topic, t) or near_duplicate(row.topic, t) for t in seen_topics):
                    continue
                if row.id.startswith("mx_rec_") and any(
                    r2.id.startswith("mx_con_") and set(r2.item_ids) & set(row.item_ids)
                    for r2 in self.inp.cross.rows
                ):
                    continue  # the reported contradiction below already covers this record fact
                seen_topics.append(row.topic)
                if reported:
                    shown_conflicts.append(row.topic)
                high = row.relationship == "medication_conflict"
                topic = row.topic.strip().rstrip(".")
                already = any(
                    set(row.item_ids) & set(c.fact_ids) or similar(topic, c.description)
                    for c in self.ctx.conflicts
                )
                if already and row.relationship == "disagreement" and row.id.startswith("mx_rec_"):
                    # The same conflict is already shown once in the records section; repeating it per
                    # medicine adds length, not information. The cross-review row itself is untouched.
                    continue
                self.add(
                    _node(
                        f"j_{row.id}",
                        S_SPECIALISTS,
                        _sentence(
                            f"A review found a conflict in your records: {lower_first(topic)}. Both views are kept"
                            if reported
                            else f"The reviews differ: {lower_first(topic)}. Both views are kept"
                        ),
                        "interpretation",
                        [row.id],
                        flag="disagreement",
                        priority="high" if high else "medium",
                        meta={"outcome": "disagreement", "topic": topic},
                    )
                )
                if not already:  # a conflict in the records is already an issue of its own
                    self.issue(
                        "high" if high else "medium",
                        _sentence(
                            f"A review found a conflict in your records: {lower_first(topic)}"
                            if reported
                            else f"The reviews differ: {lower_first(topic)}"
                        ),
                        "Agent Jenny does not choose between them; ask a doctor to explain.",
                        [f"j_{row.id}"],
                    )
        quiet = by_outcome.get("no_material_concern", [])
        if quiet:
            self.add(
                _node(
                    "spec_quiet",
                    S_SPECIALISTS,
                    _sentence(f"{len(quiet)} reviews found nothing to raise from the information available"),
                    "interpretation",
                    [o.report_id for o in quiet if o.report_id][:50],
                    meta={"names": join([o.name for o in quiet]), "outcome": "no_material_concern"},
                )
            )
        needs = by_outcome.get("needs_information", [])
        if needs:
            self.add(
                _node(
                    "spec_needs",
                    S_SPECIALISTS,
                    _sentence(f"{len(needs)} reviews needed more information before they could judge"),
                    "interpretation",
                    [o.report_id for o in needs if o.report_id][:50],
                    flag="missing",
                    meta={"names": join([o.name for o in needs]), "outcome": "needs_information"},
                )
            )
        return outcomes

    # ═══ the Interim Doctor: its own first-pass findings, and where the specialists differ from it ═══
    def interim_doctor(self) -> None:
        a, c = self.inp.interim_assessment, self.inp.interim_comparison
        by = "Interim Doctor (AI, independent first pass)"
        if a is not None and a.status == "ok" and a.assessment is not None:
            for f in a.assessment.findings[:MAX_INTERIM_FINDINGS]:
                kind = "patient_fact" if f.kind == "record_fact" and f.fact_refs else "interpretation"
                self.add(
                    _node(
                        f"idoc_ind_{f.id}",
                        S_SPECIALISTS,
                        _sentence(f.text),
                        kind,
                        f.fact_refs,
                        flag="uncertain" if f.kind == "limitation" else None,
                        meta={"by": by, "stage": "independent"},
                    )
                )
            for n, w in enumerate(a.assessment.warning_signs[:MAX_INTERIM_FINDINGS], 1):
                self.add(
                    _node(
                        f"idoc_warn_{n}",
                        S_SPECIALISTS,
                        _sentence(w.text),
                        "interpretation",
                        w.fact_refs,
                        priority="high" if w.urgency != "routine" else "medium",
                        meta={"by": by, "stage": "independent", "urgency": w.urgency},
                    )
                )
        if c is None:
            return
        not_done = [e for e in c.execution if e.status != "completed"]
        if not_done:
            self.add(
                _node(
                    "idoc_exec_status",
                    S_SPECIALISTS,
                    f"{len(c.execution) - len(not_done)} of {len(c.execution)} specialist reviews finished. "
                    f"The other {len(not_done)} did not finish, so they are not counted as reviews.",
                    "interpretation",
                    [],
                    flag="uncertain",
                    meta={
                        "by": "Review status",
                        "stage": "execution",
                        "names": "; ".join(e.name for e in not_done),
                    },
                )
            )
        if c.status != "ok" or c.comparison is None:
            if c.status != "ok":
                self.add(
                    _node(
                        "idoc_unreconciled",
                        S_SPECIALISTS,
                        "The Interim Doctor could not finish comparing the specialist findings with its own "
                        "assessment, so that comparison is missing from this report.",
                        "interpretation",
                        [],
                        flag="uncertain",
                        meta={"by": "Review status", "stage": "comparison"},
                    )
                )
            return
        if c.items_unreconciled:
            self.add(
                _node(
                    "idoc_unreconciled",
                    S_SPECIALISTS,
                    f"The Interim Doctor compared all but {c.items_unreconciled} specialist findings with its own "
                    "assessment; those were not compared.",
                    "interpretation",
                    [],
                    flag="uncertain",
                    meta={"by": "Review status", "stage": "comparison"},
                )
            )
        shown = {i.id: i for i in (self.inp.synthesis.items if self.inp.synthesis else [])}
        tally = Counter(s.stance for s in c.comparison.stances)
        if c.comparison.stances:
            self.add(
                _node(
                    "idoc_stance_summary",
                    S_SPECIALISTS,
                    f"The Interim Doctor compared {len(c.comparison.stances)} specialist findings with its own "
                    f"assessment: {tally.get('agrees', 0)} agreed, {tally.get('partially_agrees', 0)} partly agreed, "
                    f"{tally.get('disagrees', 0)} disagreed, {tally.get('unsupported_by_evidence', 0)} went beyond "
                    f"the evidence and {tally.get('insufficient_information', 0)} lacked enough information.",
                    "interpretation",
                    [],
                    meta={"by": "Interim Doctor (AI)", "stage": "comparison"}
                    | {k: str(v) for k, v in tally.items()}
                    | {"total": str(len(c.comparison.stances))},
                )
            )
        for st in c.comparison.stances:
            if st.stance in ("agrees", "partially_agrees") or st.item_id not in shown:
                continue
            self.add(
                _node(
                    f"idoc_stance_{st.item_id}",
                    S_SPECIALISTS,
                    _sentence(f"{shown[st.item_id].text} The Interim Doctor's view: {st.reasoning}"),
                    "interpretation",
                    st.fact_refs,
                    flag="disagreement" if st.stance == "disagrees" else "uncertain",
                    meta={"by": "Interim Doctor (AI)", "stage": "comparison", "stance": st.stance},
                )
            )
        for n, r in enumerate(c.comparison.revisions[:MAX_INTERIM_FINDINGS], 1):
            self.add(
                _node(
                    f"idoc_rev_{n}",
                    S_SPECIALISTS,
                    _sentence(f"{r.text} Reason: {r.reason}"),
                    "interpretation",
                    [],
                    meta={"by": "Interim Doctor (AI)", "stage": "revision"},
                )
            )
        for n, u in enumerate(c.comparison.unresolved[:MAX_INTERIM_FINDINGS], 1):
            self.add(
                _node(
                    f"idoc_open_{n}",
                    S_SAFETY,
                    _sentence(f"{u.text} What could settle it: {u.what_would_resolve}"),
                    "interpretation",
                    [],
                    flag="uncertain",
                    meta={"by": "Interim Doctor (AI)", "stage": "unresolved"},
                )
            )

    # ═══ the reviewer's verified items, placed by what they are ═══
    def reviewed(self) -> None:
        if self.inp.synthesis is None:
            return
        target = {
            "fact": S_RECORDS,
            "interpretation": S_ISSUES,
            "clarification": S_ISSUES,
            "medication": S_ISSUES,
            "disagreement": S_ISSUES,
            "agreement": S_SPECIALISTS,
            "missing": S_MISSING,
            "uncertainty": S_SAFETY,
            "proposal": S_SYMPTOMS,
        }
        image_fact_ids = {i.fact_id for i in self.img_facts}
        # Claims a perspective built on an image: a definitive statement derived from one is refused even when the
        # sentence never says "photo" (an image cannot support a diagnosis or a certainty).
        image_claims = {
            f"cl_{r.specialist}_{f.id}"
            for r in self.reports
            for f in r.findings
            if set(f.fact_refs) & image_fact_ids
        }
        review_missing = 0
        for item in self.inp.synthesis.items:
            section = target.get(item.group)
            if section is None:
                continue
            if unsupported_image_statement(item.text) or (
                set(item.derived_from) & image_claims and definitive_claim(item.text)
            ):
                self.drop_image_claim(item.text)
                continue
            twin = next((n for n in self.nodes if similar(item.text, n.text)), None)
            if twin is None and item.group in ("fact", "missing", "uncertainty"):
                # Said again in other words: fold it into the entry that already says it (its source is kept) so
                # the report states each point once. Only restatements are folded; a new point is never dropped.
                pool_sections = {
                    "fact": (S_SUMMARY, S_RECORDS, S_MEDICINES, S_TESTS, S_SYMPTOMS),
                    "missing": (S_MISSING, S_MEDICINES),
                    "uncertainty": (S_SAFETY,),
                }[item.group]
                pool_nodes = [n for n in self.nodes if n.section in pool_sections]
                if item.group == "missing":
                    twin = next((n for n in pool_nodes if near_duplicate(item.text, n.text)), None)
                if twin is None and covered_by(item.text, [n.text for n in pool_nodes]):
                    twin = next(
                        (
                            n
                            for n in pool_nodes
                            if len(_content_words(item.text) & _content_words(n.text)) >= 2
                        ),
                        pool_nodes[0] if pool_nodes else None,
                    )
            if twin is not None:
                # Already said, in the words of the record: the reviewer's item is kept as a source of that entry,
                # so what it traces to (and the questions about it) stay reachable.
                if (
                    item.group in ("fact", "missing", "uncertainty", "disagreement")
                    and item.id not in twin.derived_from
                ):
                    self.nodes[self.nodes.index(twin)] = twin.model_copy(
                        update={"derived_from": [*twin.derived_from, item.id]}
                    )
                continue
            if item.group == "disagreement" and any(
                n.meta.get("outcome") == "disagreement" for n in self.nodes
            ):
                continue  # kept above, with both views
            if item.group == "fact" and len(item.text.split()) < 4:
                continue
            meta = {"from": "review", "group": item.group}
            if section == S_MISSING:
                review_missing += 1
                if review_missing > MAX_REVIEW_MISSING:
                    # Beyond the first few, further "not in your records" lines are folded into the closing
                    # "N more details" entry (their source ids are kept there).
                    more = next((n for n in self.nodes if n.id == "gap_more"), None)
                    if more is not None:
                        self.nodes[self.nodes.index(more)] = more.model_copy(
                            update={"derived_from": [*more.derived_from, item.id]}
                        )
                        continue
                # A missing item is shown as a card (what, why, what it affects, what to ask): a reviewer's item
                # gets the same fields, worded only from what the reviewer wrote.
                meta |= {
                    "item": item.text.rstrip("."),
                    "short": lower_first(item.text.rstrip(".")),
                    "why": "A review of your records raised this as something that is not there.",
                    "decision": "How completely your doctor can review your case.",
                    "question": f"Is this available, and what does it show: {lower_first(item.text.rstrip('.'))}?",
                    "raised_by": "A review of your records",
                }
            self.add(
                _node(
                    item.id,
                    section,
                    _sentence(item.text),
                    "patient_fact" if item.kind == "patient_fact" else "interpretation",
                    item.derived_from,
                    flag=item.flag,
                    priority=(item.impact or "medium") if section == S_ISSUES else None,
                    meta=meta,
                )
            )

    # ═══ images: what each uploaded image appears to show, kept apart from records and from inference ═══
    def images_section(self) -> None:
        by_image: dict[str, list[NormalizedFact]] = defaultdict(list)
        for f in self.img_facts:
            by_image[self.images[f.doc_id].image_id].append(f)
        ok = [e for e in self.images.values() if e.status == "ok"]
        for e in sorted(self.images.values(), key=lambda x: x.image_id):
            facts = by_image.get(e.image_id, [])
            if e.status == "ok":
                quality = {
                    "adequate": "Image quality is adequate.",
                    "limited": "Image quality is limited, so what can be seen is limited too.",
                    "insufficient": "The image quality is insufficient for reliable assessment.",
                }[e.quality.rating]
                self.add(
                    _node(
                        f"img_{e.image_id}",
                        S_RECORDS,
                        f"{e.image_id} is {_a(e.label)} {e.label}. {quality}",
                        "interpretation",
                        [ev(f.fact_id) for f in facts] or [],
                        flag=None if e.quality.rating == "adequate" else "uncertain",
                        meta={
                            "role": "image",
                            "source_type": "image_observation",
                            "image_id": e.image_id,
                            "image_type": e.image_type,
                            "quality": e.quality.rating,
                        },
                    )
                )
                if e.quality.rating != "adequate":
                    insufficient = e.quality.rating == "insufficient"
                    self.add(
                        _node(
                            f"gap_image_{e.image_id}",
                            S_MISSING,
                            f"A clearer photograph or an in-person look for {e.image_id}",
                            "interpretation",
                            [],
                            flag="missing",
                            priority="medium" if insufficient else "low",
                            meta={
                                "item": f"A clearer image for {e.image_id}",
                                "short": f"a clearer image for {e.image_id}",
                                "why": "The image quality "
                                + ("is insufficient" if insufficient else "is limited")
                                + ", so little or nothing can be said from it.",
                                "decision": "Whether the area can be judged from a photograph at all.",
                                "question": f"Could you look at the area shown in {e.image_id} in person, "
                                "or would a clearer image help?",
                                "raised_by": "A check of your images",
                            },
                        )
                    )
                for f in facts:
                    self.add(
                        _node(
                            f"imgobs_{f.fact_id}",
                            S_RECORDS,
                            _sentence(f.label),
                            "patient_fact",
                            [ev(f.fact_id)],
                            meta={
                                "role": "image_observation",
                                "source_type": "image_observation",
                                "image_id": e.image_id,
                                "image_type": e.image_type,
                                "label": f.label,
                            },
                        )
                    )
            else:
                self.add(
                    _node(
                        f"imgfail_{e.image_id}",
                        S_SAFETY,
                        f"Image analysis could not be completed for {e.image_id}. Specialist review continued "
                        "using the other available case information.",
                        "interpretation",
                        [],
                        flag="uncertain",
                        meta={"role": "image_failed", "image_id": e.image_id},
                    )
                )
                self.add(
                    _node(
                        f"gap_image_{e.image_id}",
                        S_MISSING,
                        f"{e.image_id} could not be analysed",
                        "interpretation",
                        [],
                        flag="missing",
                        priority="medium",
                        meta={
                            "item": f"Analysis of {e.image_id}",
                            "short": f"an analysis of {e.image_id}",
                            "why": "The image could not be read, so nothing in it is part of this report.",
                            "decision": "Whether what the image shows matters to your care.",
                            "question": f"Could the area shown in {e.image_id} be looked at in person?",
                            "raised_by": "A check of your images",
                        },
                    )
                )
        if ok:
            kinds = join([f"{e.image_id} ({e.label})" for e in ok])
            self.add(
                _node(
                    "sum_images",
                    S_SUMMARY,
                    _sentence(f"You uploaded {'an image' if len(ok) == 1 else 'images'}: {kinds}"),
                    "interpretation",
                    [ev(f.fact_id) for f in self.img_facts][:20] or [],
                    meta={"role": "images", "source_type": "image_observation"},
                )
            )
        # What was written against what an image appears to show.
        observed = [
            image_crosscheck.Observation(f.fact_id, self.images[f.doc_id].image_id, f.label)
            for f in self.img_facts
        ]
        for finding in image_crosscheck.crosscheck(self.inp.own_text, observed):
            ids = [ev(x) for x in finding.fact_ids]
            image = join(list(finding.image_ids))
            if finding.kind == "contradiction":
                text = _sentence(
                    f"Your description says there is no {finding.sign}, while {image} appears to show "
                    f"{finding.sign}. The image alone cannot establish what it is, so a clinician should look "
                    "at it in person"
                )
                why = "Two sources differ, and neither is assumed to be right."
                flag, priority = "disagreement", "high"
            elif finding.kind == "appearance":
                # The soft tier: two descriptions that may differ. It never says what the area is, and never
                # that the person is wrong; it only suggests showing it to a doctor.
                text = _sentence(
                    f"Your description says {finding.says}, while {image} appears to show "
                    f"{_a(finding.appearance)} {finding.appearance} area. The image alone cannot show what it "
                    "is, so it is worth showing to a doctor"
                )
                why = "Two descriptions may differ, and neither is assumed to be right."
                flag, priority = "uncertain", "medium"
            else:
                text = _sentence(
                    f"Your description says it is getting worse, and {image} appears to show {finding.sign}. "
                    "These two sources point the same way, which is worth showing to a doctor"
                )
                why = "Two separate sources point the same way; neither shows the cause."
                flag, priority = "uncertain", "medium"
            node_id = f"imgx_{finding.kind}_{finding.sign.replace(' ', '_')}"
            self.add(
                _node(
                    node_id,
                    S_RECORDS,
                    text,
                    "interpretation",
                    ids,
                    flag=flag,
                    priority=priority,
                    meta={
                        "role": "image_crosscheck",
                        "kind": finding.kind,
                        "sign": finding.sign,
                        "image_id": image,
                        "patient_says": finding.patient_sentence,
                        **(
                            {
                                "says": finding.says,
                                "appearance_phrase": f"{_a(finding.appearance)} {finding.appearance} area",
                            }
                            if finding.kind == "appearance"
                            else {}
                        ),
                        "source_type": "image_observation",
                    },
                )
            )
            self.issue(priority, text, why, [node_id])  # type: ignore[arg-type]

    # ═══ 11/12. sources and what cannot be determined ═══
    def sources(self) -> None:
        by_doc: dict[str, list[NormalizedFact]] = defaultdict(list)
        for f in [*self.facts.values(), *self.img_facts]:
            by_doc[f.doc_id].append(f)
        n = 0
        for doc_id, fs in sorted(by_doc.items(), key=lambda kv: (not is_own_description(kv[0]), kv[0])):
            pages = sorted({f.page for f in fs})
            shown = join([str(p) for p in pages])
            if is_own_description(doc_id):
                text = f"Your own description of your case (page {shown})."
            elif doc_id in self.images:
                text = f"Your uploaded image {self.images[doc_id].image_id} (page {shown})."
            else:
                n += 1
                text = f"Your uploaded document {n} ({'page' if len(pages) == 1 else 'pages'} {shown})."
            self.add(
                _node(
                    f"src_{doc_id}",
                    S_SOURCES,
                    text,
                    "patient_fact",
                    [ev(f.fact_id) for f in fs],
                    meta={"doc_id": doc_id, "pages": ", ".join(str(p) for p in pages), "facts": str(len(fs))},
                )
            )

    def uncertainty(self) -> None:
        listed = [c for c in self.med_cards if c.source != "description"] or self.med_cards
        cannot: list[str] = []
        if any(not c.reason for c in listed):
            cannot.append("why each medicine is used")
        if listed:
            cannot.append("whether each dose is right for you")
        if self.symptoms and listed:
            cannot.append("whether your symptoms fit your treatment")
        if cannot:
            self.add(
                _node(
                    "unc_cannot",
                    S_SAFETY,
                    _sentence(f"From your records alone, Agent Jenny cannot tell {join(cannot)}"),
                    "interpretation",
                    [x for c in listed for x in c.evidence] + [ev(f.fact_id) for f in self.symptoms],
                    flag="uncertain",
                )
            )
        read = [e for e in self.images.values() if e.status == "ok"]
        if read:
            self.add(
                _node(
                    "unc_images",
                    S_SAFETY,
                    "An image is described only as it appears. A photograph or a scan cannot show what causes "
                    "what is visible, and Agent Jenny cannot make a diagnosis from one.",
                    "interpretation",
                    [ev(f.fact_id) for f in self.img_facts][:20] or [],
                    flag="uncertain",
                    meta={"role": "image_limits"},
                )
            )
            for e in read:
                for i, text in enumerate(e.limitations[:3], start=1):
                    self.add(
                        _node(
                            f"imglim_{e.image_id}_{i}",
                            S_SAFETY,
                            f"{e.image_id}: {text}",
                            "interpretation",
                            [ev(f.fact_id) for f in self.img_facts if f.doc_id == e.doc_id][:MAX_CITED_FACTS]
                            or [],
                            flag="uncertain",
                            meta={"role": "image_limits", "image_id": e.image_id},
                        )
                    )
        if self.dropped_image_claims:
            self.add(
                _node(
                    "unc_image_claims",
                    S_SAFETY,
                    _sentence(
                        f"{self.dropped_image_claims} "
                        f"{'statement' if self.dropped_image_claims == 1 else 'statements'} about images "
                        "left out, because an image alone cannot support a diagnosis or a certainty"
                    ),
                    "interpretation",
                    [ev(f.fact_id) for f in self.img_facts][:20] or [],
                    flag="uncertain",
                    meta={"role": "image_limits"},
                )
            )
        gaps = [n for n in self.nodes if n.section == S_MISSING]
        if gaps:
            self.add(
                _node(
                    "unc_missing",
                    S_SAFETY,
                    f"{len(gaps)} {'item is' if len(gaps) == 1 else 'items are'} missing from your records. "
                    "They are listed in the section on missing information, with the question to ask for each.",
                    "interpretation",
                    [g.id for g in gaps],
                    flag="missing",
                )
            )
        seen: list[str] = []
        for r in self.reports:
            for u in r.uncertainties:
                if u.impact == "low" or len(seen) >= 4 or any(similar(u.text, x) for x in seen):
                    continue
                seen.append(u.text)
                self.add(
                    _node(
                        f"j_unc_{r.specialist}_{u.id}",
                        S_SAFETY,
                        _sentence(f"The {r.name} perspective was unsure: {u.text}"),
                        "interpretation",
                        [f"unc_{r.specialist}_{u.id}"],
                        flag="uncertain",
                    )
                )
        shown_notes = [
            n
            for n in self.ctx.uncertainties
            if not (
                (fact := self.facts.get(n.fact_id)) is not None
                and is_own_description(fact.doc_id)
                and n.text.startswith(("the date", "low extraction"))
            )
        ]
        for note in shown_notes[:3]:
            self.add(
                _node(
                    f"func_{note.fact_id}",
                    S_SAFETY,
                    _sentence(f"A detail in your records is uncertain: {note.text}"),
                    "interpretation",
                    [ev(note.fact_id)],
                    flag="uncertain",
                )
            )

    # ═══ 8. priority list ═══
    def priorities(self) -> None:
        # Within one priority, a point a reviewer rated a material concern comes before a routine record
        # discrepancy or a missing detail, so it is neither pushed down the list nor cut by the cap. This orders by
        # the reviewers' own importance label; it is NOT clinical triage (see docs/report-quality-and-regression.md).
        def tier(derived: Sequence[str]) -> int:
            return 0 if any(d.startswith(_REVIEWER_RAISED) for d in derived) else 1

        ranked = sorted(
            enumerate(self.issues), key=lambda p: (_PRIORITY_ORDER[p[1][0]], tier(p[1][3]), p[0])
        )[:MAX_ISSUES]
        shown_gaps = 0
        kept: list[tuple[int, tuple[Priority, str, str, list[str]]]] = []
        for pair in ranked:
            text = pair[1][1]
            if "not in your records" in text or "No reason" in text:
                # "Not in your records" lines are already listed, one by one, in the missing-information section
                # (each with its question). Priorities lists only the few that rank highest, so real concerns are
                # not buried under a long copy of that list. Nothing is deleted: the section keeps every item.
                shown_gaps += 1
                if shown_gaps > MAX_GAP_PRIORITIES and pair[1][0] != "high":
                    continue
            kept.append(pair)
        for n, (_, (priority, text, why, derived)) in enumerate(kept, start=1):
            gap = "not in your records" in text or "No reason" in text
            self.add(
                _node(
                    f"issue_{n}",
                    S_ISSUES,
                    text,
                    "interpretation",
                    derived,
                    flag="missing" if gap else None,
                    priority=priority,
                    meta={"why": why},
                )
            )


def build_journey(inp: JourneyInputs) -> JourneyAnalysis:
    from app.orchestration.journey_questions import build_consult

    b = _Builder(inp)
    b.tests()  # test rows first: a medicine card lists the related results found in them
    b.medicines()
    b.summary()
    b.records()
    b.images_section()
    b.missing()
    b.symptoms_and_treatment()
    outcomes = b.specialists()
    b.sources()
    b.reviewed()
    b.interim_doctor()
    b.uncertainty()
    b.priorities()
    questions, extra = build_consult(b.nodes, b.med_cards, inp)
    for node in extra:
        b.add(node)
    counts: dict[str, int] = {f"section_{n}": sum(1 for x in b.nodes if x.section == n) for n in range(1, 13)}
    counts["medicines"] = len(b.med_cards)
    counts["tests"] = len(b.test_rows)
    for o in outcomes:
        counts[o.outcome] = counts.get(o.outcome, 0) + 1
    counts["questions"] = len(questions)
    return JourneyAnalysis(
        schema_version=JOURNEY_SCHEMA_VERSION,  # type: ignore[arg-type]
        nodes=b.nodes,
        outcomes=outcomes,
        questions=questions,
        counts=counts,
    )
