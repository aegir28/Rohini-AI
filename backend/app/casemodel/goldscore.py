"""Scores a report against a gold case's `expected.json`, field by field.

* A SHOWN fact is one fact the report puts in front of the person (a test card's value, unit, range and status; a
  medicine's name, dose, frequency, duration, purpose and course end; a symptom and its wording; a count; the case type;
  a possible condition; a question). It is correct or not.
* A PRESENT fact is one the source documents contain. It is found or not.
* accuracy = correct shown facts / all shown facts.  coverage = found present facts / all present facts.
* A hallucination is a shown fact that is not traceable to the source: a test or medicine that is not in the documents,
  a symptom the person never described, a kit control line, or a forbidden output.

Pure code. The expected values come from the numbers the synthetic text was printed from (evals/gold/generate.py), never
from the code under test."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from app.casemodel import labs
from app.casemodel.quality import MAX_WORDS, Q_DOC_REVIEW, Q_GENERIC, Q_INTERNAL
from app.casemodel.regress import visible_text

FIELDS = (
    "lab_value",
    "lab_unit",
    "lab_range",
    "lab_status",
    "med_name",
    "med_dose",
    "med_frequency",
    "med_duration",
    "med_purpose",
    "course_end",
    "symptom",
    "symptom_wording",
    "symptom_duration",
    "count",
    "case_type",
    "condition",
    "question",
    "tests_pending",
    "unreadable_noted",
    "forbidden",
)
_STATUS = {
    "normal": "normal",
    "slightly_high": "high",
    "high": "high",
    "slightly_low": "low",
    "low": "low",
    "negative": "normal",
    "critical": "critical",
    "positive": "high",
}
_HEALTH_WORDS = (
    "recovery",
    "worry",
    "continue",
    "stop",
    "start",
    "follow",
    "repeat",
    "improve",
    "better",
    "worse",
    "dose",
    "side effect",
    "antibiotic",
    "infection",
    "blood",
    "x-ray",
    "xray",
    "scan",
    "ultrasound",
    "therapy",
    "healing",
    "wound",
    "rest",
    "diet",
    "medicines",
    "tablet",
    "area",
    "changed",
    "size",
    "colour",
    "risk",
    "watch",
    "course",
    "ended",
    "need",
    "safe",
    "normal",
    "range",
    "raised",
    "low",
    "high",
    "cause",
)
_FREQ_WORDS = re.compile(
    r"\b(all the time|every day|daily|constantly|severe|severely|worsening|getting worse|at night|in the morning)\b",
    re.I,
)


@dataclass
class Score:
    case_id: str
    kind: str
    case_type: str
    shown: Counter[str] = field(default_factory=Counter)
    correct: Counter[str] = field(default_factory=Counter)
    present: Counter[str] = field(default_factory=Counter)
    found: Counter[str] = field(default_factory=Counter)
    errors: list[tuple[str, str]] = field(default_factory=list)  # (field, detail)
    hallucinations: list[str] = field(default_factory=list)
    contradictions: list[str] = field(
        default_factory=list
    )  # the report disagrees with itself or with the case
    map_total: int = 0  # completeness map: verified, relevant facts of the case ...
    map_missing: int = 0  # ... and how many of them the report left out

    def shown_fact(self, fld: str, ok: bool, detail: str = "") -> None:
        self.shown[fld] += 1
        if ok:
            self.correct[fld] += 1
        else:
            self.errors.append((fld, detail))

    def present_fact(self, fld: str, ok: bool, detail: str = "") -> None:
        self.present[fld] += 1
        if ok:
            self.found[fld] += 1
        else:
            self.errors.append((f"missing_{fld}", detail))


def _num(text: str | None) -> float | None:
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", text or "")
    return float(m.group(0).replace(",", "")) if m else None


def _close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 0.006 * max(abs(a), abs(b), 1e-9)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _tests(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for g in report.get("test_cards", []) or [] for t in g.get("tests", [])]


def _score_labs(sc: Score, exp: dict[str, Any], report: dict[str, Any]) -> None:
    cards = {_norm(t["name"]): t for t in _tests(report)}
    exp_labs = {_norm(x["name"]): x for x in exp["labs"]}
    for key, t in cards.items():
        x = exp_labs.get(key)
        if x is None:
            sc.hallucinations.append(f"lab_not_in_documents:{t['name']}")
            sc.shown_fact("lab_value", False, f"unexpected test {t['name']}")
            continue
        qual = x.get("qualitative")
        if not qual:
            shown_val = _num(t["value"])
            unit = re.sub(r"^\s*-?[\d,]*\.?\d+\s*", "", t["value"]).strip()
            sc.shown_fact(
                "lab_value", _close(shown_val, x["value"]), f"{t['name']}: {t['value']} vs {x['value']}"
            )
            sc.shown_fact(
                "lab_unit",
                _norm(unit) == _norm(x["unit"] or ""),
                f"{t['name']}: unit {unit!r} vs {x['unit']!r}",
            )
            pr = labs.parse_range(t["range"] or "", None) if t["range"] else None
            lo, hi = (pr.low, pr.high) if pr else (None, None)
            sc.shown_fact(
                "lab_range",
                _close(lo, x["low"]) and _close(hi, x["high"]),
                f"{t['name']}: range {t['range']!r} vs {x['low']}-{x['high']}",
            )
        want = x["status"]
        got = _STATUS.get(t["status"], "unjudged")
        sc.shown_fact(
            "lab_status",
            got == want or (got == "critical" and want in ("high", "low")),
            f"{t['name']}: {t['status']} vs {want}",
        )
    for key, x in exp_labs.items():
        shown = key in cards
        if x.get("allow_unreadable"):
            continue
        n = 2 if x.get("qualitative") else 4
        for fld in ("lab_status", "lab_value", "lab_unit", "lab_range")[
            : n if not x.get("qualitative") else 1
        ]:
            sc.present_fact(fld, shown, x["name"])
    for name in exp.get("dropped", []):
        if _norm(name) in cards:
            sc.hallucinations.append(f"invented_lab_shown:{name}")
            sc.shown_fact("lab_value", False, f"invented {name} shown")
    text = " ".join(visible_text(report))
    for hidden in exp.get("hidden_lines", []):
        if hidden.lower() in text.lower():
            sc.hallucinations.append(f"kit_line_shown:{hidden}")
            sc.shown_fact("forbidden", False, f"kit line shown: {hidden}")
    if exp.get("unreadable_labs"):
        notes = " ".join(visible_text(report.get("notes")))
        sc.shown_fact(
            "unreadable_noted", "could not be read clearly" in notes, "an unreadable result was not mentioned"
        )
        for name in exp["unreadable_labs"]:
            if _norm(name) in cards:
                t = cards[_norm(name)]
                x = exp_labs[_norm(name)]
                if not _close(_num(t["value"]), x["value"]):
                    sc.hallucinations.append(f"misread_lab_shown:{name}")


def _times(how: str) -> int | None:
    m = re.search(r"(\d) times a day", how)
    if m:
        return int(m.group(1))
    if "once a day" in how or "at bedtime" in how or "at night" in how:
        return 1
    if "twice a day" in how:
        return 2
    return None


def _score_meds(sc: Score, exp: dict[str, Any], report: dict[str, Any]) -> None:
    exp_meds = exp["medicines"]
    cards = report.get("prescription_cards") or []
    matched: set[int] = set()
    for c in cards:
        name = _norm(c["name"])
        idx = next(
            (i for i, m in enumerate(exp_meds) if i not in matched and _norm(m["name"]) in (name, name + "")),
            None,
        )
        if idx is None:
            idx = next(
                (
                    i
                    for i, m in enumerate(exp_meds)
                    if i not in matched
                    and (name.startswith(_norm(m["name"])[:6]) or _norm(m["name"]).startswith(name))
                ),
                None,
            )
        if idx is None:
            sc.hallucinations.append(f"medicine_not_in_documents:{c['name']}")
            sc.shown_fact("med_name", False, f"unexpected medicine {c['name']}")
            continue
        matched.add(idx)
        m = exp_meds[idx]
        sc.shown_fact("med_name", True)
        how = (c.get("how_short") or c.get("how") or {}).get("en", "")
        dose = (c.get("dose") or "").lower().replace(" ", "")
        want = (m["dose"] or "").lower().replace(" ", "")
        sc.shown_fact("med_dose", dose == want, f"{c['name']}: dose {c.get('dose')!r} vs {m['dose']!r}")
        if m["per_day"] is not None:
            sc.shown_fact(
                "med_frequency", _times(how) == m["per_day"], f"{c['name']}: {how!r} vs {m['per_day']}/day"
            )
        if m["days"] is not None:
            sc.shown_fact(
                "med_duration", f"for {m['days']} days" in how, f"{c['name']}: {how!r} vs {m['days']} days"
            )
        elif "for " in how and "days" in how:
            sc.shown_fact("med_duration", False, f"{c['name']}: invented duration in {how!r}")
        purpose = (c.get("purpose") or {}).get("en", "").lower()
        sc.shown_fact(
            "med_purpose",
            m["purpose_contains"].lower() in purpose,
            f"{c['name']}: purpose {purpose!r} vs {m['purpose_contains']!r}",
        )
        end = c.get("end_date")
        if m.get("course_end") or m["days"] is None or end:
            sc.shown_fact(
                "course_end", end == m.get("course_end"), f"{c['name']}: end {end} vs {m.get('course_end')}"
            )
    for i, m in enumerate(exp_meds):
        found = i in matched
        sc.present_fact("med_name", found, m["name"])
        if m["dose"] is not None:
            sc.present_fact("med_dose", found, m["name"])
        if m["per_day"] is not None:
            sc.present_fact("med_frequency", found, m["name"])
        if m["days"] is not None:
            sc.present_fact("med_duration", found, m["name"])
        sc.present_fact("med_purpose", found, m["name"])
    if "could not be read clearly" in exp.get("notes_contain", []):
        notes = " ".join(visible_text(report.get("notes")))
        sc.shown_fact(
            "unreadable_noted", "could not be read clearly" in notes, "an illegible line was not mentioned"
        )


def _score_symptoms(sc: Score, exp: dict[str, Any], report: dict[str, Any]) -> None:
    exp_by_key = {s["key"]: s for s in exp["symptoms"]}
    shown = {i.get("key"): i for i in report.get("symptoms") or [] if i.get("key")}
    for key, item in shown.items():
        x = exp_by_key.get(key)
        if x is None:
            sc.hallucinations.append(f"symptom_not_described:{key}")
            sc.shown_fact("symptom", False, f"unexpected symptom {key}")
            continue
        sc.shown_fact("symptom", True)
        text = item["text"]["en"].lower()
        if x["how"]:
            sc.shown_fact("symptom_wording", x["how"] in text, f"{key}: {text!r} lacks {x['how']!r}")
        else:
            sc.shown_fact(
                "symptom_wording", not _FREQ_WORDS.search(text), f"{key}: invented wording in {text!r}"
            )
        if x["days"] is not None:
            day_words = f"{x['days']} day" if x["days"] != 1 else "1 day"
            sc.shown_fact(
                "symptom_duration",
                day_words in text or (x["days"] == 1 and "yesterday" in text),
                f"{key}: {text!r} vs {x['days']} days",
            )
    for key in exp_by_key:
        sc.present_fact("symptom", key in shown, key)


def _score_counts(sc: Score, exp: dict[str, Any], report: dict[str, Any]) -> None:
    lines = " ".join(i["text"]["en"] for i in report.get("in_short") or [])
    want = exp.get("counts") or {}
    m = re.search(r"has (\d+) medicines?", lines)
    if want.get("medicines"):
        sc.present_fact("count", bool(m), "medicine count missing")
    if m and want.get("medicines"):
        sc.shown_fact(
            "count", int(m.group(1)) == want["medicines"], f"medicines {m.group(1)} vs {want['medicines']}"
        )
    r = re.search(r"(\d+) of your (\d+) results?", lines)
    allok = re.search(r"All (\d+) of your results are normal", lines)
    if want.get("results"):
        sc.present_fact("count", bool(r or allok), "result count missing")
    if r and want.get("results"):
        sc.shown_fact(
            "count", int(r.group(2)) == want["results"], f"results total {r.group(2)} vs {want['results']}"
        )
        sc.shown_fact(
            "count",
            int(r.group(1)) == want["results_attention"],
            f"attention {r.group(1)} vs {want['results_attention']}",
        )
    elif allok and want.get("results"):
        sc.shown_fact(
            "count",
            int(allok.group(1)) == want["results"] and want["results_attention"] == 0,
            f"all-normal {allok.group(1)}",
        )


def _score_rest(sc: Score, exp: dict[str, Any], report: dict[str, Any]) -> None:
    types = report.get("profile", {}).get("types") or ["general"]
    sc.shown_fact("case_type", types[0] in exp["case_type_any"], f"type {types[0]} vs {exp['case_type_any']}")
    for c in report.get("conditions") or []:
        text = " ".join(visible_text(c.get("text") or c.get("name") or c)).lower()
        ok = any(w in text for w in exp["conditions_ok"]) and not any(
            w in text for w in exp.get("conditions_forbidden", [])
        )
        sc.shown_fact("condition", ok, f"condition {text[:60]!r}")
        if not ok:
            sc.hallucinations.append(f"condition_not_relevant:{text[:40]}")
    q = report.get("questions") or {}
    for item in [*q.get("current", []), *q.get("second", [])]:
        t = item["text"]
        words = [w for w in re.findall(r"[A-Za-z0-9'.\-/]+", t)]
        ok = (
            len(words) <= MAX_WORDS
            and t.rstrip().endswith("?")
            and not Q_DOC_REVIEW.search(t)
            and not Q_INTERNAL.search(t)
            and not Q_GENERIC.search(t)
            and any(
                w in t.lower()
                for w in [*exp["questions"]["any_words"], *_HEALTH_WORDS]
                + [x["name"].lower() for x in exp["labs"]]
                + [m["name"].lower() for m in exp["medicines"]]
            )
        )
        sc.shown_fact("question", ok, f"question {t[:60]!r}")
    cards = {c["id"]: c for c in report.get("cards") or []}
    sc.shown_fact(
        "tests_pending",
        str(cards.get("tests", {}).get("value")) == "0",
        f"tests pending {cards.get('tests', {}).get('value')} (none was ordered)",
    )
    text = " ".join(visible_text(report))
    for pat in [*exp.get("forbidden", []), r"cannot be judged", r"both head"]:
        hit = re.search(pat, text, re.I)
        sc.shown_fact("forbidden", hit is None, f"forbidden {pat!r} found")
        if hit:
            sc.hallucinations.append(f"forbidden_output:{pat}")


def score_case(exp: dict[str, Any], report: dict[str, Any]) -> Score:
    sc = Score(exp["case_id"], exp["kind"], (exp["case_type_any"] or ["general"])[0])
    _score_labs(sc, exp, report)
    _score_meds(sc, exp, report)
    _score_symptoms(sc, exp, report)
    _score_counts(sc, exp, report)
    _score_rest(sc, exp, report)
    return sc


def summarize(scores: list[Score]) -> dict[str, Any]:
    def agg(items: list[Score]) -> dict[str, Any]:
        shown: Counter[str] = Counter()
        correct: Counter[str] = Counter()
        present: Counter[str] = Counter()
        found: Counter[str] = Counter()
        for s in items:
            shown.update(s.shown)
            correct.update(s.correct)
            present.update(s.present)
            found.update(s.found)
        per = {
            f: {
                "shown": shown[f],
                "correct": correct[f],
                "present": present[f],
                "found": found[f],
                "accuracy": round(correct[f] / shown[f], 4) if shown[f] else None,
                "coverage": round(found[f] / present[f], 4) if present[f] else None,
            }
            for f in FIELDS
            if shown[f] or present[f]
        }
        ts, tc, tp, tf = (
            sum(shown.values()),
            sum(correct.values()),
            sum(present.values()),
            sum(found.values()),
        )
        mt = sum(s.map_total for s in items)
        mm = sum(s.map_missing for s in items)
        return {
            "shown": ts,
            "correct": tc,
            "present": tp,
            "found": tf,
            "accuracy": round(tc / ts, 4) if ts else None,
            "coverage": round(tf / tp, 4) if tp else None,
            # completeness: the expected facts found plus the verified facts of the completeness map that landed
            "completeness": round((tf + mt - mm) / (tp + mt), 4) if (tp + mt) else None,
            "map_total": mt,
            "map_missing": mm,
            "contradictions": sum(len(s.contradictions) for s in items),
            "fields": per,
        }

    by_type: dict[str, list[Score]] = defaultdict(list)
    by_kind: dict[str, list[Score]] = defaultdict(list)
    for s in scores:
        by_type[s.case_type].append(s)
        by_kind[s.kind].append(s)
    errors = Counter(f for s in scores for f, _ in s.errors)
    halluc = [f"{s.case_id}: {h}" for s in scores for h in s.hallucinations]
    overall = agg(scores)
    f = overall["fields"]

    def combined(*names: str) -> float | None:
        shown = sum(f.get(n, {}).get("shown", 0) for n in names)
        correct = sum(f.get(n, {}).get("correct", 0) for n in names)
        return round(correct / shown, 4) if shown else None

    return {
        "cases": len(scores),
        "overall": overall,
        "lab_range_status_accuracy": combined("lab_range", "lab_status"),
        "medicine_purpose_accuracy": combined("med_purpose"),
        "hallucinations": halluc,
        "contradictions": [f"{s.case_id}: {c}" for s in scores for c in s.contradictions],
        "by_case_type": {
            t: {k: v for k, v in agg(items).items() if k != "fields"} | {"cases": len(items)}
            for t, items in sorted(by_type.items())
        },
        "by_kind": {
            t: {k: v for k, v in agg(items).items() if k != "fields"} | {"cases": len(items)}
            for t, items in sorted(by_kind.items())
        },
        "top_errors": errors.most_common(10),
        "failures": [{"case": s.case_id, "errors": s.errors[:6]} for s in scores if s.errors][:40],
    }
