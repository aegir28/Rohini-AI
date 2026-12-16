"""Tests to discuss, from the reviewed table in registry/suggested_tests.yaml: signs and findings in the case -> tests a
doctor would usually consider, each as a question for the doctor ("Ask your doctor whether ... is needed"). Pure code:
the same case always gives the same list, in the table's order, with no repeats. A model step may reword the lines
(report simplification keeps every item by id) but never drops one. Wording and Hindi: reviewed: false (draft)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.casemodel import registries
from app.casemodel.entities import CaseModel

MAX_TESTS = 6


@dataclass(frozen=True)
class SuggestedTest:
    key: str  # rule key + test number
    name: str
    hi_name: str
    question: str
    hi: str
    because: list[str]  # the words in the case that fired the rule
    reviewed: bool = False


def matching(text: str) -> list[SuggestedTest]:
    """Every suggested test whose rule fires on `text`, most rules' order first, no repeated test names."""
    out: list[SuggestedTest] = []
    seen: set[str] = set()
    for key, rule in registries.suggested_tests().items():
        hits = [m.group(0) for rx in rule["all"] if (m := rx.search(text))]
        if len(hits) != len(rule["all"]) or any(rx.search(text) for rx in rule["none"]):
            continue
        for n, t in enumerate(rule["tests"], 1):
            if t["name"].lower() in seen:
                continue
            seen.add(t["name"].lower())
            out.append(
                SuggestedTest(
                    f"{key}_{n}", t["name"], t["hi_name"], t["question"], t["hi"], hits, rule["reviewed"]
                )
            )
    return out


def for_case(case: CaseModel) -> list[SuggestedTest]:
    from app.casemodel.conditions import _case_words

    return matching(_case_words(case))[:MAX_TESTS]


def text(t: SuggestedTest) -> dict[str, Any]:
    """The line in every register; Hindi from the table, the others English (Hinglish has no draft yet)."""
    return {"en": t.question, "simple": t.question, "hi": t.hi, "hinglish": t.question, "translated": False}


_ASK = re.compile(r"^Ask your doctor whether (?P<what>.+?) (?P<verb>is|are) needed\.$")


def as_question(t: SuggestedTest) -> str:
    """The table's "Ask your doctor whether X is needed." as the person's own question for the doctor: "Is X needed?".
    The question list holds real questions only (the table keeps its own wording)."""
    m = _ASK.match(t.question)
    if m is None:
        return t.question
    what = m.group("what")
    return f"{m.group('verb').capitalize()} {what} needed?"
