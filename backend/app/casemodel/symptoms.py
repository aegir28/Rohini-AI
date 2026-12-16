"""Symptoms, found by Rohini AI itself in every source (not the person's job): a prescription's "C/O" line, the clinical
history printed on a lab or imaging report, a doctor's note, a discharge summary, a vital sign that shows one (a
temperature of 101.2 F is a fever; a low oxygen level is a breathing problem) and the person's own words.

The same symptom from several sources is ONE symptom: it keeps the longest known duration, with the timeline maths
done on the dates (a document dated 29/09 that says "day 4" puts the start on 26/09). Short forms and Indian clinical
shorthand are read through registry/abbreviations.yaml. Negated symptoms ("no cough") are never listed.
Pure code; nothing here diagnoses."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from app.casemodel import glossary
from app.casemodel.entities import CaseModel, Symptom

_NEG = re.compile(r"\b(no|not|nil|denies|denied|without|absent|negative for|n/?a)\b[^,;.]{0,25}$", re.I)
_NUMW = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
_UNIT_DAYS = {
    "d": 1,
    "day": 1,
    "days": 1,
    "w": 7,
    "wk": 7,
    "wks": 7,
    "week": 7,
    "weeks": 7,
    "m": 30,
    "month": 30,
    "months": 30,
}
_SLASH = re.compile(r"\bx?\s*(\d{1,3})\s*/\s*(7|52|12)\b(?!\s*/\d)", re.I)  # x 3/7 = 3 days
_LONG = re.compile(
    r"\b(?:for|since|x|from|past|last|over|about|around|nearly|almost)?\s*(?:about|around|nearly|almost|~)?\s*"
    r"(?:(\d{1,3}(?:\.\d+)?)\s*[- ]?\s*(days?|d|weeks?|wks?|w|months?)|(a|an|one|two|three|four|five|six|seven|eight|nine|ten)\s*[- ]\s*"
    r"(days?|weeks?|wks?|months?))\b",
    re.I,
)
_YESTERDAY = re.compile(r"\bsince yesterday\b", re.I)
_LAST_WEEK = re.compile(r"\bsince last week\b", re.I)
_ON_OFF = re.compile(
    r"\bon and off\b|\bcomes? and goes?\b|\bcoming and going\b|\bintermittent\w*\b|\bcame back\b|\brecurr\w+\b|\bagain\b|\bspik\w+\b",
    re.I,
)
_WORSE = re.compile(r"\bgetting worse\b|\bworsening\b|\bworse\b|\bincreasing\b", re.I)
_BETTER = re.compile(r"\bgetting better\b|\bimprov\w+\b|\breducing\b|\bsettling\b", re.I)
_CONSTANT = re.compile(
    r"\bconstant\w*\b|\ball the time\b|\bcontinuous\w*\b|\bpersistent\b|\bnon-?stop\b", re.I
)
_ONGOING = re.compile(r"\b(still|ongoing|continu\w+|persist\w+|not gone|since)\b", re.I)
_SPLIT = re.compile(r"\s*(?:,|;|\band\b|\bwith\b|\+|&|\n|\bplus\b)\s*", re.I)
_LINE_MARK = re.compile(
    r"^\s*(?P<mark>c/o|k/c/o|kco|co|cc|hx|h/o|complaints?|presenting complaints?|chief complaints?|clinical (?:history|notes?)|"
    r"history|symptoms?)\s*[:\-.]*\s*(?P<rest>.*)$",
    re.I,
)
_TEMP = re.compile(
    r"\btemp(?:erature)?\b[^0-9\n]{0,12}(\d{2,3}(?:\.\d)?)\s*(?:°|deg(?:rees?)?)?\s*(f|c)?\b", re.I
)
_SPO2 = re.compile(r"\bspo2\b[^0-9\n]{0,8}(\d{2,3})", re.I)
_PULSE = re.compile(r"\b(?:pulse|pr|hr|heart rate)\b[^0-9\n]{0,8}(\d{2,3})", re.I)
MAX_SYMPTOMS = 14


@dataclass(frozen=True)
class Finding:
    key: str | None
    name: str
    days: float | None
    pattern: str | None
    current: bool
    quote: str
    doc_id: str | None  # None = the person's own words
    asof: date | None
    how: str | None = None


def _whole(days: float | None) -> int | None:
    """Entities keep whole days; `days_in` keeps the fraction (3.5 days)."""
    return None if days is None else max(1, int(days + 0.5))


def days_in(text: str) -> float | None:
    """The longest duration written in `text`, in days: "x 3/7", "for 2 weeks", "since yesterday", "5 days"."""
    best: float | None = None

    def keep(n: float) -> None:
        nonlocal best
        best = n if best is None else max(best, n)

    for m in _SLASH.finditer(text):
        n, unit = int(m.group(1)), m.group(2)
        keep(n * {"7": 1, "52": 7, "12": 30}[unit])
    for m in _LONG.finditer(text):
        raw = (m.group(1) or m.group(3)).lower()
        amount: float = (
            (float(raw) if "." in raw else int(raw)) if raw.replace(".", "").isdigit() else _NUMW[raw]
        )
        unit = (m.group(2) or m.group(4)).lower()
        keep(amount * _UNIT_DAYS.get(unit, _UNIT_DAYS.get(unit.rstrip("s"), 1)))
    if _YESTERDAY.search(text):
        keep(1)
    if _LAST_WEEK.search(text):
        keep(7)
    return best


# How often or when, in the words a source can use. Only a phrase the source wrote is ever shown (never "all the time" or
# "daily" added by Rohini AI); a variant is mapped to one plain wording of the same meaning.
_HOW = (
    (re.compile(r"\bon and off\b", re.I), "on and off"),
    (
        re.compile(
            r"\bon exertion\b|\bexertion\b|\bclimb\w* stairs\b|\bwhile walking\b|\bon exercise\b", re.I
        ),
        "on exertion",
    ),
    (re.compile(r"\bsometimes\b|\bat times\b|\bnow and then\b|\bfrom time to time\b", re.I), "occasional"),
    (re.compile(r"\bcomes? and goes?\b|\bcoming and going\b", re.I), "comes and goes"),
    (re.compile(r"\bintermittent\w*\b", re.I), "intermittent (comes and goes)"),
    (re.compile(r"\boccasional\w*\b", re.I), "occasional"),
    (re.compile(r"\bat night\b|\bnight[- ]?time\b|\bnocturnal\b", re.I), "at night"),
    (re.compile(r"\bin the (?:early )?morning\b", re.I), "in the morning"),
    (re.compile(r"\bafter (?:meals|eating|food)\b", re.I), "after meals"),
    (re.compile(r"\bgetting worse\b|\bworsening\b", re.I), "getting worse"),
    (re.compile(r"\bgetting better\b|\bimproving\b", re.I), "getting better"),
    (re.compile(r"\ball the time\b", re.I), "all the time"),
    (re.compile(r"\b(?:every day|daily)\b", re.I), "every day"),
    (re.compile(r"\bpersistent(?:ly)?\b", re.I), "persistent"),
    (re.compile(r"\bconstant(?:ly)?\b|\bcontinuous(?:ly)?\b", re.I), "constant"),
)


_AFFECTS_SLEEP = re.compile(
    r"\b(?:affect\w*|disturb\w*|interrupt\w*|spoil\w*|ruin\w*|disrupt\w*)\b[^.,;]{0,15}\bsleep\b|"
    r"\bsleep\b[^.,;]{0,15}\b(?:disturbed|affected|interrupted|disrupted)\b|\b(?:wakes?|waking) (?:me )?up (?:at night|in the night)\b",
    re.I,
)


def how_in(text: str, effects: bool = False) -> str | None:
    """The first frequency or timing phrase the source itself wrote, in one plain wording (plus "affects sleep" when
    the source says the symptom disturbs sleep)."""
    found: list[str] = []
    for rx, plain in _HOW:
        if rx.search(text):
            found.append(plain)
            break
    if (
        effects
        and _AFFECTS_SLEEP.search(text)
        and not re.search(r"\bpoor sleep|trouble sleeping|insomnia", text, re.I)
    ):
        found.append("affects sleep")
    return ", ".join(found) if found else None


def pattern_in(text: str) -> Any:
    if _ON_OFF.search(text):
        return "on_and_off"
    if _WORSE.search(text):
        return "worse"
    if _BETTER.search(text):
        return "better"
    if _CONSTANT.search(text):
        return "constant"
    return None


def _negated(segment: str, start: int) -> bool:
    return bool(_NEG.search(segment[:start]))


_CAUSE = re.compile(r"\b(?:because of|due to|caused by|owing to)\b", re.I)
_KEEP_TOGETHER = re.compile(
    r"\b(?:on and off|comes? and goes?|coming and going|ups? and downs?|back and forth|cough and cold)\b",
    re.I,
)
_CLAUSE = re.compile(r"\s*(?:,|;|\band\b|\bbut\b|\bwhile\b)\s*", re.I)


def merge_how(a: str | None, b: str | None) -> str | None:
    """Two readings of how a symptom behaves, as one comma-separated phrase without repeats."""
    parts = [p.strip() for x in (a, b) if x for p in x.split(",") if p.strip()]
    return ", ".join(dict.fromkeys(parts)) or None


def _groups(text: str) -> list[str]:
    """The clauses of a sentence, each holding one symptom and what is said about it. A clause that names no symptom
    ("it affects my sleep") belongs to the clause before it."""
    groups: list[str] = []
    keep = _KEEP_TOGETHER.sub(
        lambda m: m.group(0).replace(" ", "_"), text
    )  # "comes and goes" is not two clauses
    for clause in (c.replace("_", " ") for c in _CLAUSE.split(keep)):
        if not clause.strip():
            continue
        if glossary.all_matches("symptoms", clause) or not groups:
            groups.append(clause)
        else:
            groups[-1] = f"{groups[-1]} {clause}"
    return groups


def _from_segment(
    segment: str, quote: str, doc_id: str | None, asof: date | None, own: bool
) -> list[Finding]:
    """Findings of one sentence. Each symptom takes its pattern and frequency word only from ITS clause (never one word
    for all), and "X because of the Y" links X to Y."""
    text = glossary.expand_terms(segment)
    cause_name: str | None = None
    parts = [text]
    cm = _CAUSE.search(text)
    if cm:
        effect, cause = text[: cm.start()], text[cm.end() :]
        keys = glossary.all_matches("symptoms", cause)
        if keys:
            cause_name = str(glossary.explanations()["symptoms"][keys[0]]["name"]["en"]).lower()
            parts = [effect, cause]
    sentence_days = days_in(segment)
    out: list[Finding] = []
    for part_no, part in enumerate(parts):
        for group in _groups(part):
            for key in glossary.all_matches("symptoms", group):
                entry = glossary.explanations()["symptoms"][key]
                hit = next((m for rx in entry["_rx"] if (m := rx.search(group))), None)
                if hit is None or _negated(group, hit.start()):
                    continue
                how = how_in(group, effects=key != "sleep_trouble")
                if cause_name and part_no == 0 and cause_name != str(entry["name"]["en"]).lower():
                    how = merge_how(how, f"because of the {cause_name}")
                out.append(
                    Finding(
                        key=key,
                        name=str(entry["name"]["en"]),
                        days=days_in(group) if days_in(group) is not None else sentence_days,
                        pattern=pattern_in(group),
                        current=own or bool(_ONGOING.search(group)),
                        quote=quote.strip()[:160],
                        doc_id=doc_id,
                        asof=asof,
                        how=how,
                    )
                )
    return out


# A list of allergies or of past illnesses names reactions and old problems, not what the person has now:
# "Allergies: aspirin - wheeze", "My history: insomnia", "पुरानी बीमारी: ...". Such a sentence gives no current symptom,
# and in "I am allergic to sulfa, it gives me a rash" nothing after the allergy is read as a symptom.
_NOT_CURRENT_START = re.compile(
    r"^\s*(?:(?:known |drug |food )?allerg(?:y|ies|ic)\b|एलर्जी|(?:my |past |medical |previous |old )+(?:medical )?history\b|"
    r"history\s*(?:of\b|[:\-])|known case of|k/?c/?o\b|(?:existing|other|previous|past|old) (?:conditions?|illness(?:es)?|problems?)\s*[:\-]|"
    r"पुरानी (?:बीमारी|बीमारियाँ|बीमारियां)|purani bimari|pichhli bimari)",
    re.I,
)
_ALLERGY_MID = re.compile(r"\b(?:allergic|allergy|allergies)\b|एलर्जी", re.I)


def current_part(sentence: str) -> str:
    """The part of a sentence that can describe what the person has now ("" when none)."""
    if _NOT_CURRENT_START.search(sentence):
        return ""
    m = _ALLERGY_MID.search(sentence)
    return sentence[: m.start()] if m else sentence


_SENTENCE = re.compile(
    r"(?<=[.!?])\s+|(?<=[।॥])\s*"
)  # "3.5 days" stays whole; Hindi ends a sentence with "।"


def scan_text(text: str, doc_id: str | None, asof: date | None, *, narrative: bool = False) -> list[Finding]:
    """Symptoms named in `text`. A document is read on its complaint lines ("C/O", "Complaints", "Clinical history",
    "Hx", "Symptoms"); the person's own words (`narrative`) are read sentence by sentence."""
    found: list[Finding] = []
    for line in text.splitlines():
        if narrative:
            for sentence in _SENTENCE.split(line):
                part = current_part(sentence)
                if part.strip():
                    found.extend(_from_segment(part, sentence, doc_id, asof, True))
            continue
        m = _LINE_MARK.match(line)
        if not m:
            continue
        rest = m.group("rest")
        # a duration written once for the whole line ("C/O fever, cough x 3/7") belongs to every symptom on it
        line_days, line_pattern = days_in(rest), pattern_in(rest)
        for seg in _SPLIT.split(rest):
            if not seg.strip():
                continue
            for f in _from_segment(seg, line, doc_id, asof, False):
                found.append(
                    Finding(
                        f.key,
                        f.name,
                        f.days if f.days is not None else line_days,
                        f.pattern or line_pattern,
                        f.current,
                        f.quote,
                        f.doc_id,
                        f.asof,
                        f.how or how_in(rest),
                    )
                )
    return found


def vital_findings(text: str, doc_id: str | None, asof: date | None) -> list[Finding]:
    """A vital sign that shows a symptom: a temperature of 99.5 F / 37.5 C or more is a fever, an oxygen level under 94
    is trouble breathing, a pulse over 100 is a fast heartbeat."""
    out: list[Finding] = []
    for m in _TEMP.finditer(text):
        v = float(m.group(1))
        unit = (m.group(2) or ("c" if v < 50 else "f")).lower()
        f = v * 9 / 5 + 32 if unit == "c" else v
        if 95 <= f <= 110 and f >= 99.5:
            out.append(Finding("fever", "Fever", None, None, False, m.group(0).strip(), doc_id, asof))
    for m in _SPO2.finditer(text):
        if 50 <= int(m.group(1)) < 94:
            out.append(
                Finding(
                    "breathless", "Trouble breathing", None, None, False, m.group(0).strip(), doc_id, asof
                )
            )
    for m in _PULSE.finditer(text):
        if 100 < int(m.group(1)) <= 220:
            out.append(
                Finding(
                    "palpitations", "Heart beating fast", None, None, False, m.group(0).strip(), doc_id, asof
                )
            )
    return out


def _parse(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(iso) if iso else None
    except ValueError:
        return None


def enrich(
    case: CaseModel,
    docs: list[Any],
    doc_dates: dict[str, date | None],
    own_text: str,
    new_id: Callable[[str], str],
) -> None:
    """Add the symptoms found in the sources that the extracted facts missed, then merge the same symptom into one."""
    findings: list[Finding] = []
    for d in docs:
        asof = doc_dates.get(d.doc_id)
        findings += scan_text(d.text, d.doc_id, asof)
        findings += vital_findings(d.text, d.doc_id, asof)
    if own_text.strip():
        findings += scan_text(own_text, None, None, narrative=True)
    by_key = {s.key: s for s in case.symptoms if s.key}
    # 1. give every extracted symptom its glossary key and the facts we can read from its own words
    for s in case.symptoms:
        s.key = s.key or glossary.match("symptoms", glossary.expand_terms(s.name))
        spec = glossary.explanations()["symptoms"].get(s.key) if s.key else None
        if spec and spec.get("entity_name") and not any(_where(s.name)):
            s.name = str(
                spec["entity_name"]
            )  # "My appetite has decreased" is "low appetite" everywhere in the report
        elif re.search(r"\b(?:i|i'm|i've|my|me)\b", s.name, re.I) or len(s.name.split()) > 7:
            s.name = clean_phrase_name(s.name)
        text = f"{s.name} {s.quote or ''}"
        s.duration_days = s.duration_days or _whole(days_in(s.name)) or _whole(days_in(s.quote or ""))
        s.pattern = s.pattern or pattern_in(text)
        s.how = s.how or how_in(text)
        s.current = s.current or s.source == "user_reported" or bool(_ONGOING.search(text))
        s.sources = list(
            dict.fromkeys([*s.sources, "you" if s.doc_id in (None, "own_description") else s.doc_id])
        )
        by_key = {x.key: x for x in case.symptoms if x.key}
    # 2. symptoms the documents or the person's words name that the facts did not
    for f in findings:
        if f.key is None:
            continue
        have = by_key.get(f.key)
        if have is None:
            src = "user_reported" if f.doc_id is None else "explicit"
            ent = Symptom(
                id=new_id("sym"),
                source=src,
                extractor="symptoms_v1",
                doc_id=f.doc_id or "own_description",
                page=1,
                quote=f.quote,
                confidence=0.8 if f.doc_id else 0.7,
                name=(glossary.explanations()["symptoms"][f.key].get("entity_name") or f.name).lower()
                if f.key and not any(_where(f.name))
                else f.name,
                key=f.key,
                duration_days=_whole(f.days),
                asof=f.asof.isoformat() if f.asof else None,
                pattern=f.pattern,
                how=f.how,
                current=f.current,
                sources=[f.doc_id or "you"],
                ongoing=True if f.current else None,
            )
            case.symptoms.append(ent)
            by_key[f.key] = ent
        else:
            have.sources = list(dict.fromkeys([*have.sources, f.doc_id or "you"]))
            if f.days is not None and (have.duration_days is None or f.days > have.duration_days):
                have.duration_days, have.asof = _whole(f.days), (f.asof.isoformat() if f.asof else have.asof)
            have.pattern = have.pattern or f.pattern  # type: ignore[assignment]
            have.how = merge_how(have.how, f.how)
            have.current = have.current or f.current
    # 3. merge duplicates (the same key from several sources) into the entity with the best source
    merged: list[Symptom] = []
    rank = {"explicit": 0, "user_reported": 1, "derived": 2, "ai_observed": 3}
    for s in sorted(case.symptoms, key=lambda x: (rank.get(x.source, 9), -(x.duration_days or 0))):
        keep = next(
            (
                m
                for m in merged
                if (m.key and m.key == s.key and _same_place(m.name, s.name))
                or (not s.key and not m.key and m.name.lower() == s.name.lower())
            ),
            None,
        )
        if keep is None:
            merged.append(s)
            continue
        keep.sources = list(dict.fromkeys([*keep.sources, *s.sources]))
        if (s.duration_days or 0) > (keep.duration_days or 0):
            keep.duration_days, keep.asof = s.duration_days, s.asof
        keep.pattern = keep.pattern or s.pattern
        keep.how = merge_how(keep.how, s.how)
        keep.current = keep.current or s.current
        keep.ongoing = keep.ongoing or s.ongoing
    # keep the original order of first appearance
    order = {s.id: i for i, s in enumerate(case.symptoms)}
    case.symptoms = sorted(merged, key=lambda s: order.get(s.id, 999))[:MAX_SYMPTOMS]
    # 4. the illness onset worked out from "day N of fever" fixes the start of that symptom
    for ev in case.events:
        if ev.event_type == "onset" and ev.extractor == "illness_v1" and ev.date:
            what = ev.label.split(" ")[0].lower()
            sym = next(
                (
                    s
                    for s in case.symptoms
                    if s.key == what or (what in ("illness", "symptoms") and s.key == "fever")
                ),
                None,
            )
            if sym is not None:
                sym.onset_date, sym.current = ev.date, True
    for s in case.symptoms:
        if s.onset_date is None and s.duration_days and s.asof:
            base = _parse(s.asof)
            if base:
                s.onset_date = (base - timedelta(days=s.duration_days)).isoformat()


_SIDE = re.compile(r"\b(right|left|both)\b", re.I)
_PART = {
    "finger": r"finger|thumb|index|middle|ring|little",
    "hand": r"hand|palm|knuckle",
    "wrist": r"wrist",
    "arm": r"arm|elbow|forearm",
    "shoulder": r"shoulder",
    "leg": r"leg|thigh|calf|shin",
    "knee": r"knee",
    "foot": r"foot|toe|heel",
    "ankle": r"ankle",
    "hip": r"hip",
    "neck": r"neck",
    "back": r"back|spine",
    "chest": r"chest",
    "eye": r"eye",
    "ear": r"ear",
    "face": r"face|jaw|cheek",
}


def _where(name: str) -> tuple[frozenset[str], frozenset[str]]:
    """(the sides, the body parts) a symptom names ("weakness of the right hand")."""
    sides = frozenset(m.lower() for m in _SIDE.findall(name))
    parts = frozenset(p for p, rx in _PART.items() if re.search(rf"\b(?:{rx})\b", name, re.I))
    return sides, parts


def _same_place(a: str, b: str) -> bool:
    """Two symptoms of one kind are the same unless they name different sides or different body parts: "pain in the
    finger" and "pain in the right index finger" are one; "weakness of the right hand" and "of the left hand" are two."""
    (sa, pa), (sb, pb) = _where(a), _where(b)
    sides_clash = bool(sa and sb and sa != sb and "both" not in (sa | sb))
    parts_clash = bool(pa and pb and not (pa & pb))
    return not sides_clash and not parts_clash


def clean_phrase_name(raw: str) -> str:
    from app.casemodel.brief import clean_phrase

    out = clean_phrase(raw, 7)
    return out[:1].lower() + out[1:]


def lasted_days(s: Symptom, today: date) -> int | None:
    """How long the symptom has lasted up to `today`, or None when that cannot be known (a symptom only noted on an old
    document, for a stated number of days, is not assumed to have continued)."""
    onset = _parse(s.onset_date)
    if onset is not None and s.current:
        return max(1, (today - onset).days + 1)
    if s.duration_days and s.current and not s.asof:
        return s.duration_days  # the person's own words are as of today
    return None


def duration_say(n: int) -> tuple[str, str, str]:
    """A length of time in a person's words, always in days or months so two lines never mix weeks and days:
    "5 days", "about 17 days", "about 3 months"."""
    if n < 14:
        return f"{n} days" if n != 1 else "1 day", f"{n} दिन", f"{n} din"
    if n < 60:
        return f"about {n} days", f"लगभग {n} दिन", f"lagbhag {n} din"
    m = round(n / 30)
    return f"about {m} months", f"लगभग {m} महीने", f"lagbhag {m} mahine"


def aligned_days(case: CaseModel, today: date) -> dict[str, int | None]:
    """One timeline: every current symptom's duration, made to agree with the illness timeline. When the records give the
    day of the illness, a symptom that lasted about as long (within a week) is the same illness and gets that number."""
    days = {s.id: lasted_days(s, today) for s in case.symptoms}
    anchors = [d for s in case.symptoms if s.onset_date and (d := days[s.id])]
    if anchors:
        top = max(anchors)
        for sid, n in days.items():
            if n and n != top and abs(n - top) <= 7 and n >= 7:
                days[sid] = top
    return days
