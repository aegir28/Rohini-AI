"""The reader-facing sections of the SHORT default view: In short, Your symptoms, What doctors usually consider, Your
prescription, Your test reports, What to do next, When to get help urgently. Pure code over the case model; every item
carries the entity ids it rests on, and every text is in four registers (see cards.tx).

Every section obeys the limits in brief.py (4 short lines, up to 8 symptoms, 3 conditions, one line per medicine, only
the results that need attention, 3 next steps) for ANY case; the full lists stay in the document for the details toggle.
The case type (profiles.py) decides which sections lead and which are left out when they have nothing useful to say."""

import re
from datetime import date
from typing import Any

from app.casemodel import brief, cards, conditions, glossary, profiles
from app.casemodel.advice import Advice
from app.casemodel.cards import from_say, tx
from app.casemodel.dates import day_month
from app.casemodel.entities import CaseModel, Symptom
from app.casemodel.guard import find_red_flags
from app.casemodel.symptoms import aligned_days, duration_say, lasted_days

_HOW_WORDS: dict[str, tuple[str, str]] = {
    "on and off": ("रुक-रुक कर", "ruk-ruk kar"),
    "comes and goes": ("आता-जाता रहता है", "aata-jaata rehta hai"),
    "occasional": ("कभी-कभी", "kabhi-kabhi"),
    "at night": ("रात में", "raat mein"),
    "in the morning": ("सुबह", "subah"),
    "after meals": ("खाने के बाद", "khane ke baad"),
    "getting worse": ("बढ़ता हुआ", "badhta hua"),
    "getting better": ("घटता हुआ", "ghatta hua"),
    "all the time": ("हर समय", "har samay"),
    "every day": ("हर दिन", "har din"),
    "constant": ("लगातार", "lagatar"),
    "persistent": ("लगातार बना रहने वाला", "lagatar bana rehne wala"),
    "intermittent (comes and goes)": ("आता-जाता (रुक-रुक कर)", "aata-jaata (ruk-ruk kar)"),
    "affects sleep": ("नींद पर असर", "neend par asar"),
}


def _cause_words(phrase: str) -> tuple[str, str] | None:
    """ "because of the cough" in Hindi and Hinglish, from the reviewed symptom names."""
    m = re.fullmatch(r"because of the (.+)", phrase)
    if not m:
        return None
    for spec in glossary.explanations()["symptoms"].values():
        if str(spec["name"]["en"]).lower() == m.group(1):
            return f"{spec['name']['hi']} के कारण", f"{spec['name']['hinglish'].lower()} ke kaaran"
    return None


def _how_words(how: str | None) -> tuple[str, str]:
    """The Hindi and Hinglish of a (possibly comma-joined) frequency phrase."""
    parts = [p.strip() for p in (how or "").split(",") if p.strip()]
    hi: list[str] = []
    hing: list[str] = []
    for p in parts:
        pair = _HOW_WORDS.get(p) or _cause_words(p)
        if pair:
            hi.append(pair[0])
            hing.append(pair[1])
    return ", ".join(hi), ", ".join(hing)


_SEE_URGENT = tx(
    "See a doctor urgently. If this is an emergency, call 112 now.",
    "तुरंत डॉक्टर को दिखाएँ। यदि यह आपातकाल है, तो अभी 112 पर कॉल करें।",
    "Turant doctor ko dikhayein. Agar yeh emergency hai, to abhi 112 par call karein.",
)
_AREA_WORDS = (
    ("nose_throat", r"nose|throat|sinus|ear"),
    ("chest", r"chest|breath|cough|heart|lung"),
    ("head", r"head|dizz|eye|vision|face"),
    ("stomach", r"stomach|belly|vomit|nausea|loose|motion|abdom|gut|digest"),
    ("urine", r"urin|pee"),
    (
        "bones_joints",
        r"finger|hand|arm|leg|knee|foot|ankle|joint|bone|back|neck|shoulder|hip|muscle|swell|stiff|pain",
    ),
    ("skin", r"skin|rash|itch"),
)


def _name_say(s: Symptom) -> dict[str, str]:
    spec = glossary.explanations()["symptoms"].get(s.key) if s.key else None
    if spec:
        said = glossary.say(spec["name"])
        return {k: str(said[k]) for k in ("en", "simple", "hi", "hinglish")}
    phrase = brief.clean_phrase(s.name)  # never a sentence copied from the person, never first person
    return {"en": phrase, "simple": phrase, "hi": phrase, "hinglish": phrase}


def symptom_text(s: Symptom, today: date, days: int | None = None) -> dict[str, Any]:
    """One short line: "Fever, on and off, for about 17 days". A frequency word is shown only when the source used it."""
    name = _name_say(s)
    known = s.key is not None
    n = days if days is not None else lasted_days(s, today)
    how = s.how
    how_hi, how_hing = _how_words(how)
    if n is not None:
        d = duration_say(n)
        mid = f", {how}" if how else ""
        return tx(
            f"{name['en']}{mid}, for {d[0]}",
            f"{name['hi']}{', ' + how_hi if how else ''}, {d[1]} से",
            f"{name['hinglish']}{', ' + how_hing if how else ''}, {d[2]} se",
        ) | ({"translated": known} if not known else {})
    if s.duration_days and s.asof:
        d = duration_say(s.duration_days)
        when = day_month(date.fromisoformat(s.asof))
        mid = f", {how}" if how else ""
        return tx(
            f"{name['en']}{mid}, for {d[0]} on {when}",
            f"{name['hi']}{', ' + how_hi if how else ''}, {when} को {d[1]} से",
            f"{name['hinglish']}{', ' + how_hing if how else ''}, {when} ko {d[2]} se",
        ) | ({"translated": known} if not known else {})
    if how:
        return tx(f"{name['en']}, {how}", f"{name['hi']}, {how_hi}", f"{name['hinglish']}, {how_hing}") | (
            {"translated": known} if not known else {}
        )
    out = tx(name["en"], name["hi"], name["hinglish"])
    out["translated"] = known
    return out


def _group_of(s: Symptom) -> str:
    spec = glossary.explanations()["symptoms"].get(s.key) if s.key else None
    if spec:
        return str(spec.get("group", "whole_body"))
    low = s.name.lower()
    for group, rx in _AREA_WORDS:
        if re.search(rx, low):
            return group
    return "whole_body"  # never an "Other" group of raw sentences


def symptoms_section(case: CaseModel, today: date) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(at most 8 one-line symptoms, grouped by body area). Overlapping symptoms were merged when the case was built."""
    days = aligned_days(case, today)
    items: list[dict[str, Any]] = []
    for s in case.symptoms:
        items.append(
            {
                "text": symptom_text(s, today, days[s.id]),
                "label": _name_say(s),
                "group": _group_of(s),
                "key": s.key,
                "days": days[s.id],
                "evidence": [s.id],
                "badge": None,
                "from": "you" if s.sources == ["you"] else ("records" if "you" not in s.sources else "both"),
                "_rank": (0 if s.key else 1, 0 if days[s.id] else 1, -(days[s.id] or 0)),
            }
        )
    items = sorted(items, key=lambda i: i["_rank"])[: brief.MAX_SYMPTOMS]
    order = list(glossary.explanations()["groups"])
    for i in items:
        i.pop("_rank")
    items.sort(key=lambda i: (order.index(i["group"]) if i["group"] in order else 99, -(i["days"] or 0)))
    groups = [
        {"id": g, "title": from_say(glossary.group_title(g))}
        for g in order
        if any(i["group"] == g for i in items)
    ]
    return items, groups


def red_flag_items(case: CaseModel) -> list[dict[str, Any]]:
    out = []
    for sid in find_red_flags(case):
        s = next((x for x in case.symptoms if x.id == sid), None)
        if s is not None:
            out.append(
                {
                    "text": tx(brief.clean_phrase(s.name)),
                    "action": _SEE_URGENT,
                    "evidence": [s.id],
                    "badge": None,
                }
            )
            continue
        o = next((x for x in case.observations if x.id == sid), None)
        if o is not None:  # a critical result or a dangerous vital sign
            shown = f"{o.name}: {o.value}{' ' + o.unit if o.unit else ''}"
            out.append({"text": tx(shown), "action": _SEE_URGENT, "evidence": [o.id], "badge": None})
            continue
        c = next((x for x in case.conditions if x.id == sid), None)
        if c is not None:  # a time-critical condition written in the records
            out.append(
                {
                    "text": tx(brief.clean_phrase(c.name)),
                    "action": _SEE_URGENT,
                    "evidence": [c.id],
                    "badge": None,
                }
            )
    return out


def condition_items(
    case: CaseModel, today: date, interim: list[dict[str, Any]] | None, neuro: bool, urgent: bool = False
) -> list[dict[str, Any]]:
    out = []
    for rank, c in enumerate(conditions.possible_conditions(case, today, interim, neuro, urgent), start=1):
        ev = c.get("_ev") or [s.id for s in case.symptoms[:2]]
        out.append(
            {
                "text": c["name"],
                "short": c.get("short") or c["name"],
                "why": c["why"],
                "confirm": c["confirm"],
                "rank": rank,
                "evidence": list(dict.fromkeys(ev)),
                "badge": None,
                "must_not_miss": bool(c.get("must_not_miss")),
            }
        )
    return out


# ── prescription: one compact line per medicine ─────────────────────────────────────────────────────────
def rx_section(
    rx_cards: list[dict[str, Any]], unreadable: int
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """("Name dose: what it is for; how to take it; until when" for each distinct medicine, the course status once)."""
    latest: dict[str, dict[str, Any]] = {}
    for c in rx_cards:  # the same medicine on two prescriptions is one line (the newest)
        k = c["name"].lower()
        if k not in latest or (c["end_date"] or "") >= (latest[k]["end_date"] or ""):
            latest[k] = c
    lines = []
    for c in latest.values():
        parts: dict[str, list[str]] = {k: [] for k in ("en", "simple", "hi", "hinglish")}
        for n, piece in enumerate((c["purpose"], c["how_short"], c["until"])):
            if piece:
                for k in parts:
                    v = piece[k].rstrip(".")
                    parts[k].append(v[:1].lower() + v[1:] if n == 0 and k in ("en", "simple") else v)
        head = c["name"] + (f" {c['dose']}" if c["dose"] else "")
        text = {k: f"{head}: " + "; ".join(v) + "." for k, v in parts.items()}
        text["translated"] = bool(c["purpose"].get("translated"))  # type: ignore[assignment]
        lines.append({"text": text, "evidence": c["evidence"], "badge": None, "name": c["name"]})
    cs = list(latest.values())
    ends = [c["end_date"] for c in cs if c["end_date"]]
    status = None
    if ends and cs:
        last = day_month(date.fromisoformat(max(ends)))
        done = sum(1 for c in cs if c["finished"])
        if done == len(cs):
            status = tx(
                f"All your courses have ended (the last on {last}).",
                f"आपके सभी कोर्स ख़त्म हो चुके हैं (आख़िरी {last} को)।",
                f"Aapke sabhi course khatam ho chuke hain (aakhri {last} ko).",
            )
        elif done == 0:
            status = tx(
                f"Your courses run until {last}.",
                f"आपके कोर्स {last} तक चलेंगे।",
                f"Aapke course {last} tak chalenge.",
            )
        else:
            status = tx(
                f"{done} of your {len(cs)} courses {'has' if done == 1 else 'have'} ended.",
                f"आपके {len(cs)} में से {done} कोर्स ख़त्म हो चुके हैं।",
                f"Aapke {len(cs)} mein se {done} course khatam ho chuke hain.",
            )
    _ = unreadable
    return lines, status


# ── tests and other reports: only what needs attention ──────────────────────────────────────────────────
def tests_short(tc: dict[str, Any] | None, case: CaseModel) -> dict[str, Any]:
    attention: list[dict[str, Any]] = []
    normal = 0
    if tc:
        for g in tc["groups"]:
            for t in g["tests"]:
                if t["status"] == "not_judged":
                    continue  # nothing to say about it in the default view (a doctor question if it matters)
                if t["status"] in ("normal", "negative"):
                    normal += 1
                    continue
                value = f" ({t['value']})" if t["value"] else ""
                rng = (
                    {
                        "en": f"The lab's range is {t['range']}.",
                        "hi": f"लैब की सीमा {t['range']} है।",
                        "hinglish": f"Lab ki seema {t['range']} hai.",
                    }
                    if t["range"]
                    else None
                )
                more = {
                    k: (
                        t["measures"][k]
                        if t["measures"]
                        else (rng.get(k if k in rng else "en", "") if rng else "")
                    )
                    for k in ("en", "simple", "hi", "hinglish")
                }
                text = {
                    k: f"{t['name']}: {t['status_word'][k]}{value}. {more[k]}".strip()
                    for k in ("en", "simple", "hi", "hinglish")
                }
                text["translated"] = True  # type: ignore[assignment]
                attention.append(
                    {"text": text, "evidence": t["evidence"], "badge": None, "colour": t["colour"]}
                )
    attention = attention[: brief.MAX_ATTENTION_LINES]
    n_bad = len(tc["glance"]["attention"]) if tc else 0
    normal_line = None
    if normal:
        normal_line = (
            tx(
                f"All your other {normal} results are normal.",
                f"आपके बाक़ी सभी {normal} नतीजे सामान्य हैं।",
                f"Aapke baaki sabhi {normal} nateeje normal hain.",
            )
            if n_bad
            else tx(
                f"All {normal} of your results are normal.",
                f"आपके सभी {normal} नतीजे सामान्य हैं।",
                f"Aapke sabhi {normal} nateeje normal hain.",
            )
        )
    others = []
    for st in case.imaging[:3]:
        first = re.sub(
            r"^(?:findings?|impression)\s*:\s*",
            "",
            (st.findings[0] if st.findings else "").strip(),
            flags=re.I,
        ).rstrip(".")
        if not first:
            continue
        what = "photo" if st.modality == "photo" else ("Report" if st.modality == "imaging" else st.modality)
        when = f" ({day_month(date.fromisoformat(st.study_date))})" if st.study_date else ""
        line = f"{what[:1].upper() + what[1:]}{when}: {brief.shorten(first, 12).rstrip('.')}."
        others.append({"text": tx(line), "evidence": [st.id], "badge": None})
    return {"attention": attention, "normal_line": normal_line, "other_reports": others}


# ── what to do next: at most three ──────────────────────────────────────────────────────────────────────
def next_steps_short(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The three that matter most: who to see first, then tests or plans, then anything else."""
    rank = {"see_first": 0, "test": 1, "warning": 2, "plan": 2, "cause": 3, "recovery": 3, "specialist": 4}
    best = sorted(steps, key=lambda s: rank.get(str(s.get("kind")), 5))[: brief.MAX_NEXT_STEPS]
    out = []
    for s in best:
        item = dict(s)
        item["text"] = dict(s["text"])
        for k in ("en", "simple"):
            item["text"][k] = brief.shorten(item["text"][k], 20)
        out.append(item)
    return out


# ── In short: four lines at most ────────────────────────────────────────────────────────────────────────
def _lab(iso: str) -> str:
    try:
        return day_month(date.fromisoformat(iso))
    except ValueError:
        return iso


def in_short(
    case: CaseModel,
    adv: Advice,
    today: date,
    sym_items: list[dict[str, Any]],
    rx_lines: list[dict[str, Any]],
    rx_status: dict[str, Any] | None,
    tc: dict[str, Any] | None,
    see_first: str | None,
    unreadable: int = 0,
) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    ids = [i["evidence"][0] for i in sym_items[:3]] or [d.id for d in case.documents[:1]]
    if sym_items:
        shown = sorted(sym_items, key=lambda i: brief.priority(i["label"]["en"]))[:3]
        en = ", ".join(i["label"]["en"].lower() for i in shown)
        hi = ", ".join(i["label"]["hi"] for i in shown)
        hing = ", ".join(i["label"]["hinglish"].lower() for i in shown)
        top = max((i["days"] or 0 for i in shown), default=0)
        d = duration_say(top) if top else None
        lines.append(
            {
                "text": tx(
                    f"Your main problems are {en}" + (f", for {d[0]}." if d else "."),
                    f"आपकी मुख्य परेशानियाँ: {hi}" + (f", {d[1]} से।" if d else "।"),
                    f"Aapki mukhya pareshaniyan: {hing}" + (f", {d[2]} se." if d else "."),
                ),
                "evidence": ids,
                "badge": None,
            }
        )
    if tc:
        g = tc["glance"]
        n_ok, n_bad = len(g["normal"]), len(g["attention"])
        ev = [
            e
            for gr in tc["groups"]
            for t in gr["tests"]
            if t["status"] != "not_judged"
            for e in t["evidence"]
        ][:6]
        if n_bad:
            names = g["attention"][:3]
            more = n_bad - len(names)
            if more:
                listed = ", ".join(names) + f" and {more} more"
            else:
                listed = ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1]
            lines.append(
                {
                    "text": tx(
                        f"{n_bad} of your {n_ok + n_bad} results {'needs' if n_bad == 1 else 'need'} attention: {listed}.",
                        f"आपके {n_ok + n_bad} में से {n_bad} नतीजों पर ध्यान चाहिए: {listed}।",
                        f"Aapke {n_ok + n_bad} mein se {n_bad} nateejon par dhyan chahiye: {listed}.",
                    ),
                    "evidence": ev,
                    "badge": None,
                }
            )
        elif n_ok:
            lines.append(
                {
                    "text": tx(
                        f"All {n_ok} of your results are normal.",
                        f"आपके सभी {n_ok} नतीजे सामान्य हैं।",
                        f"Aapke sabhi {n_ok} nateeje normal hain.",
                    ),
                    "evidence": ev,
                    "badge": None,
                }
            )
    if rx_lines:
        n = len(rx_lines)
        unread_en = f" {unreadable} could not be read clearly." if unreadable else ""
        unread_hi = f" {unreadable} साफ़ नहीं पढ़ी जा सकी।" if unreadable else ""
        unread_hing = f" {unreadable} saaf nahin padhi ja saki." if unreadable else ""
        names = [str(c.get("name") or "").strip() for c in rx_lines[:3] if c.get("name")]
        named = (
            f": {', '.join(names)}" + (f" and {n - len(names)} more" if n > len(names) else "")
            if names
            else ""
        )
        tail = ""
        if rx_status:
            tail = (
                " "
                + rx_status["en"]
                .split("(")[0]
                .strip()
                .replace("All your courses have ended", "The courses have ended")
                .rstrip(".")
                + "."
            )
        lines.append(
            {
                "text": tx(
                    f"Your prescription has {n} medicine{'s' if n != 1 else ''}{named}.{tail}{unread_en}",
                    f"आपकी पर्ची में {n} दवाइयाँ हैं।{unread_hi}",
                    f"Aapki parchi mein {n} dawaiyan hain.{unread_hing}",
                ),
                "evidence": [e for line in rx_lines for e in line["evidence"]][:6],
                "badge": None,
            }
        )
    if see_first:
        lines.append(
            {
                "text": tx(
                    f"Start with your {see_first.split('(')[0].strip()}.",
                    f"सबसे पहले अपने {see_first} से मिलें।",
                    f"Sabse pehle apne {see_first} se milein.",
                ),
                "evidence": adv.see_first_evidence or ids,
                "badge": None,
            }
        )
    return lines[: brief.MAX_SHORT_LINES]


def build(
    case: CaseModel,
    adv: Advice,
    today: date,
    interim_notes: dict[str, Any],
    see_first: str | None,
    next_steps: list[dict[str, Any]],
    source_text: str = "",
) -> dict[str, Any]:
    """Everything the short default view shows, plus the case types that chose it."""
    types = profiles.detect(case, interim_notes.get("case_types"), source_text)
    sym_items, sym_groups = symptoms_section(case, today)
    keys = {s.key for s in case.symptoms if s.key}
    rx = cards.prescription_section(case, {k for k in keys if k}, today)
    tc = cards.test_cards(case, today, adv.onset)
    conds = condition_items(
        case, today, interim_notes.get("conditions"), adv.red_flags_neuro, adv.red_flags_any
    )
    flags = red_flag_items(case)
    unreadable = sum(1 for m in case.medications if m.name == "UNREADABLE")
    rx_lines, rx_status = rx_section(rx["cards"] if rx else [], unreadable)
    ts = tests_short(tc, case)
    short = in_short(case, adv, today, sym_items, rx_lines, rx_status, tc, see_first, unreadable)
    has = {
        "in_short": bool(short),
        "symptoms": bool(sym_items),
        "possible_conditions": bool(conds),
        "prescription": bool(rx_lines or unreadable),
        "test_cards": bool(ts["attention"] or ts["normal_line"] or ts["other_reports"]),
        "images": bool(case.imaging),
        "next_steps": bool(next_steps),
        "questions": True,
        "urgent": True,
    }
    order = [s for s in profiles.sections(types) if has.get(s, True)]
    return {
        "case_types": profiles.labels(types),
        "profile": {
            "types": types,
            "matters_most": profiles.matters_most(types),
            "question_focus": profiles.question_focus(types),
            "charts": profiles.charts(types),
        },
        "default_sections": order,
        "in_short": short,
        "symptoms": sym_items,
        "symptom_groups": sym_groups,
        "red_flags": flags,
        "conditions": conds,
        "conditions_note": conditions.DISCLAIMER,
        "prescription": (
            {
                "date": rx["date"],
                "vitals": rx["vitals"],
                "doctor_wrote": rx["doctor_wrote"],
                "advice": rx["advice"],
                "follow_up": rx["follow_up"],
            }
            if rx
            else None
        ),
        "rx_lines": rx_lines,
        "rx_status": rx_status,
        "prescription_cards": [
            {"text": tx(c["name"] + (f" {c['dose']}" if c["dose"] else "")), "badge": None, **c}
            for c in (rx["cards"] if rx else [])
        ],
        "tests_short": ts,
        "test_cards": (tc["groups"] if tc else []),
        "tests_glance": (tc["glance"] if tc else None),
        "next_steps_short": next_steps_short(next_steps),
    }
