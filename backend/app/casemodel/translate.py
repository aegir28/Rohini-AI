"""Puts the case report into the language the person chose (Hindi or Hinglish).

The rule-written lines already exist in all four registers (`i18n.py`). What is left in English is what a model or a
template wrote once: pack text, questions, chart titles. This module finds those strings, asks a translator
(one gateway call per batch, supplied by the caller) and keeps a translation ONLY if it passes the checks below;
otherwise the English stays, so a bad translation can never change a fact.

Checks per item: not empty, not absurdly longer than the original, every number of the original is present and no
number is added, the English safety lint finds nothing, the Hindi/Hinglish rules find nothing (a medicine directive, a
diagnosis verdict, a doctor called wrong, false reassurance) and no negation was lost or added. Only counts and codes are logged, never text."""

import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from app.safety.local_lint import local_violations, negation_mismatch
from app.safety.output_lint import lint_text

log = logging.getLogger("advisorai.casemodel.translate")

BATCH = 40
Translator = Callable[[dict[str, str], str], Awaitable[dict[str, str]]]
_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_ITEM_SECTIONS = (
    "understanding",
    "next_steps",
    "notes",
    "bullets",
    "summary",
    "alerts",
    "timeline",
    "findings",
    "images",
    "image_reports",
    "labs",
    "medicines",
    "tests",
    "usual_practice",
    "gaps",
)


def _numbers(text: str) -> list[str]:
    return sorted(m.replace(",", ".") for m in _NUM.findall(text))


def faithful(original: str, translated: str) -> bool:
    t = translated.strip()
    if not t or len(t) > 4 * max(len(original), 20):
        return False
    if _numbers(original) != _numbers(t):
        return False
    if lint_text(t, "template"):
        return False
    # Hindi / Hinglish gaps of the English lint: a medicine directive, a diagnosis verdict, a doctor called wrong,
    # false reassurance (company/engineering/safety-fixes.md). Any hit keeps the English line.
    if local_violations(t):
        return False
    # A "not" lost (or added) in translation reverses the meaning: keep the English.
    return not negation_mismatch(original, t)


Slot = tuple[str, str, Callable[[str], None]]


def collect(report: dict[str, Any], lang: str) -> list[Slot]:
    """Every string still in English, with the setter that stores its translation."""
    slots: list[Slot] = []

    def add(text: str, setter: Callable[[str], None]) -> None:
        if text.strip():
            slots.append((f"s{len(slots) + 1:04d}", text, setter))

    def t4(item: dict[str, Any]) -> None:
        text = item.get("text")
        if isinstance(text, dict) and text.get("translated") is False:

            def put(value: str, text: dict[str, Any] = text) -> None:
                text[lang] = value
                text["translated"] = True

            add(str(text["en"]), put)

    for name in _ITEM_SECTIONS:
        for item in report.get(name, []):
            if isinstance(item, dict):
                t4(item)
    for area in report.get("findings_by_area", []):
        for item in area.get("items", []):
            t4(item)
    questions = report.get("questions", {})
    for audience in ("current", "second"):
        for q in questions.get(audience, []):

            def put_q(value: str, q: dict[str, Any] = q) -> None:
                q.setdefault("i18n", {})[lang] = value

            add(str(q["text"]), put_q)
    if questions.get("second_opener"):

        def put_o(value: str) -> None:
            questions.setdefault("second_opener_i18n", {})[lang] = value

        add(str(questions["second_opener"]), put_o)
    for v in report.get("visuals", []):
        for key in ("title", "takeaway"):

            def put_v(value: str, v: dict[str, Any] = v, key: str = key) -> None:
                v.setdefault("i18n", {}).setdefault(lang, {})[key] = value

            add(str(v[key]), put_v)
    sp = report.get("specialist", {})
    for w in sp.get("who", []):

        def put_w(value: str, w: dict[str, Any] = w) -> None:
            w.setdefault("why_i18n", {})[lang] = value

        add(str(w.get("why", "")), put_w)
    for i, b in enumerate(sp.get("bring", [])):

        def put_b(value: str, i: int = i) -> None:
            lst = sp.setdefault("bring_i18n", {}).setdefault(lang, [""] * len(sp["bring"]))
            lst[i] = value

        add(str(b), put_b)
    return slots


async def translate_report(report: dict[str, Any], lang: str, translator: Translator) -> dict[str, int]:
    """Translate in place. Returns counts: items, kept, rejected, failed_batches."""
    counts = {"items": 0, "kept": 0, "rejected": 0, "failed_batches": 0}
    if lang not in ("hi", "hinglish"):
        return counts
    slots = collect(report, lang)
    counts["items"] = len(slots)
    for start in range(0, len(slots), BATCH):
        batch = slots[start : start + BATCH]
        try:
            got = await translator({sid: text for sid, text, _ in batch}, lang)
        except Exception:  # a translation problem never fails the report; the English stays
            counts["failed_batches"] += 1
            log.warning("case_report_translate_batch_failed lang=%s size=%d", lang, len(batch))
            continue
        for sid, text, setter in batch:
            out = got.get(sid)
            if out is not None and faithful(text, out):
                setter(out.strip())
                counts["kept"] += 1
            else:
                counts["rejected"] += 1
    log.info("case_report_translate lang=%s %s", lang, counts)
    return counts
