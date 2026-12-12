"""Stage 9 (questions), plain code: five questions for the current doctor and five for the second-opinion doctor.

The questions are about the person's HEALTH, TREATMENT and NEXT STEPS, never about Rohini AI's own work: Rohini AI reads the
documents and images itself, so it never asks a doctor to read, review or confirm one, never shows an internal id and
never dumps a list of symptoms into one question. Every question

* uses the case's own findings (a value, a date, a medicine, a symptom),
* is one short question (at most 25 words) a doctor can answer in a visit,
* links to the entities that triggered it,
* passes `quality.question_problems`, and is not a near-copy of another question.

Candidates come from what the whole case points to (`advice.py`), from the rule engine's gaps, from the usual practice
in the rule packs and from the case's own abnormal results and medicines. Each is scored

    score = 3*safety_relevance + 2*decision_impact + 2*specificity - 2*overlap_with_higher_ranked

and the best five per doctor are kept greedily. A question that breaks a rule is dropped and the next supported one
takes its place. The second-opinion list asks for an independent view."""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.casemodel import medcheck, quality
from app.casemodel.advice import Advice, build_advice
from app.casemodel.dates import day_month_year
from app.casemodel.entities import CaseModel, Discrepancy, Gap
from app.casemodel.labs import display_name
from app.casemodel.packs import RulePack, select

PER_DOCTOR = 5
SECOND_OPINION_OPENER = "I have all my records from my current treatment."


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    audience: str  # current_doctor | second_opinion_doctor
    text: str
    trigger: str  # advice | gap | discrepancy | decision | symptom_course | result | medicine | condition
    rule_id: str | None = None
    evidence_ids: list[str]
    score: float
    parts: dict[str, float]


@dataclass
class _Cand:
    text: str
    trigger: str
    evidence: list[str]
    safety: int
    impact: int
    rule_id: str | None = None
    audience: str = "current"  # current | second
    key: str = ""  # one per issue: two candidates with the same key are the same question
    bonus: int = 0  # a question the whole case points to (advice.py) outranks the generic ones
    scored: dict[str, float] = field(default_factory=dict)


_TOPIC_FIX = (
    (re.compile(r"^\d{1,2}\s*weeks?\s+pregnant$|^pregnan\w*$", re.I), "pregnancy"),
    (re.compile(r"^(?:one|a|an|the|single)\s+", re.I), ""),
    (re.compile(r"\s+(?:onset|diagnosed|started|began)$", re.I), ""),
    (re.compile(r"^(.+?)\s+not healing$", re.I), r"\1 that is not healing"),
    (re.compile(r"^not feeding well$", re.I), "poor feeding"),
    (re.compile(r"^grip weak in (.+)$", re.I), r"weak grip in \1"),
)
# A phrase cut off mid-sentence ("reduced ability to bend and straighten the") is never put in a question.
_LONG_TERM = re.compile(
    r"diabet|hypertens|blood pressure|thyroid|kidney disease|\bckd\b|asthma|copd|arthritis|cholesterol", re.I
)
_CUT_OFF = re.compile(r"\b(?:the|a|an|to|and|or|of|with|in|on|at|for|my|your)$", re.I)


def _topic(text: str) -> str | None:
    """A symptom, condition or event as the object of "my ...": a clean noun phrase, or None when it cannot be one."""
    t = re.sub(r"\s+", " ", text).strip(" .,;:").lower()
    for rx, rep in _TOPIC_FIX:
        t = rx.sub(rep, t).strip()
    if not t or _CUT_OFF.search(t) or len(t.split()) > 7:
        return None
    return t


def _an(word: str) -> str:
    """ "a" or "an" by sound: an MRI, an X-ray, an ECG, an ultrasound; a CT, a blood test."""
    return (
        "an" if re.match(r"(?i)[aeio]|u(?!s[aeiou])|(?:mri|x-?ray|ecg|ekg|hba1c|fnac|ent)\b", word) else "a"
    )


def _lc(name: str) -> str:
    """A name inside a sentence: "Systolic blood pressure" -> "systolic blood pressure"; "CRP" and "HbA1c" stay."""
    return name if (name[:2].isupper() or any(c.isdigit() for c in name[:4])) else name[:1].lower() + name[1:]


def _label(text: str) -> str:
    """An event label inside a sentence: "One seizure" -> "seizure"."""
    return re.sub(r"^(?:one|a|an|the)\s+", "", text.strip(), flags=re.I).lower()


def _fmt(iso: str | None) -> str:
    try:
        return day_month_year(date.fromisoformat(iso)) if iso else ""
    except ValueError:
        return iso or ""


def _anchors(case: CaseModel) -> set[str]:
    """The case's own words: names of tests, medicines, symptoms, conditions, events and imaging."""
    terms: set[str] = set()
    for text in (
        [o.name for o in case.observations]
        + [m.name for m in case.medications]
        + [s.name for s in case.symptoms]
        + [c.name for c in case.conditions]
        + [e.label for e in case.events]
        + [p.name for p in case.procedures]
        + [i.modality for i in case.imaging]
        + [i.body_part or "" for i in case.imaging]
        + [f for i in case.imaging for f in i.findings[:2]]
    ):
        terms |= quality.stems(text)
    return terms


def _specificity(text: str, anchors: set[str]) -> int:
    hits = len(quality.stems(text) & anchors) + len(
        re.findall(r"\d", text) and re.findall(r"\b\d+(?:\.\d+)?\b", text)
    )
    return 3 if hits >= 4 else 2 if hits >= 2 else 1 if hits >= 1 else 0


# ── candidates from the rule engine ─────────────────────────────────────────────────────────────────────
def _modality(case: CaseModel) -> str:
    img = next((i for i in case.imaging if i.is_image), None) or next(iter(case.imaging), None)
    return img.modality if img and img.modality != "imaging" else "scan"


def _injury(case: CaseModel) -> tuple[str, str, bool] | None:
    ev = next((e for e in case.events if e.event_type == "injury" and e.date), None)
    return (ev.label.lower(), _fmt(ev.date), True) if ev else None


def _onset(case: CaseModel) -> tuple[str, str, bool] | None:
    ev = next((e for e in case.events if e.event_type == "onset" and e.date), None)
    label = re.sub(r"\s+onset$", "", ev.label.lower()) if ev else ""
    return (label, _fmt(ev.date), False) if ev else None


def _from_gap(g: Gap, case: CaseModel) -> list[_Cand]:
    ev = [g.id, *g.related[:3]]
    t = g.text
    out: list[_Cand] = []
    if g.rule_id == "R06":
        names = ", ".join(
            sorted({m.name for m in case.medications if m.name != "UNREADABLE"}, key=str.casefold)[:2]
        )
        text = (
            f"Which of these medicines should I take now, and for how long: {names}?"
            if names
            else "Which medicines should I take now, how much, and for how long?"
        )
        out.append(_Cand(text, "gap", ev, 3, 3, g.rule_id, key="medicines"))
    elif g.rule_id == "R05":
        m = re.match(r"An? (?P<what>.+?) was advised", t)
        what = m.group("what") if m else "test"
        out.append(
            _Cand(
                f"I was advised {_an(what)} {what}. When will I get the result, and what do I do meanwhile?",
                "gap",
                ev,
                2,
                2,
                g.rule_id,
                key=f"result:{what}",
            )
        )
    elif g.rule_id == "R10":
        if re.search(r"second|follow-?up (?:x-?ray|scan)", t, re.I):
            mod, inj = _modality(case), _injury(case)
            since = f" since my {_label(inj[0])} on {inj[1]}" if inj else ""
            out.append(
                _Cand(
                    f"I have had no follow-up {mod}{since}. Do I need one?",
                    "gap",
                    ev,
                    3,
                    3,
                    g.rule_id,
                    key="followup_study",
                )
            )
        elif re.search(r"treatment or follow-up plan|follow-up plan", t, re.I):
            out.append(
                _Cand(
                    "What is my treatment plan from here, and when will I be reviewed?",
                    "gap",
                    ev,
                    2,
                    3,
                    g.rule_id,
                    key="plan",
                )
            )
        else:
            m = re.match(
                r"No (?:recent |dated )?(?P<t>.+?)(?: result| report| photograph)? (?:was|were) found",
                t.strip(),
                re.I,
            )
            if m:
                what = m.group("t").strip().rstrip(".")
                out.append(
                    _Cand(
                        f"Should I have a {what} test or review now, and how often after that?",
                        "gap",
                        ev,
                        2,
                        3,
                        g.rule_id,
                        key=f"gap:{what.lower()}",
                    )
                )
    return out


def _from_discrepancy(d: Discrepancy, case: CaseModel) -> list[_Cand]:
    ev = [d.id, *d.related[:3]]
    if d.rule_id == "R01":
        mod, inj = _modality(case), _injury(case) or _onset(case)
        if inj:
            return [
                _Cand(
                    f"My only {mod} is dated before my {_label(inj[0])} on {inj[1]}. Do I need a new one?"
                    if inj[2]
                    else f"My {mod} was done before my {_label(inj[0])} began on {inj[1]}. Do I need a new one?",
                    "discrepancy",
                    ev,
                    3,
                    3,
                    d.rule_id,
                    key="followup_study",
                )
            ]
    if d.rule_id == "R02" and "different names" in d.text:
        names = [v for _, v in d.side_by_side[:2] if v]
        titles = [t.lower() for doc in case.documents if doc.id in d.related and (t := doc.title)]
        what = f"{titles[0].removesuffix('s')}s" if titles and len(titles[0].split()) <= 4 else "papers"
        if len(names) == 2:
            return [
                _Cand(
                    f"My {what} carry two names, {names[0]} and {names[1]}. Which ones are mine?",
                    "discrepancy",
                    ev,
                    3,
                    3,
                    d.rule_id,
                    key="identity",
                ),
                _Cand(
                    f"Some papers say {names[1]}, not {names[0]}. If they are not mine, would your advice change?",
                    "discrepancy",
                    ev,
                    2,
                    3,
                    d.rule_id,
                    audience="second",
                    key="identity_second",
                ),
            ]
    if d.rule_id == "R12":
        obs = [o for o in case.observations if o.id in d.related and not o.owner_unclear][:1]
        if obs:
            return [
                _Cand(
                    f"My {_lc(display_name(obs[0].name))} result from {_fmt(obs[0].date)} appears with two different values. Should the test be repeated?",
                    "discrepancy",
                    ev,
                    3,
                    2,
                    d.rule_id,
                    key=f"dup:{obs[0].name.lower()}",
                )
            ]
    if d.rule_id == "R09":
        obs = [o for o in case.observations if o.id in d.related][:1]
        if obs:
            return [
                _Cand(
                    f"My {_lc(obs[0].name)} reads {obs[0].value} {obs[0].unit or ''}. Should this test be repeated?".replace(
                        "  ", " "
                    ),
                    "discrepancy",
                    ev,
                    3,
                    2,
                    d.rule_id,
                    key=f"val:{obs[0].name.lower()}",
                )
            ]
    return []  # the other differences between documents are notes for the person, not questions for a doctor


# ── candidates from the case itself ─────────────────────────────────────────────────────────────────────
def _main_findings(case: CaseModel) -> list[_Cand]:
    """Questions for the main findings the summary leads with (see mainfindings.py)."""
    from app.casemodel import mainfindings

    out: list[_Cand] = []
    for f in mainfindings.trend_findings(case):
        nm = _lc(f.items[0])
        out.append(
            _Cand(
                f"My {nm} has {'gone up' if 'up' in f.text else 'gone down'} at each test. What could cause this, and what should be checked?",
                "result",
                f.evidence,
                3,
                3,
                key=f"trend:{nm}",
            )
        )
    c = mainfindings.history_vs_report(case)
    if c is not None:
        out.append(
            _Cand(
                f"My note describes a {c.items[0]}, but the report says none was seen. Can you look at it again?",
                "discrepancy",
                c.evidence,
                3,
                3,
                key="history_vs_report",
            )
        )
    return out


def _results(case: CaseModel) -> list[_Cand]:
    out: list[_Cand] = _main_findings(case)
    latest: dict[str, Any] = {}
    for o in sorted(case.observations, key=lambda x: x.date or ""):
        if o.category == "lab":
            latest[o.name.lower()] = o  # a test done more than once is asked about by its newest result
    for o in latest.values():
        if o.status == "not_classifiable" and re.search(r"glucose|sugar", o.name, re.I):
            # a result that cannot be judged is never a label in the report; if it matters it is one question
            out.append(
                _Cand(
                    f"Was my {o.name} of {o.value} {o.unit or ''} taken fasting, and is that fine?".replace(
                        "  ", " "
                    ),
                    "result",
                    [o.id],
                    2,
                    2,
                    key=f"unjudged:{o.name.lower()}",
                )
            )
            continue
        if o.status not in ("low", "high") or o.implausible or o.owner_unclear:
            continue
        if o.interpretation == "positive":  # a word result: "positive", never "raised"
            out.append(
                _Cand(
                    f"My {o.name} was positive. What does this mean, and what should happen next?",
                    "result",
                    [o.id],
                    2,
                    3,
                    key=f"result:{o.name.lower()}",
                )
            )
            continue
        word = "raised" if o.status == "high" else "low"
        out.append(
            _Cand(
                f"My {_lc(display_name(o.name))} was {o.value} {o.unit or ''} ({word}). Does this need treatment or a repeat test?".replace(
                    "  ", " "
                ),
                "result",
                [o.id],
                2,
                3,
                key=f"result:{o.name.lower()}",
            )
        )
        out.append(
            _Cand(
                f"Could my {word} {_lc(display_name(o.name))} ({o.value}) point to something that needs treatment?".replace(
                    "  ", " "
                ),
                "result",
                [o.id],
                2,
                3,
                audience="second",
                key=f"result2:{o.name.lower()}",
            )
        )
    return out


def _medicines(case: CaseModel) -> list[_Cand]:
    out: list[_Cand] = []
    for m in case.medications:
        if m.name == "UNREADABLE" or not m.dose:
            continue
        out.append(
            _Cand(
                f"How long should I take {m.name}, and which side effects should I watch for?",
                "medicine",
                [m.id],
                2,
                2,
                key=f"med:{m.name.lower()}",
            )
        )
    return out


def _med_checks(case: CaseModel) -> list[_Cand]:
    """Duplicate therapy, doses, interactions and cautions from the reviewed medicine facts: questions only."""
    return [
        _Cand(q.text, "medicine", q.evidence, q.safety, q.impact, key=f"medcheck:{q.key}", bonus=2)
        for q in medcheck.check(case)
    ]


def _conditions(case: CaseModel) -> list[_Cand]:
    out: list[_Cand] = []
    for c in case.conditions[:2]:
        topic = _topic(c.name)
        if topic is None or topic == "pregnancy":
            continue
        out.append(
            _Cand(
                f"What recovery plan do you advise for my {topic}, and what should I avoid?",
                "condition",
                [c.id],
                1,
                2,
                key=f"cond:{c.name.lower()}",
            )
        )
        out.append(
            _Cand(
                f"Which specialist should review my {c.name.lower()}, and what would they check first?",
                "condition",
                [c.id],
                1,
                3,
                audience="second",
                key=f"spec:{c.name.lower()}",
            )
        )
        out.append(
            _Cand(
                f"Would you change the treatment plan for my {c.name.lower()}, and why?",
                "condition",
                [c.id],
                1,
                3,
                audience="second",
                key=f"plan2:{c.name.lower()}",
            )
        )
    return out


def _main_problem(case: CaseModel) -> tuple[str, list[str]] | None:
    if case.conditions and (t := _topic(case.conditions[0].name)):
        c = case.conditions[0]
        return t, [c.id]
    if case.symptoms:
        names = _names_of_symptoms(case)
        if names:
            return names[0], [s.id for s in case.symptoms[:2]]
    return None


def _names_of_symptoms(case: CaseModel) -> list[str]:
    out = []
    for s in case.symptoms:
        n = _topic(re.sub(r"\s*\b(?:for|since|from|about|around)\b.*$", "", s.name, flags=re.I)) or ""
        if n and n not in out:
            out.append(n)
    return out


def _second_view(case: CaseModel) -> list[_Cand]:
    """Independent-view questions anchored on the main problem, for the second-opinion doctor."""
    mp = _main_problem(case)
    if mp is None:
        return []
    name, ev = mp
    return [
        _Cand(
            f"Do you agree with the treatment for my {name}, or advise something different?",
            "condition",
            ev,
            2,
            3,
            audience="second",
            key="agree",
        ),
        _Cand(
            f"Which tests would you do next for my {name}, and in what order?",
            "condition",
            ev,
            2,
            3,
            audience="second",
            key="tests2",
        ),
        _Cand(
            f"How long until my {name} gets better, and which signs should worry me?",
            "condition",
            ev,
            3,
            2,
            audience="second",
            key="recovery2",
        ),
        _Cand(
            f"Which risks should I watch for with my {name} over the next few weeks?",
            "condition",
            ev,
            3,
            2,
            audience="second",
            key="risks2",
        ),
        _Cand(
            f"Is there anything in my records that makes you doubt the plan for my {name}?",
            "condition",
            ev,
            2,
            2,
            audience="second",
            key="doubt2",
        ),
        _Cand(
            f"What would make you change course on my {name}, and when should I return?",
            "condition",
            ev,
            2,
            2,
            audience="second",
            key="change2",
        ),
    ]


def _fillers(case: CaseModel) -> list[_Cand]:
    """Case-specific questions from any entity the case has, so each doctor always gets five when the case can
    support five. Every one names a finding of this case."""
    out: list[_Cand] = []
    from app.casemodel.cards import latest_labs

    for o in latest_labs(case)[:6]:
        nm = _lc(display_name(o.name))
        if o.value is None or o.implausible or o.owner_unclear:
            continue
        out.append(
            _Cand(
                f"My {nm} was {o.value} {o.unit or ''}. Is that fine, and when should I repeat it?".replace(
                    "  ", " "
                ),
                "result",
                [o.id],
                1,
                2,
                key=f"fill:{nm.lower()}",
            )
        )
        if o.status in ("high", "low"):
            continue  # a raised or low value has its own questions; "reassuring?" is only asked of a normal one
        out.append(
            _Cand(
                f"Is my {nm} ({o.value}) reassuring, or would you look into it further?",
                "result",
                [o.id],
                1,
                2,
                audience="second",
                key=f"fill2:{nm.lower()}",
            )
        )
    for st in case.imaging[:2]:
        mod = st.modality if st.modality != "imaging" else "scan"
        part = f" of my {st.body_part}" if st.body_part else ""
        out.append(
            _Cand(
                f"Do I need a repeat {mod}{part} to check my progress, and when?",
                "condition",
                [st.id],
                2,
                2,
                key=f"fillimg:{mod}",
            )
        )
        out.append(
            _Cand(
                f"Would you want a new {mod}{part} before deciding on treatment?",
                "condition",
                [st.id],
                2,
                3,
                audience="second",
                key=f"fillimg2:{mod}",
            )
        )
    for sy in _names_of_symptoms(case)[:3]:
        ev = [x.id for x in case.symptoms if sy in x.name.lower()][:2]
        out.append(
            _Cand(
                f"What could be causing my {sy}, and which test should I have?",
                "condition",
                ev,
                2,
                3,
                key=f"fillsym:{sy}",
            )
        )
        out.append(
            _Cand(
                f"Which tests would you do to find the cause of my {sy}?",
                "condition",
                ev,
                2,
                3,
                audience="second",
                key=f"fillsym2:{sy}",
            )
        )
    for m in case.medications[:3]:
        if m.name == "UNREADABLE":
            continue
        out.append(
            _Cand(
                f"Should I continue {m.name}, change it, or stop it?",
                "medicine",
                [m.id],
                3,
                3,
                key=f"fillmed:{m.name.lower()}",
            )
        )
        out.append(
            _Cand(
                f"Would you change {m.name}, or keep it as it is?",
                "medicine",
                [m.id],
                2,
                3,
                audience="second",
                key=f"fillmed2:{m.name.lower()}",
            )
        )
    for e in [e for e in case.events if e.event_type in ("injury", "onset") and e.date][:2]:
        topic = _topic(_label(e.label))
        if topic is None or topic == "pregnancy" or _LONG_TERM.search(topic) or topic == "injury":
            continue  # "recovery after my diabetes" makes no sense: recovery is asked only after an acute event
        out.append(
            _Cand(
                f"How long will recovery take after my {topic}, and what should I avoid?",
                "condition",
                [e.id],
                2,
                2,
                key=f"fillevt:{e.label.lower()}",
            )
        )
    return out


def _decisions(packs: list[RulePack], case: CaseModel) -> list[_Cand]:
    ev = (
        [c.id for c in case.conditions[:1]]
        or [s.id for s in case.symptoms[:1]]
        or [d.id for d in case.documents[:1]]
    )
    out: list[_Cand] = []
    for pack in packs:
        for up in pack.usual_practice:
            out.append(_Cand(up.question, "decision", ev, 2, 3, key=f"usual:{up.topic.lower()}"))
    return out


def _symptom_course(case: CaseModel) -> list[_Cand]:
    ongoing = [s for s in case.symptoms if s.ongoing or s.source == "user_reported"]
    inj = next((e for e in case.events if e.event_type == "injury" and e.date), None)
    if not ongoing or inj is None:
        return []
    names = [s.name.split(" since ")[0].split(" about ")[0].strip() for s in ongoing[:2]]
    short = " and ".join(dict.fromkeys(n for n in names if n))
    if not short:
        return []
    return [
        _Cand(
            f"I still have {short} since my {inj.label.lower()} on {_fmt(inj.date)}. Is that expected, and when should I return?",
            "symptom_course",
            [s.id for s in ongoing[:3]] + [inj.id],
            2,
            2,
            key="course",
        )
    ]


def _treatment_response(case: CaseModel, adv: Advice) -> list[_Cand]:
    """What a person asks a new doctor when the treatment so far has not helped: after these medicines, these tests,
    this injection, why is it still there? Only when the case itself shows it (a prescribed medicine by name, a symptom
    that has lasted at least a week and is not getting better, tests that are all normal, an injection on the record),
    so nothing here is a guess. The number of days is the one the rest of the report uses."""
    meds = sorted(
        {m.name for m in case.medications if m.has_prescription and m.name != "UNREADABLE"}, key=str.casefold
    )
    med_ids = [m.id for m in case.medications if m.has_prescription and m.name != "UNREADABLE"]
    lasting = [
        s
        for s in case.symptoms
        if (s.duration_days or 0) >= 7 and s.pattern != "better" and s.ongoing is not False
    ]
    out: list[_Cand] = []
    if lasting:
        sym = max(lasting, key=lambda x: x.duration_days or 0)
        name = _lc(sym.name.split(" since ")[0].split(" about ")[0].strip())
        days = max(sym.duration_days or 0, adv.day_of_illness or 0)
        if name and meds:
            taken = " and ".join(meds[:2])
            ev = [*med_ids[:2], sym.id]
            out.append(
                _Cand(
                    f"I took {taken}, but my {name} has lasted {days} days. What could explain it?",
                    "medicine",
                    ev,
                    3,
                    3,
                    key="lasting",
                    bonus=4,
                )
            )
            out.append(
                _Cand(
                    f"{name[:1].upper() + name[1:]} has lasted {days} days despite {taken}. What could explain it?",
                    "medicine",
                    ev,
                    3,
                    3,
                    audience="second",
                    key="lasting:2",
                    bonus=4,
                )
            )
        labs = [
            o for o in case.observations if o.category == "lab" and not o.unreadable and o.value is not None
        ]
        if name and len(labs) >= 4 and all(o.status == "normal" for o in labs):
            ev = [*(o.id for o in labs[:3]), sym.id]
            out.append(
                _Cand(
                    f"All {len(labs)} test results are normal, but my {name} has lasted {days} days. What else could explain it?",
                    "result",
                    ev,
                    3,
                    3,
                    key="normal_tests_still_ill",
                    bonus=3,
                )
            )
            out.append(
                _Cand(
                    f"With {len(labs)} normal tests and {days} days of {name}, what would you look into next?",
                    "result",
                    ev,
                    3,
                    3,
                    audience="second",
                    key="normal_tests_still_ill:2",
                    bonus=3,
                )
            )
    for m in case.medications:
        if (
            m.name != "UNREADABLE"
            and m.has_prescription
            and re.match(r"\s*inj\b|\s*injection\b", m.name, re.I)
        ):
            out.append(
                _Cand(
                    f"I was given {m.name}. What was it for, and how will we know it is working?",
                    "medicine",
                    [m.id],
                    2,
                    3,
                    key=f"injection:{m.name.lower()}",
                    bonus=1,
                )
            )
    return out


def _from_advice(adv: Advice, audience: str) -> list[_Cand]:
    out = []
    for s in adv.suggestions:
        text = s.q_current if audience == "current" else s.q_second
        if text:
            safety = 3 if s.kind in ("test", "warning") else 2
            out.append(
                _Cand(text, "advice", s.evidence, safety, 3, audience=audience, key=f"advice:{s.id}", bonus=8)
            )
    return out


# ── choosing ────────────────────────────────────────────────────────────────────────────────────────────
_KIND_WORDS = {
    "lab": "test report",
    "imaging_report": "scan report",
    "image": "scan image",
    "prescription": "prescription",
    "discharge": "discharge summary",
    "note": "doctor's note",
    "ecg": "ECG",
    "photo": "photo",
    "symptoms": "symptom notes",
    "timeline": "timeline",
}

_CURRENT_TOPUPS = (
    "For my {d}, what should I watch for before my next visit?",
    "After my {d}, which follow-up do you advise, and when?",
    "Does my {d} mean I need to change my daily routine?",
    "Should anything in my {d} be repeated or checked again?",
    "Is there anything in my {d} that needs action soon?",
)
_SECOND_TOPUPS = (
    "Looking at my {d} afresh, do you think I need further tests?",
    "From my {d}, which risk would you check first?",
    "Would my {d} change your advice on my follow-up?",
    "Is there a risk in my {d} that I should watch?",
    "Do I need more tests beyond my {d} for a clear plan?",
)


def _document_topups(case: CaseModel) -> list[_Cand]:
    """Last resort so that every case still gets five questions for each doctor (a global rule): questions that name one
    of the person's own documents, with its date (or its place in the set) so they are specific. Low priority: only used
    when the case's own findings did not give five."""
    out: list[_Cand] = []
    for i, doc in enumerate([d for d in case.documents if not d.other_person][:6], start=1):
        kind = _KIND_WORDS.get(doc.doc_type, "report")
        when = _fmt(doc.doc_date) if doc.doc_date else doc.doc_date_text
        label = f"{kind} dated {when}" if when else f"{kind} (document {i})"
        for n, text in enumerate(_CURRENT_TOPUPS):
            out.append(_Cand(text.format(d=label), "result", [doc.id], 1, 1, key=f"topup:{doc.id}:{n}"))
        for n, text in enumerate(_SECOND_TOPUPS):
            out.append(
                _Cand(
                    text.format(d=label),
                    "result",
                    [doc.id],
                    1,
                    1,
                    audience="second",
                    key=f"topup2:{doc.id}:{n}",
                )
            )
    return out


def _rank(cands: list[_Cand], anchors: set[str], limit: int, exclude: set[str]) -> list[_Cand]:
    """Drop what breaks a rule, then keep the best `limit` greedily, penalising near-copies of what is kept."""
    ok: list[_Cand] = []
    for c in cands:
        # a question the whole case points to is tied to its findings by its evidence, so it needs no anchor word
        if c.text in exclude or quality.question_problems(
            c.text, None if c.trigger in ("advice", "decision") or c.key.startswith("identity") else anchors
        ):
            continue
        c.scored = {"specificity": _specificity(c.text, anchors)}
        ok.append(c)
    chosen: list[_Cand] = []
    pool = ok
    while pool and len(chosen) < limit:
        best, best_score = None, -1e9
        for c in pool:
            if any(c.key == k.key or quality.near_duplicate(c.text, k.text) for k in chosen):
                continue
            overlap = max(
                (
                    len(quality.stems(c.text) & quality.stems(k.text))
                    / max(1, min(len(quality.stems(c.text)), len(quality.stems(k.text))))
                    for k in chosen
                ),
                default=0.0,
            )
            score = (
                3 * c.safety + 2 * c.impact + 2 * c.scored["specificity"] + c.bonus - 2 * round(3 * overlap)
            )
            if score > best_score:
                best, best_score = c, float(score)
        if best is None:
            break
        best.scored["score"] = best_score
        best.scored.update({"safety": best.safety, "impact": best.impact})
        chosen.append(best)
        pool = [c for c in pool if c is not best]
    return chosen


def build_questions(
    case: CaseModel,
    packs: list[RulePack] | None = None,
    advice: Advice | None = None,
    today: date | None = None,
    exclude: set[str] | None = None,
    urgent: list[tuple[str, list[str]]] | None = None,
) -> list[Question]:
    """`urgent`: (question, evidence) for a danger-sign combination (dangersigns.py); always asked first."""
    exclude = exclude or set()
    advice = advice or build_advice(case, today)
    packs = (
        packs
        if packs is not None
        else select(
            " ".join(
                [
                    *(c.name for c in case.conditions),
                    *(s.name for s in case.symptoms),
                    *(e.label for e in case.events),
                ]
            )
        )
    )
    anchors = _anchors(case)
    base: list[_Cand] = []
    for d in case.discrepancies:
        if d.rule_id != "R11":
            base += _from_discrepancy(d, case)
    for g in case.gaps:
        base += _from_gap(g, case)
    base += _symptom_course(case) + _decisions(packs, case) + _treatment_response(case, advice)
    base += [_Cand(q, "advice", ev, 5, 5, key=f"urgent:{n}") for n, (q, ev) in enumerate(urgent or [])]
    if urgent:  # a same-day danger sign: no "how long will recovery take" beside it
        exclude = exclude | {
            c.text
            for aud in ("current", "second")
            for c in _from_advice(advice, aud)
            if re.search(r"recovery", c.text, re.I)
        }
    cur_pool = [c for c in base if c.audience == "current"] + _from_advice(advice, "current")
    cur_pool += _results(case) + _medicines(case) + _med_checks(case) + _conditions(case)
    fill = _fillers(case)
    cur_pool += [c for c in fill if c.audience == "current"]
    sec_pool = [c for c in base if c.audience == "second"] + _from_advice(advice, "second")
    # the second-opinion doctor is asked for an independent view of the same issues, in their own words
    sec_pool += [
        _Cand(
            _second_wording(c.text),
            c.trigger,
            c.evidence,
            c.safety,
            c.impact,
            c.rule_id,
            "second",
            c.key + ":2",
        )
        for c in base
        if c.audience == "current" and c.trigger in ("gap", "discrepancy", "symptom_course")
    ]
    cur_pool = [c for c in cur_pool if c.audience == "current"]
    sec_pool += (
        [c for c in _results(case) + _conditions(case) if c.audience == "second"]
        + _second_view(case)
        + [c for c in fill if c.audience == "second"]
    )
    current = _rank(cur_pool, anchors, PER_DOCTOR, exclude)
    # the lists never share a question: a second-opinion candidate that repeats a current one is set aside
    # before ranking, so the next supported one takes its place and the list stays at five
    sec_pool = [s for s in sec_pool if all(not quality.near_duplicate(s.text, c.text, 0.8) for c in current)]
    second = _rank(sec_pool, anchors, PER_DOCTOR, exclude)
    if len(current) < PER_DOCTOR or len(second) < PER_DOCTOR:
        topups = _document_topups(case)
        if len(current) < PER_DOCTOR:
            have = [*cur_pool, *(t for t in topups if t.audience == "current")]
            current = _rank(have, anchors, PER_DOCTOR, exclude)
        if len(second) < PER_DOCTOR:
            have = [*sec_pool, *(t for t in topups if t.audience == "second")]
            have = [s for s in have if all(not quality.near_duplicate(s.text, c.text, 0.8) for c in current)]
            second = _rank(have, anchors, PER_DOCTOR, exclude)
    out: list[Question] = []
    for audience, picked in (("current_doctor", current), ("second_opinion_doctor", second)):
        for n, c in enumerate(picked[:PER_DOCTOR], start=1):
            out.append(
                Question(
                    id=f"q_{'c' if audience == 'current_doctor' else 's'}{n}",
                    audience=audience,
                    text=c.text,
                    trigger=c.trigger,
                    rule_id=c.rule_id,
                    evidence_ids=c.evidence or [d.id for d in case.documents[:1]],
                    score=c.scored.get("score", 0.0),
                    parts={k: float(v) for k, v in c.scored.items() if k != "score"},
                )
            )
    return out


def _second_wording(text: str) -> str:
    """The same issue asked of a second doctor: their own view, short (never over the word limit)."""
    body = text[0].lower() + text[1:] if not text.startswith("I ") else text
    lead = "In your view, " if len(f"In your view, {body}".split()) <= 20 else ""
    if text.startswith("I "):
        wrapped = f"{text.rstrip('.?')}. What would you advise?"
        return wrapped if len(wrapped.split()) <= 20 else text
    return f"{lead}{body}" if lead else text
