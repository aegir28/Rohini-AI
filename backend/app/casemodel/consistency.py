"""The report never contradicts itself: every section is compared with the case and with the other sections.

Checked before a report is shown (and again on the result of the repair):
* result counts: flagged + normal (+ noted) = the number of result cards = the verified results of the ledger; the
  summary line says "X of N", N is the judged results, X the flagged ones, and every flagged result is named (or the
  first three and how many more);
* medicines: the summary, the prescription lines, the cards and the case's readable medicines are the same number;
* names: a result or medicine named in a summary line exists as a card; a symptom shown exists in the case.

`repair` fixes a mismatch from the data (rewriting the line), or removes the line that cannot be fixed, and returns the
codes for the administrator. `contradictions` is what is left (the release gate wants none). Pure code."""

import re
from dataclasses import dataclass
from typing import Any

from app.casemodel.entities import UNREADABLE, CaseModel
from app.casemodel.labs import display_name
from app.casemodel.ledger import Ledger
from app.casemodel.quality import Fix

_RESULTS = re.compile(r"(\d+) of your (\d+) results? (?:needs?|need) attention: (.*?)\.?$")
_ALL_OK = re.compile(r"All (\d+) of your results are normal")
_MEDS = re.compile(r"has (\d+) medicines?")


@dataclass(frozen=True)
class Violation:
    code: str
    section: str
    detail: str


def _tests(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for g in report.get("test_cards") or [] for t in g.get("tests", [])]


def _flagged(tests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [t for t in tests if t["status"] not in ("normal", "negative", "not_judged")]


def _judged(tests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [t for t in tests if t["status"] != "not_judged"]


def _names_text(names: list[str]) -> str:
    shown = names[:3]
    more = len(names) - len(shown)
    if more:
        return ", ".join(shown) + f" and {more} more"
    return ", ".join(shown[:-1]) + (" and " if len(shown) > 1 else "") + shown[-1]


def _readable_meds(case: CaseModel) -> int:
    return len({m.name.lower() for m in case.medications if m.name != UNREADABLE})


def check(report: dict[str, Any], case: CaseModel, led: Ledger | None = None) -> list[Violation]:
    out: list[Violation] = []
    tests = _tests(report)
    flagged, judged = _flagged(tests), _judged(tests)
    glance = report.get("tests_glance") or {}
    if glance and (
        len(glance.get("attention", [])) != len(flagged)
        or len(glance.get("normal", [])) != len(judged) - len(flagged)
    ):
        out.append(
            Violation(
                "glance_counts",
                "tests_glance",
                f"{len(glance.get('attention', []))}+{len(glance.get('normal', []))} vs {len(flagged)}+{len(judged) - len(flagged)}",
            )
        )
    # a test counts when at least one of its results is verified (a clash between two is not a fact)
    latest = {
        display_name(o.name).lower()
        for o in case.observations
        if o.category == "lab" and not o.unreadable and (led is None or led.verified(o.id))
    }
    if tests and len(tests) != len(latest):
        out.append(
            Violation("result_cards_vs_case", "test_cards", f"{len(tests)} cards, {len(latest)} results")
        )
    for text in (ln["text"].get("en", "") for ln in report.get("in_short") or []):
        m = _RESULTS.search(text)
        if m:
            x, n, names = int(m.group(1)), int(m.group(2)), m.group(3)
            if n != len(judged) or x != len(flagged):
                out.append(
                    Violation("summary_counts", "in_short", f"{x} of {n} vs {len(flagged)} of {len(judged)}")
                )
            want = [t["name"] for t in flagged]
            if want and any(nm not in names for nm in want[:3]):
                out.append(Violation("summary_names", "in_short", "a flagged result is not named"))
            if len(want) > 3 and f"and {len(want) - 3} more" not in names:
                out.append(
                    Violation("summary_more", "in_short", "the number of further flagged results is wrong")
                )
        a = _ALL_OK.search(text)
        if a and (flagged or int(a.group(1)) != len(judged)):
            out.append(Violation("summary_all_normal", "in_short", "says all are normal"))
        md = _MEDS.search(text)
        if md:
            n_cards = len(report.get("prescription_cards") or [])
            if int(md.group(1)) != n_cards or n_cards != _readable_meds(case):
                out.append(
                    Violation(
                        "medicine_counts",
                        "in_short",
                        f"{md.group(1)} vs {n_cards} cards vs {_readable_meds(case)} read",
                    )
                )
    short_names = {
        a["text"]["en"].split(":")[0] for a in (report.get("tests_short") or {}).get("attention", [])
    }
    card_names = {t["name"] for t in flagged}
    for nm in short_names:
        if nm not in card_names:
            out.append(Violation("attention_name_unknown", "tests_short", nm))
    case_keys = {s.key for s in case.symptoms if s.key}
    for it in report.get("symptoms") or []:
        if it.get("key") and it["key"] not in case_keys:
            out.append(Violation("symptom_unknown", "symptoms", it["key"]))
    return out


def repair(report: dict[str, Any], case: CaseModel, led: Ledger | None = None) -> list[Fix]:
    """Fix each mismatch from the data. A line that cannot be fixed is removed from the default view."""
    fixes: list[Fix] = []
    tests = _tests(report)
    flagged, judged = _flagged(tests), _judged(tests)
    glance = report.get("tests_glance")
    if isinstance(glance, dict) and check(report, case, led):
        glance["attention"] = [t["name"] for t in flagged]
        glance["normal"] = [t["name"] for t in judged if t not in flagged]
    keep = []
    for line in report.get("in_short") or []:
        text = line["text"]
        en = text.get("en", "")
        m = _RESULTS.search(en)
        if m and judged:
            if not flagged:
                new = f"All {len(judged)} of your results are normal."
            else:
                verb = "needs" if len(flagged) == 1 else "need"
                new = f"{len(flagged)} of your {len(judged)} results {verb} attention: {_names_text([t['name'] for t in flagged])}."
            said = {
                n.strip()
                for n in re.split(r",| and ", m.group(3))
                if n.strip() and not n.strip().endswith("more")
            }
            ok_names = said <= {t["name"] for t in flagged} and (
                (len(flagged) <= 3 and said == {t["name"] for t in flagged}) or len(flagged) > 3
            )
            named_more = len(flagged) <= 3 or f"and {len(flagged) - 3} more" in m.group(3)
            same = (
                m.group(1) == str(len(flagged)) and m.group(2) == str(len(judged)) and ok_names and named_more
            )
            if not same and new != en:
                fixes.append(Fix("summary_counts_fixed", "in_short", "rewritten from the result cards"))
                for k in ("en", "simple"):
                    text[k] = new
                for k in ("hi", "hinglish"):
                    text[k] = new
                text["translated"] = False
        md = _MEDS.search(text.get("en", ""))
        n_read = _readable_meds(case)
        if md and n_read and int(md.group(1)) != n_read:
            for k in ("en", "simple", "hi", "hinglish"):
                if isinstance(text.get(k), str):
                    text[k] = _MEDS.sub(f"has {n_read} medicine{'s' if n_read != 1 else ''}", text[k])
            fixes.append(Fix("summary_medicine_count_fixed", "in_short", "rewritten from the case"))
        keep.append(line)
    if "in_short" in report:
        report["in_short"] = keep
    short = report.get("tests_short")
    if isinstance(short, dict):
        names = {t["name"] for t in flagged}
        short["attention"] = [a for a in short.get("attention", []) if a["text"]["en"].split(":")[0] in names]
    return fixes


def contradictions(report: dict[str, Any], case: CaseModel, led: Ledger | None = None) -> list[Violation]:
    """What is left after the repair: a report with any of these is not shown."""
    return check(report, case, led)
