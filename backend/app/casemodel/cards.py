"""The two reader-facing sections that explain the records in simple words, kept apart:

* "Your prescription": one card per medicine (what it is for, how to take it, when the course ends and whether it is
  finished), the vitals noted at the visit, what the doctor wrote, the advice, and the follow-up date.
* "Your test reports": one card per test group, each test with a status (a colour AND a word), what it measures with a
  real-life example, and what this result means for this person.

The reviewed wording lives in registry/explanations.yaml; this module only fills in the case-specific lines.
Pure code. A part that could not be read is left out (never guessed) and a medicine the glossary does not know says
"ask your doctor or pharmacist what it is for" rather than inventing a purpose."""

import re
from datetime import date, timedelta
from typing import Any

from app.casemodel import glossary, illness, registries
from app.casemodel.dates import day_month, day_month_year
from app.casemodel.entities import UNREADABLE, CaseModel, MedicationStatement, Observation
from app.casemodel.i18n import Say
from app.casemodel.labs import display_name

_FOOD = re.compile(
    r"\b(after|before|with)\s+(?:food|meals?|breakfast|lunch|dinner)\b|\bempty stomach\b|\b(?:a/f|b/f)\b",
    re.I,
)
_FORM = re.compile(
    r"\b(tab(?:let)?|cap(?:sule)?|syp|syrup|inj(?:ection)?|oint(?:ment)?|cream|drops?|gtt)\b", re.I
)
_FORM_WORD = {
    "tab": "Tablet",
    "tablet": "Tablet",
    "cap": "Capsule",
    "capsule": "Capsule",
    "syp": "Syrup",
    "syrup": "Syrup",
    "inj": "Injection",
    "injection": "Injection",
    "oint": "Ointment",
    "ointment": "Ointment",
    "cream": "Cream",
    "drop": "Drops",
    "drops": "Drops",
    "gtt": "Drops",
}
_FORM_HI = {
    "Tablet": "गोली",
    "Capsule": "कैप्सूल",
    "Syrup": "सिरप",
    "Injection": "इंजेक्शन",
    "Ointment": "मरहम",
    "Cream": "क्रीम",
    "Drops": "बूँदें",
}
_FORM_HING = {
    "Tablet": "Goli",
    "Capsule": "Capsule",
    "Syrup": "Syrup",
    "Injection": "Injection",
    "Ointment": "Marham",
    "Cream": "Cream",
    "Drops": "Boondein",
}
_TIMES = {
    1: ("once a day", "दिन में 1 बार", "din mein 1 baar"),
    2: ("twice a day", "दिन में 2 बार", "din mein 2 baar"),
    3: ("3 times a day", "दिन में 3 बार", "din mein 3 baar"),
    4: ("4 times a day", "दिन में 4 बार", "din mein 4 baar"),
}
_SLOT = {
    "m": ("morning", "सुबह", "subah"),
    "a": ("afternoon", "दोपहर", "dopahar"),
    "e": ("evening", "शाम", "shaam"),
    "n": ("night", "रात", "raat"),
}
_WORD_FREQ = (
    (re.compile(r"\b(?:od|once (?:a )?dail?y?|once a day|1 ?x ?daily)\b", re.I), 1),
    (re.compile(r"\b(?:bd|bid|twice (?:a )?dail?y?|twice a day)\b", re.I), 2),
    (re.compile(r"\b(?:tds|tid|thrice|three times (?:a )?dail?y?|three times a day)\b", re.I), 3),
    (re.compile(r"\b(?:qid|qds|four times (?:a )?dail?y?|four times a day)\b", re.I), 4),
)
_NUMBER = re.compile(r"(\d{1,3})")
_FOLLOW = re.compile(r"\b(?:review|follow[- ]?up|f/u|fu|revisit|come back|see me)\b", re.I)
_AFTER_DAYS = re.compile(r"\bafter\s+(\d{1,3})\s*(day|week)s?\b", re.I)


def tx(en: str, hi: str | None = None, hinglish: str | None = None) -> dict[str, Any]:
    """A text in the four registers. Without Hindi or Hinglish wording the English is repeated and `translated` is
    False (the page says so)."""
    return {
        "en": en,
        "simple": en,
        "hi": hi or en,
        "hinglish": hinglish or en,
        "translated": hi is not None and hinglish is not None,
    }


def from_say(s: Say) -> dict[str, Any]:
    return {**s, "translated": True}


def _d(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(iso) if iso else None
    except ValueError:
        return None


def _label_short(d: date) -> str:
    return day_month(d)


def _label(d: date) -> str:
    return day_month_year(d)


def _freq(code: str | None, quote: str) -> tuple[str, str, str] | None:
    """ "1-0-1" / "BD" / "twice daily" in words, in English, Hindi and Hinglish."""
    text = f"{code or ''} {quote}"
    m = re.search(r"\b([0-4])\s*-\s*([0-4])\s*-\s*([0-4])(?:\s*-\s*([0-4]))?\b", text)
    if m:
        parts = [int(x) for x in m.groups() if x is not None]
        n = sum(1 for p in parts if p)
        if n == 0:
            return None
        order = "mae" if len(parts) == 3 else "mane"
        slots = [_SLOT[ch] for ch, p in zip(order, parts, strict=False) if p]
        t = _TIMES.get(n, (f"{n} times a day", f"दिन में {n} बार", f"din mein {n} baar"))
        return (
            f"{t[0]} ({', '.join(s[0] for s in slots)})",
            f"{t[1]} ({', '.join(s[1] for s in slots)})",
            f"{t[2]} ({', '.join(s[2] for s in slots)})",
        )
    for rx, n in _WORD_FREQ:
        if rx.search(text):
            return _TIMES[n]
    if re.search(r"\b(?:hs|at (?:night|bedtime))\b", text, re.I):
        return ("at bedtime", "सोते समय", "sote samay")
    if re.search(r"\b(?:sos|prn|if needed|when needed)\b", text, re.I):
        return ("only if needed", "ज़रूरत पड़ने पर ही", "zaroorat padne par hi")
    return None


def _food(quote: str) -> tuple[str, str, str] | None:
    m = _FOOD.search(quote)
    if not m:
        return None
    low = m.group(0).lower()
    if "empty" in low:
        return ("on an empty stomach", "खाली पेट", "khali pet")
    if low.startswith("before") or low.startswith("b/f"):
        return ("before food", "खाने से पहले", "khane se pehle")
    if low.startswith("with"):
        return ("with food", "खाने के साथ", "khane ke saath")
    return ("after food", "खाने के बाद", "khane ke baad")


def _days(duration: str | None) -> int | None:
    m = _NUMBER.search(duration or "")
    return int(m.group(1)) if m else None


def _course_end(m: MedicationStatement, rx_date: date | None) -> date | None:
    end = _d(m.end_date)
    if end:
        return end
    days = _days(m.duration)
    start = _d(m.start_date) or rx_date
    return start + timedelta(days=days - 1) if (days and start) else None


def medicine_card(m: MedicationStatement, rx_date: date | None, today: date) -> dict[str, Any] | None:
    """One card, or None for a medicine that could not be read (that is said once, as a note)."""
    if m.name == UNREADABLE:
        return None
    ex = glossary.explanations()
    reg = registries.medicine(m.name)
    key = None if reg else glossary.match("medicines", m.name)
    spec = ex["medicines"].get(key) if key else None
    side: Say | None
    if reg:
        purpose, side = registries.medicine_purpose(reg), registries.medicine_watch(reg)
    else:
        purpose = glossary.say(spec["purpose"] if spec else ex["unknown_medicine"]["purpose"])
        side = glossary.say(spec["side_effects"]) if spec else None
    quote = m.quote or ""
    form_m = _FORM.search(quote)
    form = _FORM_WORD.get(form_m.group(1).lower()) if form_m else None
    freq = _freq(m.frequency, quote)
    food = _food(quote)
    days = _days(m.duration)
    en, hi, hing = [], [], []
    first = " ".join(x for x in ((form or ""), (m.dose or "")) if x)
    if first:
        en.append(first)
        hi.append(" ".join(x for x in (_FORM_HI.get(form or "", ""), m.dose or "") if x))
        hing.append(" ".join(x for x in (_FORM_HING.get(form or "", ""), m.dose or "") if x))
    if freq:
        en.append(freq[0])
        hi.append(freq[1])
        hing.append(freq[2])
    if food:
        en.append(food[0])
        hi.append(food[1])
        hing.append(food[2])
    if days:
        en.append(f"for {days} days")
        hi.append(f"{days} दिन तक")
        hing.append(f"{days} din tak")
    how = tx(", ".join(en), ", ".join(hi), ", ".join(hing)) if en else None
    # the same without the form and the dose (the line already starts with the name and the dose)
    skip = 1 if first else 0
    how_short = tx(", ".join(en[skip:]), ", ".join(hi[skip:]), ", ".join(hing[skip:])) if en[skip:] else None
    end = _course_end(m, rx_date)
    finished: bool | None = None
    ends: dict[str, Any] | None = None
    if end is not None:
        finished = end < today
        left = (end - today).days
        if finished:
            ends = tx(
                f"The course ended on {_label(end)}. It is finished.",
                f"कोर्स {_label(end)} को ख़त्म हुआ। यह पूरा हो चुका है।",
                f"Course {_label(end)} ko khatam hua. Yeh poora ho chuka hai.",
            )
        else:
            ends = tx(
                f"The course ends on {_label(end)} ({left + 1} day{'s' if left else ''} left).",
                f"कोर्स {_label(end)} को ख़त्म होगा ({left + 1} दिन बाकी)।",
                f"Course {_label(end)} ko khatam hoga ({left + 1} din baaki).",
            )
    until = None
    if end is not None:
        until = (
            tx(f"ended {_label_short(end)}", f"{_label_short(end)} को ख़त्म", f"{_label_short(end)} ko khatam")
            if finished
            else tx(f"until {_label_short(end)}", f"{_label_short(end)} तक", f"{_label_short(end)} tak")
        )
    return {
        "name": m.name,
        "dose": m.dose,
        "how_short": how_short,
        "until": until,
        "form": form,
        "purpose": from_say(purpose),
        "how": how,
        "ends": ends,
        "end_date": end.isoformat() if end else None,
        "finished": finished,
        "side_effects": from_say(side) if side else None,
        "evidence": [m.id],
        "known_purpose": spec is not None or reg is not None,
    }


_DIAG_EXPECTS = {
    "viral fever": {"fever", "body_ache", "headache", "weakness", "cold", "cough", "chills"},
    "viral": {"fever", "body_ache", "headache", "weakness", "cold", "cough", "sore_throat", "chills"},
    "urti": {"cold", "blocked_nose", "sore_throat", "cough", "fever", "headache"},
    "uri": {"cold", "blocked_nose", "sore_throat", "cough", "fever", "headache"},
    "lrti": {"cough", "breathless", "chest_pain", "fever", "wheeze"},
    "gastroenteritis": {"vomiting", "diarrhoea", "stomach_pain", "nausea", "fever"},
    "uti": {"burning_urine", "frequent_urine", "fever", "back_pain"},
}


def doctor_wrote(case: CaseModel, rx_doc_id: str | None, symptom_keys: set[str]) -> dict[str, Any] | None:
    """The diagnosis the doctor wrote, explained, and whether today's symptoms still fit it."""
    conds = [c for c in case.conditions if rx_doc_id is None or c.doc_id == rx_doc_id]
    if not conds:
        return None
    c = conds[0]
    raw = c.name.strip()
    low = raw.lower().rstrip(".")
    ab = glossary.abbreviations()["terms"].get(low)
    plain_map = glossary.explanations()["diagnoses_written"]
    if ab and ab["kind"] == "diagnosis":
        mean = tx(str(ab["meaning"]))
    elif low in plain_map:
        mean = from_say(glossary.say(plain_map[low]))
    else:
        mean = None
    text = tx(
        f"Your doctor wrote: {raw}" + (f" — {mean['en']}" if mean else ""),
        f"आपके डॉक्टर ने लिखा: {raw}" + (f" — {mean['hi']}" if mean and mean["translated"] else ""),
        f"Aapke doctor ne likha: {raw}" + (f" — {mean['hinglish']}" if mean and mean["translated"] else ""),
    )
    expect = next((v for k, v in _DIAG_EXPECTS.items() if k in low), None)
    fits: bool | None = None
    fit_line: dict[str, Any] | None = None
    if expect is not None and symptom_keys:
        hit = sorted(symptom_keys & expect)
        names = [glossary.explanations()["symptoms"][k]["name"]["en"].lower() for k in hit[:3]]
        fits = bool(hit)
        fit_line = (
            tx(
                f"Your symptoms now ({', '.join(names)}) still fit this.",
                f"आपके अभी के लक्षण ({', '.join(glossary.explanations()['symptoms'][k]['name']['hi'] for k in hit[:3])}) इससे अब भी मेल खाते हैं।",
                f"Aapke abhi ke lakshan ({', '.join(glossary.explanations()['symptoms'][k]['name']['hinglish'] for k in hit[:3])}) isse ab bhi mel khate hain.",
            )
            if fits
            else tx(
                "Your symptoms now do not clearly match this. Tell your doctor.",
                "आपके अभी के लक्षण इससे साफ़ मेल नहीं खाते। अपने डॉक्टर को बताएँ।",
                "Aapke abhi ke lakshan isse saaf mel nahin khate. Apne doctor ko batayein.",
            )
        )
    return {"text": text, "fits": fits, "fit_line": fit_line, "evidence": [c.id]}


def _vital_status(o: Observation, today: date) -> tuple[str, dict[str, Any] | None]:
    """("ok" | "watch" | "alert", a plain word) for a vital sign, against the limits in analysis_profiles.yaml."""
    t = glossary.analysis_profiles()["items"]["vitals"]["thresholds"]
    name = o.name.lower()
    v = o.value_num
    if "temp" in name and v is not None:
        f = v * 9 / 5 + 32 if v < 50 else v
        if f >= t["high_fever_f"]:
            return "alert", tx("High fever", "तेज़ बुखार", "Tez bukhar")
        if f >= t["fever_f"]:
            return "watch", tx("Fever", "बुखार", "Bukhar")
        return "ok", tx("Normal", "सामान्य", "Normal")
    if "spo2" in name or "oxygen" in name:
        if v is not None and v < t["spo2_low"]:
            return "alert", tx("Low oxygen", "ऑक्सीजन कम", "Oxygen kam")
        return "ok", tx("Normal", "सामान्य", "Normal")
    if "pulse" in name or "heart rate" in name:
        if v is not None and v > t["pulse_fast"]:
            return "watch", tx("Fast pulse", "तेज़ नब्ज़", "Tez nabz")
        return "ok", tx("Normal", "सामान्य", "Normal")
    if "pressure" in name or name.strip() in ("bp",):
        m = re.search(r"(\d{2,3})\s*/\s*(\d{2,3})", f"{o.value or ''} {o.quote or ''}")
        if m:
            sys_, dia = int(m.group(1)), int(m.group(2))
            if sys_ >= t["bp_high"][0] or dia >= t["bp_high"][1]:
                return "watch", tx("High", "ज़्यादा", "Zyada")
            if sys_ < t["bp_low"][0] or dia < t["bp_low"][1]:
                return "watch", tx("Low", "कम", "Kam")
            return "ok", tx("Normal", "सामान्य", "Normal")
    return "ok", None


def follow_up(
    case: CaseModel, rx_doc_id: str | None, rx_date: date | None, today: date
) -> dict[str, Any] | None:
    ev = next(
        (
            e
            for e in case.events
            if e.event_type == "treatment"
            and _FOLLOW.search(e.label)
            and (rx_doc_id is None or e.doc_id == rx_doc_id)
        ),
        None,
    )
    if ev is None:
        return None
    due = _d(ev.date)
    m = _AFTER_DAYS.search(ev.label)
    if due is None and m and rx_date:
        n = int(m.group(1)) * (7 if m.group(2).lower() == "week" else 1)
        due = rx_date + timedelta(days=n)
    label = ev.label.strip().rstrip(".")
    if due is None:
        return {
            "text": tx(f"Follow-up: {label}.", f"फ़ॉलो-अप: {label}।", f"Follow-up: {label}."),
            "passed": None,
            "date": None,
            "evidence": [ev.id],
        }
    passed = due < today
    return {
        "text": tx(
            f"Follow-up: {label}. That was around {_label(due)}."
            if passed
            else f"Follow-up: {label}. This is due around {_label(due)}.",
            f"फ़ॉलो-अप: {label}। यह लगभग {_label(due)} को था।"
            if passed
            else f"फ़ॉलो-अप: {label}। यह लगभग {_label(due)} को है।",
            f"Follow-up: {label}. Yeh lagbhag {_label(due)} ko tha."
            if passed
            else f"Follow-up: {label}. Yeh lagbhag {_label(due)} ko hai.",
        ),
        "passed": passed,
        "date": due.isoformat(),
        "evidence": [ev.id],
    }


def prescription_section(case: CaseModel, symptom_keys: set[str], today: date) -> dict[str, Any] | None:
    meds = [m for m in case.medications if m.has_prescription or m.source == "explicit"]
    rx_doc = next((d for d in case.documents if d.doc_type == "prescription"), None)
    if not meds and rx_doc is None:
        return None
    rx_date = _d(rx_doc.doc_date) if rx_doc else None
    cards = [c for m in meds if (c := medicine_card(m, rx_date, today))]
    vitals = []
    for o in case.observations:
        if o.category == "vital" and (rx_doc is None or o.doc_id == rx_doc.id):
            level, word = _vital_status(o, today)
            vitals.append(
                {
                    "name": display_name(o.name),
                    "value": f"{o.value or ''} {o.unit or ''}".strip(),
                    "level": level,
                    "word": word,
                    "evidence": [o.id],
                }
            )
    advice = [
        e
        for e in case.events
        if e.event_type == "treatment" and rx_doc and e.doc_id == rx_doc.id and not _FOLLOW.search(e.label)
    ]
    if not (cards or vitals):
        return None
    return {
        "date": rx_date.isoformat() if rx_date else None,
        "cards": cards,
        "vitals": vitals,
        "doctor_wrote": doctor_wrote(case, rx_doc.id if rx_doc else None, symptom_keys),
        "advice": [{"text": tx(e.label.strip().rstrip(".") + "."), "evidence": [e.id]} for e in advice],
        "follow_up": follow_up(case, rx_doc.id if rx_doc else None, rx_date, today),
    }


# ── test reports ───────────────────────────────────────────────────────────────────────────────────────────
_POS = re.compile(r"\b(positive|reactive|detected|present)\b", re.I)
_NEG = re.compile(r"\b(negative|non[- ]?reactive|not detected|absent|nil)\b", re.I)
_WORD_COLOUR = {
    "normal": "green",
    "negative": "green",
    "slightly_high": "amber",
    "slightly_low": "amber",
    "high": "red",
    "low": "red",
    "positive": "red",
    "critical": "red",
    "not_judged": "grey",
}


_PLAIN_RESULT = re.compile(
    r"^\s*(positive|reactive|detected|present|negative|non[- ]?reactive|not detected|absent|nil)\s*$", re.I
)
_CATEGORICAL = re.compile(r"blood group|abo\b|rh factor|rh type", re.I)


def latest_labs(case: CaseModel) -> list[Observation]:
    """The newest readable result of each test: the one list every count and every card is made from."""
    by_test: dict[str, list[Observation]] = {}
    for o in case.observations:
        if o.category == "lab" and not o.unreadable:
            by_test.setdefault(display_name(o.name).lower(), []).append(o)
    return [sorted(h, key=lambda o: o.date or "")[-1] for h in by_test.values()]


def test_status(o: Observation) -> str:
    """normal | slightly_high | high | slightly_low | low | negative | positive | not_judged"""
    if o.implausible:  # a value no person can have: shown only as a possible typing or unit error
        return "not_judged"
    if o.interpretation:
        return "negative" if o.interpretation == "negative" else "positive"
    if o.critical and o.status in ("high", "low"):
        return "critical"
    plain = _PLAIN_RESULT.match(o.value or "")
    if o.value_num is None and plain and not _CATEGORICAL.search(o.name):
        return "negative" if _NEG.search(plain.group(1)) else "positive"
    if (
        o.value_num is None
        and not o.range_low
        and not o.range_high
        and o.status in ("no_range", "not_classifiable")
    ):
        return "not_judged"
    if o.status == "normal":
        return "normal"
    if o.status in ("no_range", "not_classifiable"):
        return "not_judged"
    v = o.value_num
    if o.status == "high":
        if v is not None and o.range_high:
            return "slightly_high" if (v - o.range_high) / abs(o.range_high) <= 0.2 else "high"
        return "high"
    if o.status == "low":
        if v is not None and o.range_low:
            return "slightly_low" if (o.range_low - v) / abs(o.range_low) <= 0.1 else "low"
        return "low"
    return "not_judged"


def _meaning(
    o: Observation, status: str, key: str | None, spec: dict[str, Any] | None, day: int | None
) -> dict[str, Any]:
    v = f"{o.value or ''} {o.unit or ''}".strip()
    rng = o.reference_range
    usual = o.range_source == "usual"
    if status == "normal":
        if usual:
            return tx(
                f"Your result ({v}) is normal when compared with usual ranges"
                + (f" ({rng})." if rng else "."),
                f"आपका नतीजा ({v}) सामान्य सीमाओं से तुलना करने पर सामान्य है" + (f" ({rng})।" if rng else "।"),
                f"Aapka nateeja ({v}) usual ranges se tulna karne par normal hai"
                + (f" ({rng})." if rng else "."),
            )
        return tx(
            f"Your result ({v}) is inside the lab's normal range" + (f" ({rng})." if rng else "."),
            f"आपका नतीजा ({v}) लैब की सामान्य सीमा में है" + (f" ({rng})।" if rng else "।"),
            f"Aapka nateeja ({v}) lab ki normal seema mein hai" + (f" ({rng})." if rng else "."),
        )
    if status in ("negative", "positive"):
        neg = status == "negative"
        base = tx(
            "Nothing was found in this test." if neg else "This test found a sign of what it looks for.",
            "इस जाँच में कुछ नहीं मिला।" if neg else "इस जाँच में वह निशान मिला जिसे यह ढूँढती है।",
            "Is jaanch mein kuch nahin mila."
            if neg
            else "Is jaanch mein woh nishaan mila jise yeh dhundhti hai.",
        )
        timing = (glossary.analysis_profiles()["items"]["infection_test"]["timing"]).get(key or "")
        if day is not None and timing:
            lo, hi = timing["reliable_days"]
            if lo <= day <= hi:
                add = tx(
                    f" It was done on day {day} of the illness, which is a good time for this test.",
                    f" यह बीमारी के दिन {day} पर हुई, जो इस जाँच के लिए अच्छा समय है।",
                    f" Yeh bimari ke din {day} par hui, jo is jaanch ke liye accha samay hai.",
                )
            else:
                add = tx(
                    f" It was done on day {day} of the illness, which is {'early' if day < lo else 'late'} for this test, so your doctor may want to repeat it.",
                    f" यह बीमारी के दिन {day} पर हुई, जो इस जाँच के लिए {'जल्दी' if day < lo else 'देर'} है, इसलिए डॉक्टर इसे दोहराना चाहेंगे।",
                    f" Yeh bimari ke din {day} par hui, jo is jaanch ke liye {'jaldi' if day < lo else 'der'} hai, isliye doctor ise dohrana chahenge.",
                )
            return {k: (base[k] + add[k]) if k != "translated" else base[k] and add[k] for k in base}
        return base
    if status == "not_judged" and o.status == "not_classifiable":
        return tx(
            f"The result is {v}. Whether this is normal depends on whether you had eaten, and the report does not say.",
            f"नतीजा {v} है। यह सामान्य है या नहीं, यह इस पर निर्भर है कि आपने खाया था या नहीं, और रिपोर्ट यह नहीं बताती।",
            f"Nateeja {v} hai. Yeh normal hai ya nahin, yeh is par nirbhar hai ki aapne khaya tha ya nahin, aur report yeh nahin batati.",
        )
    if status == "not_judged":
        return tx(
            f"The result is {v}. The report printed no range for it, so ask your doctor what it means for you.",
            f"नतीजा {v} है। रिपोर्ट में इसकी कोई सीमा नहीं छपी, इसलिए डॉक्टर से पूछें कि आपके लिए इसका क्या मतलब है।",
            f"Nateeja {v} hai. Report mein iski koi seema nahin chhapi, isliye doctor se poochein ki aapke liye iska kya matlab hai.",
        )
    if status == "critical":
        above = o.status == "high"
        return tx(
            f"Your result ({v}) is far {'above' if above else 'below'} {('the usual range' if usual else 'the lab range') + (f' ({rng})' if rng else '')}. "
            "Please contact your doctor soon.",
            f"आपका नतीजा ({v}) सीमा से बहुत {'ऊपर' if above else 'नीचे'} है। कृपया जल्द डॉक्टर से संपर्क करें।",
            f"Aapka nateeja ({v}) seema se bahut {'upar' if above else 'neeche'} hai. Kripya jaldi doctor se sampark karein.",
        )
    word = {
        "slightly_high": ("a little above", "थोड़ा ऊपर", "thoda upar"),
        "high": ("above", "ऊपर", "upar"),
        "slightly_low": ("a little below", "थोड़ा नीचे", "thoda neeche"),
        "low": ("below", "नीचे", "neeche"),
    }[status]
    line = spec.get("high" if "high" in status else "low") if spec else None
    extra = glossary.say(line) if line else None
    whose = (
        ("the usual range", "सामान्य सीमा", "usual seema")
        if usual
        else ("the lab's range", "लैब की सीमा", "lab ki seema")
    )
    base = tx(
        f"Your result ({v}) is {word[0]} {whose[0]}" + (f" ({rng})." if rng else "."),
        f"आपका नतीजा ({v}) {whose[1]}" + (f" ({rng})" if rng else "") + f" से {word[1]} है।",
        f"Aapka nateeja ({v}) {whose[2]}" + (f" ({rng})" if rng else "") + f" se {word[2]} hai.",
    )
    if extra:
        return {
            **{k: f"{base[k]} {extra[k]}" for k in ("en", "simple", "hi", "hinglish")},
            "translated": True,
        }
    return base


def _trend(history: list[Observation]) -> dict[str, Any] | None:
    """A repeated test, oldest to newest: where it started, where it is, and the direction."""
    nums = [(o.date, o.value_num, o) for o in history if o.value_num is not None and o.date]
    if len(nums) < 2:
        return None
    first, last = nums[0], nums[-1]
    delta = last[1] - first[1]
    direction = "steady" if abs(delta) <= 0.02 * abs(first[1] or 1) else ("down" if delta < 0 else "up")
    unit = last[2].unit or ""
    pts = ", ".join(f"{day_month(_d(d) or date.today())}: {v:g}" for d, v, _ in nums)
    word = {
        "down": ("coming down", "घट रहा है", "ghat raha hai"),
        "up": ("going up", "बढ़ रहा है", "badh raha hai"),
        "steady": ("about the same", "लगभग वैसा ही", "lagbhag waisa hi"),
    }[direction]
    return {
        "direction": direction,
        "points": [{"date": d, "value": v} for d, v, _ in nums],
        "text": tx(
            f"It has been checked {len(nums)} times ({pts} {unit}). It is {word[0]}.".replace("  ", " "),
            f"यह {len(nums)} बार जाँचा गया है ({pts} {unit})। यह {word[1]}।".replace("  ", " "),
            f"Yeh {len(nums)} baar jaancha gaya hai ({pts} {unit}). Yeh {word[2]}.".replace("  ", " "),
        ),
    }


def test_cards(case: CaseModel, today: date, onset: date | None) -> dict[str, Any] | None:
    """One card per test (the newest result), grouped; a test done more than once also shows where it is heading."""
    ex = glossary.explanations()
    by_test: dict[str, list[Observation]] = {}
    for o in case.observations:
        if o.category == "lab" and not o.unreadable:
            by_test.setdefault(display_name(o.name).lower(), []).append(o)
    groups: dict[str, list[dict[str, Any]]] = {}
    attention: list[str] = []
    normal: list[str] = []
    for history in by_test.values():
        history.sort(key=lambda o: o.date or "")
        o = history[-1]
        key = glossary.match("tests", o.name)
        spec = ex["tests"].get(key or "")
        status = test_status(o)
        group = (spec or {}).get("group", "other_tests")
        day = illness.day_of_illness(onset, d) if onset and (d := _d(o.date)) else None
        name = display_name(o.name)
        trend = _trend(history)
        meaning = _meaning(o, status, key, spec, day)
        if trend and trend["direction"] == "down" and status in ("high", "slightly_high", "critical"):
            more = tx(
                " It is still above the range, but coming down.",
                " यह अब भी सीमा से ऊपर है, पर घट रहा है।",
                " Yeh ab bhi seema se upar hai, par ghat raha hai.",
            )
            meaning = {
                k: (meaning[k] + more[k]) if k != "translated" else meaning[k] and more[k] for k in meaning
            }
        card = {
            "name": name,
            "value": f"{o.value or ''} {o.unit or ''}".strip(),
            "range": o.reference_range,
            "date": o.date,
            "status": status,
            "status_word": from_say(glossary.say(ex["status_words"][status])),
            "colour": _WORD_COLOUR[status],
            "measures": from_say(glossary.say(spec["measures"])) if spec else None,
            "meaning": meaning,
            "trend": trend,
            "evidence": [x.id for x in history],
        }
        groups.setdefault(group, []).append(card)
        if status != "not_judged":  # nothing to judge: it is not counted as normal or as needing attention
            (normal if status in ("normal", "negative") else attention).append(name)
    if not groups:
        return None
    out = []
    for gid, tests in groups.items():
        tests = [t for t in tests if t["status"] != "not_judged"] or tests
        bad = [t for t in tests if t["status"] not in ("normal", "negative", "not_judged")]
        title = from_say(
            glossary.say(ex["test_group_titles"].get(gid, ex["test_group_titles"]["other_tests"]))
        )
        n = len(tests)
        summary = (
            tx(
                f"All {n} result{'s' if n != 1 else ''} are fine.",
                f"सभी {n} नतीजे ठीक हैं।",
                f"Sabhi {n} nateeje theek hain.",
            )
            if not bad
            else tx(
                f"{len(bad)} of {n} result{'s' if n != 1 else ''} need{'' if len(bad) != 1 else 's'} attention: {', '.join(t['name'] for t in bad)}.",
                f"{n} में से {len(bad)} नतीजों पर ध्यान चाहिए: {', '.join(t['name'] for t in bad)}।",
                f"{n} mein se {len(bad)} nateejon par dhyan chahiye: {', '.join(t['name'] for t in bad)}.",
            )
        )
        out.append(
            {
                "group": gid,
                "title": title,
                "summary": summary,
                "tests": tests,
                "together": _together(gid, tests),
                "evidence": [e for t in tests for e in t["evidence"]],
                "badge": None,
            }
        )
    return {"groups": out, "glance": {"normal": normal, "attention": attention}}


def _together(group: str, tests: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Tests read together (the CBC parts as one, CRP next to the white cells)."""
    names = {t["name"].lower(): t for t in tests}
    crp = next((t for k, t in names.items() if "crp" in k or "c-reactive" in k), None)
    if group == "infection_marker" and crp and crp["status"] in ("high", "slightly_high"):
        return tx(
            "The CRP is raised. The body is showing inflammation, which often happens with an infection.",
            "सीआरपी बढ़ा हुआ है। शरीर में सूजन दिख रही है, जो अक्सर संक्रमण में होती है।",
            "CRP badha hua hai. Sharir mein sujan dikh rahi hai, jo aksar infection mein hoti hai.",
        )
    return None
