"""The reader-facing sections added for the simple default view: In short, Your symptoms, What doctors usually consider,
Your prescription, Your test reports, When to get help urgently. Pure code over the case model; every item carries the
entity ids it rests on, and every text is in four registers (see cards.tx). The case type (profiles.py) decides which
of them lead and which are left out when they have nothing useful to say."""

from datetime import date
from typing import Any

from app.casemodel import cards, conditions, glossary, profiles
from app.casemodel.advice import Advice
from app.casemodel.cards import from_say, tx
from app.casemodel.entities import CaseModel, Symptom
from app.casemodel.guard import RED_FLAG, find_red_flags
from app.casemodel.symptoms import lasted_days

MAX_SHORT = 5  # the "In short" lines: three to five
_PATTERN = {
    "on_and_off": ("coming and going", "रुक-रुक कर", "ruk-ruk kar"),
    "worse": ("getting worse", "बढ़ता हुआ", "badhta hua"),
    "better": ("getting better", "घटता हुआ", "ghatta hua"),
    "constant": ("all the time", "लगातार", "lagatar"),
}
_SEE_URGENT = tx(
    "See a doctor urgently. If this is an emergency, call 112 now.",
    "तुरंत डॉक्टर को दिखाएँ। यदि यह आपातकाल है, तो अभी 112 पर कॉल करें।",
    "Turant doctor ko dikhayein. Agar yeh emergency hai, to abhi 112 par call karein.",
)


def duration_say(n: int) -> tuple[str, str, str]:
    """A length of time in a person's words: "5 days", "about 17 days", "about 2 weeks", "about 3 months"."""
    if n < 14:
        return f"{n} days" if n != 1 else "1 day", f"{n} दिन", f"{n} din"
    if n < 60:
        if n % 7 == 0:
            w = n // 7
            return f"about {w} weeks", f"लगभग {w} हफ़्ते", f"lagbhag {w} hafte"
        return f"about {n} days", f"लगभग {n} दिन", f"lagbhag {n} din"
    m = round(n / 30)
    return f"about {m} months", f"लगभग {m} महीने", f"lagbhag {m} mahine"


def symptom_text(s: Symptom, today: date) -> dict[str, Any]:
    key = s.key
    spec = glossary.explanations()["symptoms"].get(key) if key else None
    name = (
        glossary.say(spec["name"])
        if spec
        else {"en": s.name[:1].upper() + s.name[1:], "simple": s.name, "hi": s.name, "hinglish": s.name}
    )
    pat = _PATTERN.get(s.pattern or "")
    n = lasted_days(s, today)
    if n is not None:
        d = duration_say(n)
        if pat and s.pattern in ("on_and_off", "worse", "better"):
            return tx(
                f"{name['en']}, {pat[0]}, for {d[0]}",
                f"{name['hi']}, {pat[1]}, {d[1]} से",
                f"{name['hinglish']}, {pat[2]}, {d[2]} se",
            )
        return tx(f"{name['en']}, for {d[0]}", f"{name['hi']}, {d[1]} से", f"{name['hinglish']}, {d[2]} se")
    if s.duration_days and s.asof:
        d = duration_say(s.duration_days)
        when = date.fromisoformat(s.asof).strftime("%-d %b")
        extra = f", {pat[0]}" if pat else ""
        extra_hi = f", {pat[1]}" if pat else ""
        extra_hing = f", {pat[2]}" if pat else ""
        return tx(
            f"{name['en']}{extra}, for {d[0]} when noted on {when}",
            f"{name['hi']}{extra_hi}, {when} को लिखे जाने पर {d[1]} से",
            f"{name['hinglish']}{extra_hing}, {when} ko likhe jaane par {d[2]} se",
        )
    if pat:
        return tx(f"{name['en']}, {pat[0]}", f"{name['hi']}, {pat[1]}", f"{name['hinglish']}, {pat[2]}")
    out = tx(name["en"], name["hi"], name["hinglish"])
    out["translated"] = spec is not None
    return out


def symptoms_section(case: CaseModel, today: date) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(one item per symptom, the groups in order). A symptom keeps the longest duration known from any source."""
    items: list[dict[str, Any]] = []
    spec_all = glossary.explanations()["symptoms"]
    for s in case.symptoms:
        spec = spec_all.get(s.key) if s.key else None
        group = (spec or {}).get("group", "other")
        items.append(
            {
                "text": symptom_text(s, today),
                "group": group,
                "key": s.key,
                "days": lasted_days(s, today),
                "evidence": [s.id],
                "badge": None,
                "from": "you" if s.sources == ["you"] else ("records" if "you" not in s.sources else "both"),
            }
        )
    order = list(glossary.explanations()["groups"])
    groups = [
        {"id": g, "title": from_say(glossary.group_title(g))}
        for g in order
        if any(i["group"] == g for i in items)
    ]
    items.sort(key=lambda i: (order.index(i["group"]), -(i["days"] or 0)))
    return items, groups


def red_flag_items(case: CaseModel) -> list[dict[str, Any]]:
    out = []
    for sid in find_red_flags(case):
        s = next((x for x in case.symptoms if x.id == sid), None)
        if s is not None:
            out.append(
                {
                    "text": tx(s.name[:1].upper() + s.name[1:]),
                    "action": _SEE_URGENT,
                    "evidence": [s.id],
                    "badge": None,
                }
            )
    return out


def condition_items(
    case: CaseModel, today: date, interim: list[dict[str, Any]] | None, neuro: bool
) -> list[dict[str, Any]]:
    out = []
    for rank, c in enumerate(conditions.possible_conditions(case, today, interim, neuro), start=1):
        ev = c.get("_ev") or [s.id for s in case.symptoms[:2]]
        out.append(
            {
                "text": c["name"],
                "why": c["why"],
                "confirm": c["confirm"],
                "rank": rank,
                "evidence": list(dict.fromkeys(ev)),
                "badge": None,
            }
        )
    return out


def in_short(
    case: CaseModel,
    adv: Advice,
    today: date,
    rx: dict[str, Any] | None,
    tcards: dict[str, Any] | None,
    conds: list[dict[str, Any]],
    see_first: str | None,
) -> list[dict[str, Any]]:
    """Three to five plain lines: what you have, what the tests and the prescription show, what doctors usually consider,
    and what to do first."""
    lines: list[dict[str, Any]] = []
    ids = [s.id for s in case.symptoms[:3]] or [d.id for d in case.documents[:1]]
    if case.symptoms:
        shown = [s for s in case.symptoms if s.key][:4] or case.symptoms[:4]
        names = [
            glossary.say(glossary.explanations()["symptoms"][s.key]["name"])
            if s.key
            else {"en": s.name, "hi": s.name, "hinglish": s.name}
            for s in shown
        ]
        lead = max((lasted_days(s, today) or 0 for s in shown), default=0)
        d = duration_say(lead) if lead else None
        en = ", ".join(n["en"].lower() for n in names)
        hi = ", ".join(n["hi"] for n in names)
        hing = ", ".join(n["hinglish"].lower() for n in names)
        lines.append(
            {
                "text": tx(
                    f"Your main problems are {en}" + (f", for {d[0]}." if d else "."),
                    f"आपकी मुख्य परेशानियाँ हैं: {hi}" + (f", {d[1]} से।" if d else "।"),
                    f"Aapki mukhya pareshaniyan hain: {hing}" + (f", {d[2]} se." if d else "."),
                ),
                "evidence": ids,
                "badge": None,
            }
        )
    if tcards:
        g = tcards["glance"]
        n_ok, n_bad = len(g["normal"]), len(g["attention"])
        if n_bad:
            bad = ", ".join(g["attention"][:3])
            fine_en = f"{n_ok} of your {n_ok + n_bad} test results are fine. " if n_ok else ""
            fine_hi = f"आपके {n_ok + n_bad} में से {n_ok} नतीजे ठीक हैं। " if n_ok else ""
            fine_hing = f"Aapke {n_ok + n_bad} mein se {n_ok} nateeje theek hain. " if n_ok else ""
            lines.append(
                {
                    "text": tx(
                        f"{fine_en}{bad} need{'s' if n_bad == 1 else ''} attention.",
                        f"{fine_hi}{bad} पर ध्यान चाहिए।",
                        f"{fine_hing}{bad} par dhyan chahiye.",
                    ),
                    "evidence": [e for gr in tcards["groups"] for t in gr["tests"] for e in t["evidence"]][
                        :6
                    ],
                    "badge": None,
                }
            )
        else:
            lines.append(
                {
                    "text": tx(
                        f"All {n_ok} of your test results are fine.",
                        f"आपके सभी {n_ok} नतीजे ठीक हैं।",
                        f"Aapke sabhi {n_ok} nateeje theek hain.",
                    ),
                    "evidence": [e for gr in tcards["groups"] for t in gr["tests"] for e in t["evidence"]][
                        :6
                    ],
                    "badge": None,
                }
            )
    if rx and rx["cards"]:
        cs = rx["cards"]
        done = [c for c in cs if c["finished"]]
        end = max((c["end_date"] for c in cs if c["end_date"]), default=None)
        n = len(cs)
        tail_en = tail_hi = tail_hing = ""
        if end and len(done) == n:
            tail_en, tail_hi, tail_hing = (
                f" The course is finished (it ended on {_lab(end)}).",
                f" कोर्स पूरा हो चुका है ({_lab(end)} को ख़त्म)।",
                f" Course poora ho chuka hai ({_lab(end)} ko khatam).",
            )
        elif end:
            tail_en, tail_hi, tail_hing = (
                f" The course runs until {_lab(end)}.",
                f" कोर्स {_lab(end)} तक चलेगा।",
                f" Course {_lab(end)} tak chalega.",
            )
        lines.append(
            {
                "text": tx(
                    f"Your prescription has {n} medicine{'s' if n != 1 else ''}.{tail_en}",
                    f"आपकी पर्ची में {n} दवाइयाँ हैं।{tail_hi}",
                    f"Aapki parchi mein {n} dawaiyan hain.{tail_hing}",
                ),
                "evidence": [e for c in cs for e in c["evidence"]][:6],
                "badge": None,
            }
        )
    if conds:
        top = conds[0]
        lines.append(
            {
                "text": tx(
                    f"Doctors usually consider {top['text']['en'][:1].lower() + top['text']['en'][1:]}. This is a possibility to discuss, not a diagnosis.",
                    f"डॉक्टर आम तौर पर यह मानते हैं: {top['text']['hi']}। यह चर्चा के लिए एक संभावना है, निदान नहीं।",
                    f"Doctor aam taur par yeh maante hain: {top['text']['hinglish']}. Yeh charcha ke liye ek sambhavna hai, diagnosis nahin.",
                ),
                "evidence": top["evidence"],
                "badge": None,
            }
        )
    if see_first:
        lines.append(
            {
                "text": tx(
                    f"Start with your {see_first}.",
                    f"सबसे पहले अपने {see_first} से मिलें।",
                    f"Sabse pehle apne {see_first} se milein.",
                ),
                "evidence": adv.see_first_evidence or ids,
                "badge": None,
            }
        )
    return lines[:MAX_SHORT]


def _lab(iso: str) -> str:
    try:
        return date.fromisoformat(iso).strftime("%-d %b")
    except ValueError:
        return iso


def build(
    case: CaseModel, adv: Advice, today: date, interim_notes: dict[str, Any], see_first: str | None
) -> dict[str, Any]:
    """Everything the simple default view shows, plus the case types that chose it."""
    types = profiles.detect(case, interim_notes.get("case_types"))
    sym_items, sym_groups = symptoms_section(case, today)
    keys = {s.key for s in case.symptoms if s.key}
    rx = cards.prescription_section(case, {k for k in keys if k}, today)
    tc = cards.test_cards(case, today, adv.onset)
    conds = condition_items(case, today, interim_notes.get("conditions"), adv.red_flags_neuro)
    flags = red_flag_items(case)
    short = in_short(case, adv, today, rx, tc, conds, see_first)
    has = {
        "in_short": bool(short),
        "symptoms": bool(sym_items),
        "possible_conditions": bool(conds),
        "prescription": bool(rx),
        "test_cards": bool(tc),
        "images": bool(case.imaging),
        "next_steps": True,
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
        "prescription_cards": [
            {"text": tx(c["name"] + (f" {c['dose']}" if c["dose"] else "")), "badge": None, **c}
            for c in (rx["cards"] if rx else [])
        ],
        "test_cards": (tc["groups"] if tc else []),
        "tests_glance": (tc["glance"] if tc else None),
    }


_ = RED_FLAG  # the red-flag pattern lives in guard.py; imported so a change there is visible here
