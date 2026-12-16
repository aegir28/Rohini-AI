"""Short, simple reports for ANY case: the rules every report must meet before it is shown, as one place of code.

Limits of the default view (what a person sees without opening "Show how Rohini AI checked this"), wording rules (no
"cannot be judged" / "unknown" labels, no frequency words the sources did not use, no first-person text, one plain
phrase per symptom), consistency rules (counts, durations, medicine and document counts) and a total length of about
two phone screens. `violations` finds every hit; `enforce` shortens, merges or fixes what it can and logs the rest for
the administrator only. The same rules apply on screen, in the PDF, in every language and in every re-analysis.

Pure code. Each rule is a lesson in registry/lessons.yaml with a regression check."""

import logging
import re
from datetime import date
from typing import Any

from app.casemodel import quality
from app.casemodel.entities import CaseModel

# ── the limits (numbers are words unless stated) ────────────────────────────────────────────────────────
MAX_SHORT_LINES, MAX_SHORT_WORDS = 4, 15
MAX_SYMPTOMS, MAX_SYMPTOM_WORDS = 8, 6
MAX_CONDITIONS, MAX_WHY_WORDS, MAX_CONFIRM_WORDS = 3, 15, 12
MAX_NEXT_STEPS = 3
MAX_QUESTION_WORDS = 20
MAX_RX_LINE_WORDS = 30
MAX_ATTENTION_LINES = 6
MAX_DEFAULT_WORDS = 450  # about three phone screens; a typical case is about two (300 words)
log = logging.getLogger("advisorai.casemodel.brief")
TOLERANCE = 1  # a line may run this many words over its limit before it is a hit

# Labels that say "nothing to see": never shown in the default view. If it matters, it is a question for the doctor.
BANNED = re.compile(
    r"cannot be judged|can ?not be judged|could not be judged|not classified|unclassified|not enough information|"
    r"\bunknown\b|\bn/a\b|not available|no information|not applicable",
    re.I,
)
FREQUENCY = re.compile(
    r"\b(all the time|every day|daily|severe|severely|constantly|always|continuous\w*|non-?stop)\b", re.I
)
FIRST_PERSON = re.compile(r"\b(?:i|i'm|i've|my|me|myself)\b", re.I)
_COUNT_LINE = re.compile(r"\b(\d+) of your (\d+) (?:test )?results? (?:needs?) attention\b", re.I)
_DAYS = re.compile(r"\b(\d+) days?\b")
_WEEKS = re.compile(r"\b\d+ weeks?\b", re.I)


def words(text: str) -> list[str]:
    return re.findall(r"[\w'/%.-]+", text)


def n_words(text: str) -> int:
    return len(words(text))


def shorten(text: str, limit: int) -> str:
    """The text cut to `limit` words at the last clause or sentence boundary that fits, never mid-phrase when a boundary
    exists, and never with a trailing connecting word."""
    if n_words(text) <= limit:
        return text
    parts = re.split(r"(?<=[.;:,])\s+", text)
    out = ""
    for part in parts:
        trial = f"{out} {part}".strip()
        if n_words(trial) > limit:
            break
        out = trial
    if not out:
        out = " ".join(text.split()[:limit])
    out = re.sub(
        r"\b(and|or|with|because|but|which|that|for|of|to|the|a|an)\W*$", "", out.strip(), flags=re.I
    )
    return out.rstrip(" ,;:") + ("." if not out.rstrip().endswith((".", "?", "!")) else "")


def say(item: Any, lang: str = "en") -> str:
    if isinstance(item, dict) and "en" in item:
        return str(item.get(lang) or item["en"])
    return str(item or "")


# ── what the default view shows ─────────────────────────────────────────────────────────────────────────
def default_view(report: dict[str, Any], lang: str = "en") -> dict[str, list[str]]:
    """The texts of the default view, by section, in the person's language."""

    def t(x: Any) -> str:
        return say(x, lang)

    rx = report.get("rx_lines") or []
    short = report.get("tests_short") or {}
    return {
        "in_short": [t(i["text"]) for i in report.get("in_short", [])],
        "symptoms": [t(i["text"]) for i in report.get("symptoms", [])],
        "conditions": [t(c["text"]) for c in report.get("conditions", [])],
        "conditions_why": [t(c["why"]) for c in report.get("conditions", [])],
        "conditions_confirm": [t(c["confirm"]) for c in report.get("conditions", []) if c.get("confirm")],
        "prescription": [t(i["text"]) for i in rx]
        + ([t(report["rx_status"])] if report.get("rx_status") else []),
        "tests": [t(i["text"]) for i in short.get("attention", [])]
        + ([t(short["normal_line"])] if short.get("normal_line") else [])
        + [t(i["text"]) for i in short.get("other_reports", [])],
        "next_steps": [t(i["text"]) for i in report.get("next_steps_short", [])],
        "questions": [q["text"] for q in report.get("questions", {}).get("current", [])],
    }


def length_words(view: dict[str, list[str]]) -> int:
    return sum(n_words(x) for xs in view.values() for x in xs)


def _illness_day(report: dict[str, Any]) -> int | None:
    d = report.get("day_of_illness")
    return int(d["day"]) if d else None


def violations(
    report: dict[str, Any], source_text: str = "", case: CaseModel | None = None
) -> list[tuple[str, str, str]]:
    """(code, section, short detail) for every rule the report breaks. Content-light: never the person's words."""
    out: list[tuple[str, str, str]] = []
    view = default_view(report)
    src = source_text.lower()

    def hit(code: str, section: str, detail: str = "") -> None:
        out.append((code, section, detail))

    if len(view["in_short"]) > MAX_SHORT_LINES:
        hit("in_short_too_many", "in_short", str(len(view["in_short"])))
    for x in view["in_short"]:
        if n_words(x) > MAX_SHORT_WORDS + TOLERANCE:
            hit("in_short_line_too_long", "in_short", str(n_words(x)))
    if len(view["symptoms"]) > MAX_SYMPTOMS:
        hit("symptoms_too_many", "symptoms", str(len(view["symptoms"])))
    for x in view["symptoms"]:
        if n_words(x) > MAX_SYMPTOM_WORDS + 6:  # "Fever, on and off, for about 17 days" is a short line
            hit("symptom_line_too_long", "symptoms", str(n_words(x)))
        if FIRST_PERSON.search(x):
            hit("symptom_first_person", "symptoms")
        if (FREQUENCY.search(x) and not FREQUENCY.search(src)) or (
            (m := FREQUENCY.search(x)) and m.group(0).lower() not in src
        ):
            hit("unsupported_frequency_word", "symptoms")
    if any(i.get("group") == "other" for i in report.get("symptoms", [])):
        hit("symptom_in_other_group", "symptoms")
    if len(view["conditions"]) > MAX_CONDITIONS:
        hit("conditions_too_many", "conditions", str(len(view["conditions"])))
    for x in view["conditions_why"]:
        if n_words(x) > MAX_WHY_WORDS + TOLERANCE:
            hit("condition_why_too_long", "conditions", str(n_words(x)))
    for x in view["conditions_confirm"]:
        if n_words(x) > MAX_CONFIRM_WORDS + TOLERANCE:
            hit("condition_confirm_too_long", "conditions", str(n_words(x)))
    for x in view["prescription"]:
        if n_words(x) > MAX_RX_LINE_WORDS:
            hit("prescription_line_too_long", "prescription", str(n_words(x)))
    if len(report.get("tests_short", {}).get("attention", [])) > MAX_ATTENTION_LINES:
        hit("too_many_test_lines", "tests")
    if len(view["next_steps"]) > MAX_NEXT_STEPS:
        hit("next_steps_too_many", "next_steps", str(len(view["next_steps"])))
    for audience in ("current", "second"):
        for q in report.get("questions", {}).get(audience, []):
            if n_words(q["text"]) > MAX_QUESTION_WORDS + TOLERANCE:
                hit("question_too_long", "questions", str(n_words(q["text"])))
    for section, xs in view.items():
        if section == "questions":
            continue
        for x in xs:
            if BANNED.search(x):
                hit("banned_label", section)
    # duplicates and overlaps inside one section
    for section in ("symptoms", "in_short", "next_steps"):
        xs = view[section]
        for i, a in enumerate(xs):
            if any(quality.near_duplicate(a, b, 0.8) for b in xs[:i]):
                hit("duplicate_line", section)
    # one timeline: the same illness must not be 19 days in one line and 2 weeks in another
    day = _illness_day(report)
    texts = view["symptoms"] + view["in_short"]
    if any(_WEEKS.search(x) for x in texts) and any(_DAYS.search(x) for x in texts):
        hit("mixed_duration_units", "symptoms")
    if day:
        for x in view["symptoms"]:
            for m in _DAYS.finditer(x):
                n = int(m.group(1))
                if n != day and abs(n - day) <= 7 and n >= 7:
                    hit("inconsistent_duration", "symptoms", f"{n} vs {day}")
    # counts
    shorts = report.get("tests_short") or {}
    for x in view["in_short"]:
        if (m := _COUNT_LINE.search(x)) and report.get("tests_glance") is not None:
            g = report["tests_glance"]
            total = len(g["normal"]) + len(g["attention"])
            if (int(m.group(1)), int(m.group(2))) != (len(g["attention"]), total):
                hit(
                    "wrong_attention_count",
                    "in_short",
                    f"{m.group(1)}/{m.group(2)} vs {len(g['attention'])}/{total}",
                )
    if (
        shorts.get("attention") is not None
        and report.get("tests_glance") is not None
        and len(shorts["attention"]) != min(len(report["tests_glance"]["attention"]), MAX_ATTENTION_LINES)
    ):
        hit("wrong_attention_count", "tests", "lines vs glance")
    if case is not None:
        n_meds = len(
            {
                m.name.lower()
                for m in case.medications
                if (m.has_prescription or m.source == "explicit") and m.name != "UNREADABLE"
            }
        )
        n_bad = sum(1 for m in case.medications if m.name == "UNREADABLE")
        have = len(report.get("rx_lines") or [])
        if have != n_meds:
            hit("medicine_count_mismatch", "prescription", f"{have} vs {n_meds}")
        if n_bad and not any("could not be read" in say(n.get("text")) for n in report.get("notes", [])):
            hit("unreadable_not_mentioned", "prescription")
    if length_words(view) > MAX_DEFAULT_WORDS:
        hit("default_view_too_long", "report", str(length_words(view)))
    return out


# ── automatic fixes ─────────────────────────────────────────────────────────────────────────────────────
def _shorten_text4(t: Any, limit: int) -> None:
    if isinstance(t, dict):
        for k in ("en", "simple", "hi", "hinglish"):
            if isinstance(t.get(k), str) and (k in ("en", "simple") or t[k] != t.get("en")):
                t[k] = shorten(t[k], limit)


def _strip_banned(t: Any) -> bool:
    changed = False
    if isinstance(t, dict):
        for k in ("en", "simple"):
            if isinstance(t.get(k), str) and BANNED.search(t[k]):
                t[k] = BANNED.sub("", t[k]).replace("  ", " ").strip(" ,;:-")
                changed = True
    return changed


# Trim order: lower tier goes first; inside a tier the last line goes first. `floor` lines always stay.
TRIM_TIER = {"symptoms": 0, "next_steps_short": 1, "conditions": 2, "in_short": 3}
TRIM_FLOOR = {"symptoms": 3, "next_steps_short": 1, "conditions": 1, "in_short": 3}
_PROTECT_FLAGS = ("must_not_miss", "urgent", "emergency", "medicine_safety")


def is_protected(line: Any) -> bool:
    """A line that is never trimmed: an emergency, a must-not-miss possibility or a medicine-safety line."""
    if not isinstance(line, dict):
        return False
    if any(line.get(k) for k in _PROTECT_FLAGS):
        return True
    if "medicine_safety" in (line.get("kind"), line.get("section"), line.get("group")):
        return True
    from app.safety.warning_signs import red_flag_text  # late: keeps this module's imports as they were

    return red_flag_text(say(line.get("text", "")))


def trim_candidate(report: dict[str, Any]) -> tuple[str, int] | None:
    """The (section, index) of the lowest-priority line that may go, or None when only protected or floor lines are left."""
    for key in sorted(TRIM_TIER, key=TRIM_TIER.__getitem__):
        seq = report.get(key)
        if not isinstance(seq, list):
            continue
        for idx in range(len(seq) - 1, -1, -1):
            if len(seq) > TRIM_FLOOR[key] and not is_protected(seq[idx]):
                return key, idx
    return None


def enforce(report: dict[str, Any], case: CaseModel | None, source_text: str = "") -> list[quality.Fix]:
    """Fix what the rules found: cut lists to their limits, shorten lines at a clause, drop banned labels and frequency
    words the sources did not use, remove duplicates, rewrite a wrong count, and trim the default view to its length.
    Returns the fixes (codes only) for the administrator's log."""
    fixes: list[quality.Fix] = []

    def note(code: str, section: str) -> None:
        fixes.append(quality.Fix(code, section, "fixed automatically"))

    # lists to their limits
    for key, limit, code in (
        ("in_short", MAX_SHORT_LINES, "in_short_too_many"),
        ("symptoms", MAX_SYMPTOMS, "symptoms_too_many"),
        ("conditions", MAX_CONDITIONS, "conditions_too_many"),
        ("next_steps_short", MAX_NEXT_STEPS, "next_steps_too_many"),
    ):
        if isinstance(report.get(key), list) and len(report[key]) > limit:
            report[key] = report[key][:limit]
            note(code, key)
    # symptoms: no first-person text, no unsupported frequency words, no duplicates, nothing in "other"
    src = source_text.lower()
    kept: list[dict[str, Any]] = []
    for item in report.get("symptoms", []):
        txt = item["text"]
        for k in ("en", "simple"):
            v = txt.get(k, "")
            if FIRST_PERSON.search(v):
                txt[k] = clean_phrase(v)
                note("symptom_first_person", "symptoms")
            m = FREQUENCY.search(txt[k])
            if m and m.group(0).lower() not in src:
                txt[k] = re.sub(rf"\s*,?\s*{re.escape(m.group(0))}", "", txt[k], flags=re.I).strip(" ,")
                note("unsupported_frequency_word", "symptoms")
        if item.get("group") == "other":
            item["group"] = "whole_body"
            note("symptom_in_other_group", "symptoms")
        if any(quality.near_duplicate(say(txt), say(k["text"]), 0.8) for k in kept):
            note("duplicate_line", "symptoms")
            continue
        kept.append(item)
    if "symptoms" in report:
        report["symptoms"] = kept
    # shorten lines
    for item in report.get("in_short", []):
        if n_words(say(item["text"])) > MAX_SHORT_WORDS + TOLERANCE:
            _shorten_text4(item["text"], MAX_SHORT_WORDS)
            note("in_short_line_too_long", "in_short")
    for c in report.get("conditions", []):
        if n_words(say(c["why"])) > MAX_WHY_WORDS + TOLERANCE:
            _shorten_text4(c["why"], MAX_WHY_WORDS)
            note("condition_why_too_long", "conditions")
        if c.get("confirm") and n_words(say(c["confirm"])) > MAX_CONFIRM_WORDS + TOLERANCE:
            _shorten_text4(c["confirm"], MAX_CONFIRM_WORDS)
            note("condition_confirm_too_long", "conditions")
    # banned labels in every default-view text
    for key in ("in_short", "symptoms", "next_steps_short", "rx_lines"):
        for item in report.get(key, []) or []:
            if _strip_banned(item["text"]):
                note("banned_label", key)
    short = report.get("tests_short") or {}
    for item in short.get("attention", []) + short.get("other_reports", []):
        if _strip_banned(item["text"]):
            note("banned_label", "tests")
    # a wrong "X of your N results need attention" count is rewritten from the results themselves
    g = report.get("tests_glance")
    if g is not None:
        total = len(g["normal"]) + len(g["attention"])
        for item in report.get("in_short", []):
            for k in ("en", "simple"):
                m = _COUNT_LINE.search(item["text"].get(k, ""))
                if m and (int(m.group(1)), int(m.group(2))) != (len(g["attention"]), total):
                    verb = "needs" if len(g["attention"]) == 1 else "need"
                    item["text"][k] = _COUNT_LINE.sub(
                        f"{len(g['attention'])} of your {total} results {verb} attention", item["text"][k]
                    )
                    note("wrong_attention_count", "in_short")
    # the length of the default view: trim by PRIORITY, lowest first, until it fits. Never an emergency,
    # must-not-miss or medicine-safety line; each trimmed line is logged (position and size only, never its text).
    view = default_view(report)
    while length_words(view) > MAX_DEFAULT_WORDS:
        cand = trim_candidate(report)
        if cand is None:  # only protected or floor lines are left: stated, never silent
            fixes.append(quality.Fix("default_view_untrimmable", "report", "only protected lines are left"))
            log.warning("default_view_untrimmable words=%d", length_words(view))
            break
        key, idx = cand
        line = report[key].pop(idx)
        size = n_words(say(line.get("text", ""))) if isinstance(line, dict) else 0
        fixes.append(
            quality.Fix(
                "default_view_too_long",
                key,
                f"line {idx + 1} removed (priority {TRIM_TIER[key]}, {size} words)",
            )
        )
        log.info(
            "default_view_trimmed section=%s line=%d priority=%d words=%d", key, idx + 1, TRIM_TIER[key], size
        )
        view = default_view(report)
    return fixes


# ── plain phrases for symptoms ──────────────────────────────────────────────────────────────────────────
_LEAD = re.compile(
    r"^(?:it is |it's |it was |it has been )?(?:(?:very |quite )?difficult for me to|hard for me to|i (?:am|have been|was|feel|have|get|am having|keep)|"
    r"i'?m|i'?ve(?: been| got)?|my|me|there is|there's)\s+",
    re.I,
)
_TAIL = re.compile(
    r"\s+(?:for (?:about |around |nearly )?\d+.*|since .*|from last .*|very much|properly|completely|fully)$",
    re.I,
)


def clean_phrase(raw: str, limit: int = 5) -> str:
    """ "I am feeling dizzy when I stand up." -> "Dizzy when stand up": a short plain phrase, never first person, never a
    sentence copied from the person. At most `limit` words, capitalised."""
    s = " ".join(raw.replace("\n", " ").split()).strip(" .,;")
    s = re.split(r"[.;]| but | and then ", s, maxsplit=1)[0]
    for _ in range(3):
        s = _LEAD.sub("", s)
    s = re.sub(r"^(?:feeling|feel|getting)\s+", "", s, flags=re.I)
    s = _TAIL.sub("", s)
    s = re.sub(r"\b(?:i|my|me)\b\s*", "", s, flags=re.I)
    ws = s.split()[:limit]
    s = " ".join(ws).strip(" ,;")
    return (s[:1].upper() + s[1:]) if s else "Not feeling well"


_TITLE_FIRST = (
    "fever",
    "cough",
    "chest pain",
    "breath",
    "pain",
    "swelling",
    "vomit",
    "diarr",
    "rash",
    "dizz",
    "head",
)


def priority(name: str) -> int:
    """How much a symptom leads a title or a summary line: fever and cough before a sore finger before general tiredness."""
    return next((i for i, w in enumerate(_TITLE_FIRST) if w in name.lower()), 99)


def title_for(report: dict[str, Any], today: date) -> str:
    """A short case title from the main problems and the date: "Fever and cough (13 Oct)". It only uses what the symptoms
    and the possible conditions of THIS case say, never an unrelated body part or condition."""
    names = [say(i.get("label") or i["text"]).split(",")[0].strip() for i in report.get("symptoms", [])]
    names = [
        n for n in names if n and not n.lower().startswith(("weak", "poor sleep", "low appetite"))
    ] or names
    names.sort(key=priority)
    types = [t["type"] for t in report.get("case_types", [])]
    conds = [say(c.get("short") or c["text"]) for c in report.get("conditions", [])]
    when = f"{today.day} {today.strftime('%b')}"
    if "injury" in types and conds:
        base = re.sub(r"^(?:an?|the) ", "", conds[0])
        return f"{base[:1].upper() + base[1:]} ({when})"
    if "long_term" in types and conds:
        base = re.sub(r"^(?:an?|the) ", "", conds[0])
        return f"{base[:1].upper() + base[1:]} ({when})"
    if names:
        first = names[0][:1].upper() + names[0][1:].lower()
        base = f"{first} and {names[1].lower()}" if len(names) > 1 else first
        return f"{base} ({when})"
    return f"Health review ({when})"
