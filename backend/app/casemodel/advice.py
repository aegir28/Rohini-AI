"""What the whole case points to: who to see first, which tests are worth raising, and the questions that follow.

Every suggestion needs SEVERAL signals from the case together (a symptom that lasts, a test that was done early, a
course that has ended ...), never one keyword. Each one names the entities it rests on, so the quality checker can
verify that it is supported. Nothing here diagnoses: a suggestion is always a question for a doctor.

The Interim Doctor (the independent assessment) may name who to see and which tests to raise; those are only used when
they pass the same support checks (see `quality.py`)."""

import re
from dataclasses import dataclass, field
from datetime import date

from app.casemodel import illness
from app.casemodel.dates import day_month
from app.casemodel.entities import CaseModel, Entity, MedicationStatement, Observation

_FEVER = re.compile(r"\b(fever|febrile|pyrexia|temperature)\b", re.I)
_COUGH = re.compile(r"\bcough\b", re.I)
_NASAL = re.compile(
    r"blocked nose|nasal (?:block|congest)|congest|stuffy|runny nose|sinus|post-?nasal|nose block", re.I
)
_HEADACHE = re.compile(r"head(?:ache|aches)|head pain", re.I)
_FACE = re.compile(r"facial (?:pain|pressure)|pain (?:around|behind) (?:the )?(?:eyes|cheeks|forehead)", re.I)
_RECUR = re.compile(r"on and off|came back|comes back|coming back|recurr|again|still|persist|continu", re.I)
_DUR = re.compile(
    r"\b(?:for|since|about|around|nearly|almost|over)?\s*(?:about|around|nearly|almost)?\s*(\d+|one|two|three|four|five|six)\s*(day|week|month)s?\b",
    re.I,
)
_NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_NEURO_RED = re.compile(
    r"sudden (?:severe|weakness|numbness|loss|confusion)|worst headache|face droop|drooping face|slurred|weakness on one side|"
    r"one-sided weakness|seizure|\bfits?\b|unconscious|stiff neck|loss of vision|confus",
    re.I,
)
_EMERGENCY = re.compile(
    r"chest pain|difficulty breathing|short of breath|bleeding that|unconscious|seizure", re.I
)
_CHEST = re.compile(r"chest|lung|thorax|thoracic", re.I)
_TB_TESTED = re.compile(r"\b(sputum|cbnaat|genexpert|truenat|afb|tuberculosis|\btb\b)", re.I)
_INFECTIVE = re.compile(r"fever|cough|cold|sore throat|infection|viral|diarrh|vomit|body ache|headache", re.I)


_NAMES = {
    "repeat_cbc_crp": "Repeat blood count and CRP",
    "dengue_igm": "Dengue IgM test",
    "chest_xray": "Chest X-ray",
    "tb_test": "Sputum test for TB",
    "sinus": "Possible sinus infection",
    "course_ended": "What to do after the medicine course",
    "cause": "What could be causing it",
    "tests_order": "Which tests next",
    "warning_signs": "Warning signs",
    "recovery": "Recovery time",
}


@dataclass
class Suggestion:
    id: str
    kind: str  # test | warning | plan | cause | recovery
    next_step: str | None  # a line for "next steps" in simple words
    q_current: str | None
    q_second: str | None
    evidence: list[str]
    basis: list[str] = field(
        default_factory=list
    )  # the signals it rests on (for the checker and the admin log)
    name: str = ""  # a short name for a card ("Dengue IgM test")


@dataclass
class Advice:
    see_first: str | None = None  # "general physician" | "orthopaedic doctor" | ...
    see_first_why: str = ""
    see_first_evidence: list[str] = field(default_factory=list)
    suggestions: list[Suggestion] = field(default_factory=list)
    onset: date | None = None
    onset_label: str | None = None
    onset_evidence: list[str] = field(default_factory=list)
    day_of_illness: int | None = None
    # The day the count is taken on: today, or the newest record's date when the records are older than
    # STALE_RECORD_DAYS (an old fever is not "day 68 today": nothing says it is still going on).
    day_anchor: date | None = None
    anchor_is_today: bool = True
    red_flags_neuro: bool = False
    facts: dict[str, object] = field(default_factory=dict)


STALE_RECORD_DAYS = 3  # records older than this: count the illness day on the newest record's date, not today


def latest_record_date(case: CaseModel) -> date | None:
    """The newest date any document states (visit, collection or study date)."""
    days = [d for doc in case.documents if (d := _d(doc.doc_date)) is not None]
    days += [d for e in case.events if e.event_type == "encounter" and (d := _d(e.date)) is not None]
    return max(days) if days else None


ONGOING_MAX_DAYS = (
    30  # past this, "today is day N" from old records is a guess, not something the records show
)


def illness_anchor(case: CaseModel, today: date, onset: date | None = None) -> tuple[date, bool]:
    """(the day to count the illness on, whether that day is today). Today when the illness is said to be going on
    and started within ONGOING_MAX_DAYS, or when the records are recent; otherwise the newest record's date."""
    if any(s.current for s in case.symptoms) and (onset is None or (today - onset).days < ONGOING_MAX_DAYS):
        return today, True
    latest = latest_record_date(case)
    if latest is not None and (today - latest).days > STALE_RECORD_DAYS:
        return latest, False
    return today, True


def _d(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(iso) if iso else None
    except ValueError:
        return None


def duration_days(text: str) -> int | None:
    """ "for about 2 weeks" -> 14. The longest duration written in the text, in days."""
    best: int | None = None
    for m in _DUR.finditer(text):
        raw = m.group(1).lower()
        n = int(raw) if raw.isdigit() else _NUMW[raw]
        days = n * {"day": 1, "week": 7, "month": 30}[m.group(2).lower()]
        best = days if best is None else max(best, days)
    return best


def _phrase(days: int) -> str:
    """A length of time in the report's one unit (days, or months from 60 days): "5 days", "about 17 days"."""
    from app.casemodel.symptoms import duration_say

    return duration_say(days)[0]


def _texts(case: CaseModel) -> list[tuple[Entity, str]]:
    return [
        *((s, f"{s.name} {s.quote or ''}") for s in case.symptoms),
        *((c, f"{c.name} {c.quote or ''}") for c in case.conditions),
        *((e, f"{e.label} {e.quote or ''}") for e in case.events),
    ]


def _first(case: CaseModel, pattern: re.Pattern[str]) -> tuple[Entity, str] | None:
    return next(((e, t) for e, t in _texts(case) if pattern.search(t)), None)


def _lab(case: CaseModel, key: str) -> Observation | None:
    from app.casemodel.labs import analyte_of

    return next((o for o in case.observations if analyte_of(o.name) == key or key in o.name.lower()), None)


def _ns1(case: CaseModel) -> Observation | None:
    return next((o for o in case.observations if re.search(r"\bns1\b", o.name, re.I)), None)


def _negative(o: Observation) -> bool:
    return bool(
        re.search(
            r"\b(negative|non[- ]?reactive|not detected|absent)\b", f"{o.value or ''} {o.quote or ''}", re.I
        )
    )


def _courses(case: CaseModel) -> list[MedicationStatement]:
    return [m for m in case.medications if m.end_date and m.name != "UNREADABLE"]


def build_advice(case: CaseModel, today: date | None = None) -> Advice:
    today = today or date.today()
    adv = Advice()
    texts = " ".join(t for _, t in _texts(case))
    fever = _first(case, _FEVER)
    cough = _first(case, _COUGH)
    nasal = _first(case, _NASAL)
    head = _first(case, _HEADACHE)
    face = _first(case, _FACE)
    adv.red_flags_neuro = bool(_NEURO_RED.search(texts))

    # ── the onset and today's day of illness ─────────────────────────────────────────────────────────────
    onset_ev = next((e for e in case.events if e.event_type == "onset" and e.extractor == "illness_v1"), None)
    onset = _d(onset_ev.date) if onset_ev else None
    if onset is not None and onset_ev is not None:
        adv.onset, adv.onset_label, adv.onset_evidence = onset, onset_ev.label, [onset_ev.id]
        anchor, is_today = illness_anchor(case, today, onset)
        adv.day_anchor, adv.anchor_is_today = anchor, is_today
        adv.day_of_illness = illness.day_of_illness(onset, anchor) if anchor >= onset else None
    from app.casemodel.symptoms import aligned_days

    timeline = aligned_days(case, today)  # one timeline: the same number of days as the symptom lines
    fever_days = (
        adv.day_of_illness
        if (fever and adv.day_of_illness)
        else (timeline.get(fever[0].id) or duration_days(fever[1]) if fever else None)
    )
    cough_days = (timeline.get(cough[0].id) or duration_days(cough[1])) if cough else None
    adv.facts = {"fever_days": fever_days, "cough_days": cough_days, "today": today.isoformat()}
    fever_ids = [fever[0].id] if fever else []
    persists = bool(fever and fever_days and fever_days >= 7)
    recurs = any(_RECUR.search(t) for _, t in _texts(case) if _FEVER.search(t))

    # ── who to see first ─────────────────────────────────────────────────────────────────────────────────
    quotes = " ".join(e.quote or "" for e in case.entities())
    child = any(re.match(r"\s*(?:master|baby|miss)\b", d.patient_name or "", re.I) for d in case.documents)
    pregnant = bool(re.search(r"pregnan|antenatal|\bedd\b|obstetric", f"{texts} {quotes}", re.I))
    chest_sym = next(
        (
            (e, t)
            for e, t in _texts(case)
            if re.search(r"chest (?:pain|discomfort|tightness)|palpitation|heart beats? fast", t, re.I)
        ),
        None,
    )
    heart = bool(chest_sym) and (
        any(re.search(r"\becg\b|echo", f"{i.modality} {i.body_part or ''}", re.I) for i in case.imaging)
        or any(
            re.search(r"statin|aspirin|amlodipine|metoprolol|atenolol|clopidogrel", m.name, re.I)
            for m in case.medications
        )
        or bool(re.search(r"\becg\b|echocardio", quotes, re.I))
    )
    injury = any(e.event_type == "injury" for e in case.events) or any(i.is_image for i in case.imaging)
    infective = bool(_INFECTIVE.search(texts)) and not injury
    if _EMERGENCY.search(texts):
        pass  # the urgent banner says it; no routine doctor is named here
    elif injury:
        adv.see_first, adv.see_first_why = (
            "orthopaedic doctor",
            "Your records describe an injury to a bone or joint.",
        )
        adv.see_first_evidence = [e.id for e in case.events if e.event_type == "injury"][:2]
    elif pregnant:
        adv.see_first, adv.see_first_why = (
            "obstetrician (pregnancy doctor)",
            "Your records describe a pregnancy.",
        )
        adv.see_first_evidence = [d.id for d in case.documents[:1]]
    elif heart:
        adv.see_first, adv.see_first_why = (
            "cardiologist (heart doctor)",
            "Chest discomfort with heart tests or heart medicines is followed up by a heart doctor.",
        )
        adv.see_first_evidence = [x[0].id for x in (chest_sym,) if x]
    elif infective and child:
        adv.see_first = "paediatrician (children's doctor)"
        adv.see_first_why = "A child's fever and cough are first looked at by a children's doctor."
        adv.see_first_evidence = [x[0].id for x in (fever, cough) if x]
    elif infective:
        adv.see_first = "general physician (family doctor)"
        adv.see_first_why = (
            "A fever and cough without any warning sign are first looked at by a general physician."
        )
        adv.see_first_evidence = [x[0].id for x in (fever, cough) if x]

    # ── tests worth raising ──────────────────────────────────────────────────────────────────────────────
    cbc, crp, ns1 = _lab(case, "hemoglobin") or _lab(case, "wbc"), _lab(case, "crp"), _ns1(case)
    earlier_labs = [o for o in (cbc, crp) if o is not None]
    if persists and earlier_labs:
        lab_date = min((d for o in earlier_labs if (d := _d(o.date))), default=None)
        if lab_date is None or (today - lab_date).days >= 5:
            names = "blood count and CRP" if (cbc and crp) else ("blood count" if cbc else "CRP")
            weeks = _phrase(fever_days or 14)
            adv.suggestions.append(
                Suggestion(
                    "repeat_cbc_crp",
                    "test",
                    f"Ask about repeating your {names}.",
                    f"My fever is still coming back after {weeks}. Should we repeat my {names}?"
                    if recurs
                    else f"My fever has lasted {weeks}. Should we repeat my {names}?",
                    None,
                    [o.id for o in earlier_labs] + fever_ids,
                    ["fever lasts a week or more", "blood tests were done earlier"],
                )
            )
    if persists and ns1 is not None and _negative(ns1):
        nd, ns1_day = _d(ns1.date), None
        if nd and onset:
            ns1_day = illness.day_of_illness(onset, nd)
        if ns1_day is None or ns1_day <= 5:
            when = f" on day {ns1_day}" if ns1_day else " early in the illness"
            adv.suggestions.append(
                Suggestion(
                    "dengue_igm",
                    "test",
                    "Ask about a dengue IgM test.",
                    f"My dengue NS1 was negative{when}. Should I get a dengue IgM test now?",
                    None,
                    [ns1.id, *fever_ids],
                    ["dengue NS1 negative", "tested early", "fever persists beyond a week"],
                )
            )
    if (
        cough
        and cough_days
        and cough_days >= 14
        and not any(_CHEST.search(f"{i.body_part or ''} {' '.join(i.findings)}") for i in case.imaging)
    ):
        adv.suggestions.append(
            Suggestion(
                "chest_xray",
                "test",
                f"Ask whether a chest X-ray is needed (cough for {_phrase(cough_days)}).",
                f"I have had a cough for {_phrase(cough_days)}. Do I need a chest X-ray?",
                None,
                [cough[0].id],
                ["cough for two weeks or more", "no chest imaging"],
            )
        )
    if cough and cough_days and cough_days >= 14 and not _TB_TESTED.search(texts):
        # India's national TB programme asks for a sputum test for anyone coughing for two weeks or more, and a clear
        # chest X-ray does not rule TB out. A question for the doctor, never a statement that it is TB. Draft until a
        # doctor approves (registry/red_flags.yaml status applies).
        adv.suggestions.append(
            Suggestion(
                "tb_test",
                "test",
                f"Ask whether a sputum test for TB is needed (cough for {_phrase(cough_days)}).",
                f"I have had a cough for {_phrase(cough_days)}. Should I have a sputum test for TB?",
                f"My cough has lasted {_phrase(cough_days)}. Would you test my sputum for TB?",
                [cough[0].id],
                ["cough for two weeks or more"],
                name="Sputum test for TB",
            )
        )
    sinus_signals = [x for x in (nasal, head, face) if x]
    if len(sinus_signals) >= 2 and (fever or nasal):
        words = " and ".join(
            w
            for w in (
                "blocked nose" if nasal else "",
                "headaches" if head else "",
                "facial pressure" if face else "",
            )
            if w
        )
        adv.suggestions.append(
            Suggestion(
                "sinus",
                "cause",
                "Ask whether a sinus infection could be part of this.",
                None,
                f"Could my {words} be from a sinus infection?",
                [x[0].id for x in sinus_signals],
                ["nasal symptoms and headache together"],
            )
        )

    # ── the treatment so far ─────────────────────────────────────────────────────────────────────────────
    courses = _courses(case)
    ended = [m for m in courses if (e := _d(m.end_date)) and e < today]
    if ended:
        last = max(ended, key=lambda m: m.end_date or "")
        durations = [int(x.group(0)) for m in ended if m.duration and (x := re.search(r"\d+", m.duration))]
        days = max(durations, default=None)
        when = day_month(_d(last.end_date) or today)
        adv.suggestions.append(
            Suggestion(
                "course_ended",
                "plan",
                "Ask what to do now that your medicine course has ended.",
                f"My {days}-day medicine course ended around {when}. Should I start anything new or continue anything?"
                if days
                else f"My medicine course ended around {when}. Should I start anything new or continue anything?",
                f"Was the {days}-day treatment suitable, and should anything be changed now?"
                if days
                else "Was the treatment suitable, and should anything be changed now?",
                [m.id for m in ended][:4],
                ["a medicine course with an end date that has passed"],
            )
        )

    # ── what could be causing it (needs a result that narrows it down) ───────────────────────────────────
    clues = []
    if ns1 is not None and _negative(ns1):
        clues.append("a negative dengue NS1")
    if crp is not None and crp.status == "high":
        clues.append("a raised CRP")
    if persists and clues:
        weeks = _phrase(fever_days or 14)
        adv.suggestions.append(
            Suggestion(
                "cause",
                "cause",
                None,
                None,
                f"After {weeks} of {'recurring ' if recurs else ''}fever, {', '.join(c.replace('a negative', 'negative').replace('a raised', 'raised') for c in clues)}, what could be causing it?",
                [o.id for o in (ns1, crp) if o is not None] + fever_ids,
                ["fever lasts a week or more", *clues],
            )
        )
    if persists or (adv.see_first and adv.see_first.startswith("general")):
        adv.suggestions.append(
            Suggestion(
                "tests_order",
                "plan",
                None,
                None,
                "Which tests would you do next, and in what order?",
                fever_ids or [x[0].id for x in (cough,) if x],
                ["symptoms continue after treatment"],
            )
        )
    if infective:
        adv.suggestions.append(
            Suggestion(
                "warning_signs",
                "warning",
                "Ask which warning signs mean you should go back at once.",
                "Which warning signs mean I should come back immediately?",
                None,
                fever_ids or [x[0].id for x in (cough, nasal) if x],
                ["an infection with fever or cough"],
            )
        )
        adv.suggestions.append(
            Suggestion(
                "recovery",
                "recovery",
                None,
                None,
                "How long should recovery take, and when should I worry?",
                fever_ids or [x[0].id for x in (cough, nasal) if x],
                ["an infection with fever or cough"],
            )
        )
    _long_term(case, adv)
    for sg in adv.suggestions:
        sg.name = _NAMES.get(sg.id, "")
    return adv


def _long_term(case: CaseModel, adv: Advice) -> None:
    """Questions for a long-term sugar problem: the trend of the repeated HbA1c and the yearly complication checks."""
    from app.casemodel import glossary

    a1c = sorted(
        (
            o
            for o in case.observations
            if o.value_num is not None and o.date and glossary.match("tests", o.name) == "hba1c"
        ),
        key=lambda o: o.date or "",
    )
    diabetic = any(re.search(r"diabet", f"{c.name} {c.quote or ''}", re.I) for c in case.conditions) or any(
        glossary.match("medicines", m.name) in ("metformin", "glimepiride") for m in case.medications
    )
    if len(a1c) >= 2:
        first, last = a1c[0], a1c[-1]
        unit = last.unit or "%"
        direction = "come down" if (last.value_num or 0) < (first.value_num or 0) else "gone up"
        adv.suggestions.append(
            Suggestion(
                "hba1c_trend",
                "test",
                "Ask whether your HbA1c is going the right way and what your target is.",
                f"My HbA1c has {direction} from {first.value} to {last.value} {unit}. Is that where it should be, and should my plan change?",
                f"My HbA1c went from {first.value} to {last.value} {unit}. Is that good enough, or would you change the treatment?",
                [o.id for o in a1c],
                ["a repeated HbA1c", "a trend over time"],
                "Is my HbA1c on track",
            )
        )
    if diabetic and a1c:
        ev = [o.id for o in a1c[-1:]]
        adv.suggestions.append(
            Suggestion(
                "complication_screening",
                "plan",
                "Ask which yearly checks you need for diabetes: eyes, kidneys and feet.",
                "When should I have my eyes, kidneys and feet checked for diabetes problems?",
                "Which checks for my eyes, kidneys and feet should I be having, and how often?",
                ev,
                ["diabetes treatment", "no screening in the records"],
                "Yearly diabetes checks",
            )
        )
