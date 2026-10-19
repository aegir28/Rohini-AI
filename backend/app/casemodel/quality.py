"""The final quality checker: runs on every report before anyone sees it.

It looks for the mistakes that were reported (false abnormal or "impossible" values, false name conflicts, unsupported
doctor or test suggestions, false "missing" claims, duplicates, empty bullets, unnamed counts) and for every rule of
question quality (a question is about the patient's health, treatment and next steps, never about Agent Jenny's own work).
A hit is auto-corrected (the offending item is dropped, a question is replaced by the next supported one) and logged for
the administrator. The person never sees any of it.

Pure code. The rules are fixed and unit-tested; `registry/lessons.yaml` records which reported mistake each one came from."""

import re
from dataclasses import dataclass
from typing import Any

# ── question rules (Part D) ─────────────────────────────────────────────────────────────────────────────
_DOC = (
    r"(?:documents?|images?|pictures?|photos?|photographs?|scans?|x-?ray (?:image|picture|film)s?|reports?|"
    r"prescriptions?|pages?|pdfs?|files?|records?|printouts?|papers?)"
)
_VERB = r"(?:review|read|explain|confirm|check|look at|looked at|go through|interpret|verify|clarify|make sense of|decipher)"
Q_DOC_REVIEW = re.compile(
    rf"\b{_VERB}\b[^?.]{{0,40}}\b(?:this|these|that|those|my|the|each|every|all (?:of )?my)\b[^?.]{{0,30}}\b{_DOC}\b|"
    rf"\b(?:could|can|would|will) (?:this|these|it) be (?:looked at|reviewed|read)\b|"
    rf"\b{_DOC}\b[^?.]{{0,40}}\b(?:was|is|were|are) (?:not|n't) (?:clear|legible|readable)\b|"
    r"\b(?:not clear|unclear|illegible|hard to read|could not be read|cannot be read)\b[^?.]{0,40}\b(?:prescription|report|image|photo)\b",
    re.I,
)
Q_INTERNAL = re.compile(
    r"\bIMG-\d+|imaging_report|image_viewer|\b[a-z]+_\d{2}\b|\.pdf\b|\bpage \d+|photograph of (?:a |the |my )?(?:report|document|prescription)|"
    r"\b(?:uploaded|attached|file type|screenshot)\b",
    re.I,
)
Q_GENERIC = re.compile(
    r"independently assess whether|support the current assessment|findings support|overall view of where things stand|"
    r"anything in my records|looking at the whole file|what is the most likely next step|any additional (?:tests|records)|"
    r"is there anything (?:else )?in the records|alternatives to the current plan",
    re.I,
)
MAX_WORDS = 20
_LISTISH = re.compile(r",|;| and | & ", re.I)
_STOP = frozenset(
    [
        "the",
        "a",
        "an",
        "and",
        "or",
        "of",
        "to",
        "in",
        "on",
        "at",
        "for",
        "with",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "my",
        "me",
        "i",
        "you",
        "your",
        "we",
        "it",
        "this",
        "that",
        "these",
        "those",
        "do",
        "does",
        "did",
        "can",
        "could",
        "should",
        "would",
        "will",
        "have",
        "has",
        "had",
        "not",
        "no",
        "any",
        "if",
        "when",
        "what",
        "which",
        "who",
        "why",
        "how",
        "about",
        "after",
        "before",
        "since",
        "from",
        "by",
        "as",
        "so",
        "than",
        "then",
        "there",
        "their",
        "them",
        "they",
        "also",
        "still",
        "much",
        "many",
        "more",
        "most",
    ]
)


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'.\-/]*", text)


def stems(text: str) -> set[str]:
    return {w.lower().rstrip("s") for w in words(text) if w.lower() not in _STOP and len(w) > 2}


def question_problems(text: str, anchors: set[str] | None = None) -> list[str]:
    """Fixed codes for every rule this question breaks. `anchors`: the case's own words (names of tests, medicines,
    symptoms and conditions); a question that uses none of them and no number or date is generic."""
    out: list[str] = []
    n = len(words(text))
    if Q_DOC_REVIEW.search(text):
        out.append("asks_doctor_to_review_a_document")
    if Q_INTERNAL.search(text):
        out.append("internal_id_or_file_detail")
    if n > MAX_WORDS:
        out.append("too_long")
    if len(_LISTISH.findall(text)) >= 4:
        out.append("long_list_in_one_question")
    if text.count("?") > 2:
        out.append("several_questions_in_one")
    if Q_GENERIC.search(text):
        out.append("generic")
    elif anchors is not None and not (re.search(r"\d", text) or (stems(text) & anchors)):
        out.append("not_specific_to_this_case")
    return out


def near_duplicate(a: str, b: str, threshold: float = 0.7) -> bool:
    sa, sb = stems(a), stems(b)
    return bool(sa and sb) and len(sa & sb) / min(len(sa), len(sb)) >= threshold


# ── report rules ────────────────────────────────────────────────────────────────────────────────────────
@dataclass
class Fix:
    code: str  # a fixed code naming the mistake
    section: str
    detail: str  # a short, content-light note for the administrator (never the person's own words)

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "section": self.section, "detail": self.detail}


NEURO = re.compile(
    r"neurolog|brain (?:imaging|scan)|\bmri (?:of the )?(?:brain|head)|ct (?:of the )?(?:brain|head)", re.I
)
SECOND_STUDY = re.compile(r"second (?:x-?ray|scan|study|imaging)|no follow-?up (?:x-?ray|scan)", re.I)
MISSING_RX = re.compile(
    r"no prescription|prescription (?:was )?(?:not|missing)|medicines? (?:are |is )?not in", re.I
)
IMPOSSIBLE = re.compile(r"outside what a person can have|cannot be right as printed|unexpected unit", re.I)
NAME_CONFLICT = re.compile(r"different names|name or initial|carry no name", re.I)


def _texts(item: Any) -> str:
    if isinstance(item, dict):
        t = item.get("text")
        if isinstance(t, dict):
            return str(t.get("en") or t.get("simple") or "")
        return str(t or "")
    return str(item)


def _dedupe(items: list[dict[str, Any]], section: str, fixes: list[Fix]) -> list[dict[str, Any]]:
    seen: list[str] = []
    out = []
    for it in items:
        t = re.sub(r"\W+", " ", _texts(it).lower()).strip()
        if t and any(t == s or near_duplicate(t, s, 0.9) for s in seen):
            fixes.append(Fix("duplicate", section, "the same point appeared twice"))
            continue
        seen.append(t)
        out.append(it)
    return out


def check_report(
    report: dict[str, Any],
    *,
    red_flags_neuro: bool,
    has_imaging_study: bool,
    prescription_present: bool,
    present_tests: set[str],
    normal_obs_ids: set[str],
    same_name_obs_ids: set[str],
) -> tuple[dict[str, Any], list[Fix]]:
    """Corrects what it can in `report` and returns what it did."""
    fixes: list[Fix] = []

    def keep_alert(a: dict[str, Any]) -> bool:
        text = _texts(a)
        ev = set(a.get("evidence", []))
        if IMPOSSIBLE.search(text) and ev & normal_obs_ids:
            fixes.append(
                Fix(
                    "false_impossible_value",
                    "alerts",
                    "a value inside the lab's own range was called impossible",
                )
            )
            return False
        if NAME_CONFLICT.search(text) and ev & same_name_obs_ids:
            fixes.append(
                Fix("false_name_conflict", "alerts", "two spellings of the same name were called different")
            )
            return False
        if NEURO.search(text) and not red_flags_neuro:
            fixes.append(
                Fix(
                    "unsupported_specialist_or_test",
                    "alerts",
                    "neurology or brain imaging without a red-flag sign",
                )
            )
            return False
        return True

    def keep_gap(g: dict[str, Any]) -> bool:
        text = _texts(g)
        if NEURO.search(text) and not red_flags_neuro:
            fixes.append(
                Fix(
                    "unsupported_specialist_or_test",
                    "gaps",
                    "brain imaging suggested without a red-flag sign",
                )
            )
            return False
        if SECOND_STUDY.search(text) and not has_imaging_study:
            fixes.append(
                Fix(
                    "second_test_without_first",
                    "gaps",
                    "a second study was called missing but no first one was done",
                )
            )
            return False
        if MISSING_RX.search(text) and prescription_present:
            fixes.append(
                Fix("false_missing_claim", "gaps", "a prescription was called missing but one was read")
            )
            return False
        m = re.match(r"no (?:recent )?(.+?) (?:result|report)", text.strip(), re.I)
        if m and any(m.group(1).lower() in t or t in m.group(1).lower() for t in present_tests if len(t) > 2):
            fixes.append(
                Fix("false_missing_claim", "gaps", "a test was called missing but its result was read")
            )
            return False
        return True

    for section, keep in (("alerts", keep_alert), ("gaps", keep_gap)):
        before = report.get(section, [])
        report[section] = _dedupe([x for x in before if keep(x)], section, fixes)
    report["tests"] = _dedupe([t for t in report.get("tests", []) if keep_gap(t)], "tests", fixes)
    report["bullets"] = _dedupe(
        [
            b
            for b in report.get("bullets", [])
            if _texts(b).strip(" .") and not re.search(r"\{|\}|\bNone\b", _texts(b))
        ],
        "bullets",
        fixes,
    )
    # a bullet or card that shows a number has to name what it counts
    for b in report["bullets"]:
        if re.search(r"\d", _texts(b)) and not b.get("items") and b.get("count_of"):
            fixes.append(Fix("unnamed_count", "bullets", "a count did not name its items"))
    return report, fixes
