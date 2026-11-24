"""Reading a prescription's text into medicine lines (the first of the two independent readings).

Handles the shorthand Indian prescriptions use: "Tab Paracetamol 650 mg | 1-1-1 | 5 days", "Cap Azee 500 OD x 3d",
"Syp Ascoril 5 ml TDS x 5/7", "T. Pan 40 BD before food x 1 week", "Povidone iodine gargle TDS x 5 days",
"1) Tab Dolo 650 mg 1-0-1 for 5 days". The duration is turned into days by code ("x 5/7" is 5 days, "x 2/52" is
2 weeks). A line it cannot read as a medicine is skipped, never guessed."""

import re
from dataclasses import dataclass

from app.casemodel import registries

_FORM = (
    r"tab(?:let)?s?|t|cap(?:sule)?s?|c|syp|syrup|susp(?:ension)?|inj(?:ection)?|oint(?:ment)?|cream|gel|lotion|"
    r"drops?|gargle|lozenges?|neb(?:uli[sz]ation)?|inh(?:aler)?|sachet|powder|spray|respules?"
)
_LEAD = re.compile(
    rf"^\s*(?:(?:medicine|med|drug|rx)\s*\d*\s*[:.\-)]\s*|\d{{1,2}}\s*[.)\-:]\s*)?(?P<form>{_FORM})\b\.?\s+(?P<rest>.+)$",
    re.I,
)
_NUMBERED = re.compile(
    r"^\s*(?:(?:medicine|med|drug)\s*\d+\s*[:.\-)]|\d{1,2}\s*[.)\-:])\s*(?P<rest>.+)$", re.I
)
_FREQ = re.compile(
    r"\b(?P<f>[0-4]\s*-\s*[0-4]\s*-\s*[0-4](?:\s*-\s*[0-4])?|once daily|twice daily|thrice daily|"
    r"once a day|twice a day|three times a day|four times a day|morning\s+and\s+(?:night|evening)|"
    r"morning,?\s+afternoon\s+and\s+(?:night|evening)|od|bd|bid|tds|tid|qid|q\.?i\.?d|hs|sos|prn|"
    r"at night|at bedtime|every\s*\d+\s*(?:hours?|hrs?)|stat)\b",
    re.I,
)
# the whole strength before the unit: "650", "49/51" or "5/160/12.5" (combination), never just the last number
_DOSE = re.compile(
    r"(?<![\d./])(?P<n>\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)*)\s*"
    r"(?P<u>mg(?:\s*/\s*\d*\s*ml)?|mcg|µg|ug|g|gm|ml|iu|%|units?)(?![A-Za-z])",
    re.I,
)
_DUR = re.compile(
    r"(?:\bx\s*|\bfor\s+|\bduration\s*[:\-]?\s*)?(?P<n>\d{1,3})\s*(?:/\s*(?P<unit7>7|52|12)\b|"
    r"(?P<u>days?|d\b|wks?|weeks?|months?|mths?))",
    re.I,
)
_FOOD = re.compile(
    r"\b(before food|after food|before meals?|after meals?|with food|empty stomach|a/c|p/c)\b", re.I
)
_NOT_MED = re.compile(
    r"\b(patient|name|date|diagnosis|vitals|temperature|follow-?up|review|advice|bp|pulse|weight|age|sex|"
    r"allerg|dr\.|doctor|signature|hospital|clinic|fictional|synthetic)\b",
    re.I,
)


@dataclass
class RxLine:
    name: str
    dose: str | None  # "650 mg"
    dose_num: float | None
    frequency: str | None
    per_day: int | None
    days: int | None
    duration_text: str | None
    food: str | None
    quote: str
    line_no: int
    unreadable: bool = False


def per_day(freq: str | None) -> int | None:
    """Doses per day from the written frequency: 1-0-1 is 2, BD is 2, TDS is 3. None for SOS/as needed."""
    if not freq:
        return None
    f = re.sub(r"[\s.,]", "", freq.lower())
    if re.fullmatch(r"[0-4]-[0-4]-[0-4](?:-[0-4])?", f):
        return sum(int(x) for x in f.split("-"))
    table = {
        "od": 1,
        "onceadaily": 1,
        "oncedaily": 1,
        "hs": 1,
        "atnight": 1,
        "atbedtime": 1,
        "stat": 1,
        "morningandnight": 2,
        "morningandevening": 2,
        "morningafternoonandnight": 3,
        "morningafternoonandevening": 3,
        "bd": 2,
        "bid": 2,
        "twicedaily": 2,
        "twiceaday": 2,
        "tds": 3,
        "tid": 3,
        "thricedaily": 3,
        "threetimesaday": 3,
        "qid": 4,
        "fourtimesaday": 4,
    }
    return table.get(f)


def days_of(n: int, unit7: str | None, unit: str | None) -> int | None:
    """A duration in days: "5 days", "5d", "x 5/7" (days), "x 2/52" (weeks), "2 weeks", "1 month"."""
    if unit7 == "7":
        return n
    if unit7 == "52":
        return n * 7
    if unit7 == "12":
        return n * 30
    u = (unit or "").lower()
    if u.startswith("d"):
        return n
    if u.startswith("w"):
        return n * 7
    if u.startswith("m"):
        return n * 30
    return None


def parse_line(line: str, line_no: int = 0) -> RxLine | None:
    if _NOT_MED.search(line) and not _LEAD.match(line):
        return None
    m = _LEAD.match(line)
    numbered = _NUMBERED.match(line) if not m else None
    body = m.group("rest") if m else (numbered.group("rest") if numbered else None)
    if (
        body is None
        and registries.medicine(line)
        and (_FREQ.search(line) or _DOSE.search(line) or _DUR.search(line))
    ):
        body = line.strip()  # a medicine written without a form word ("Povidone iodine gargle TDS x 5 days")
    if body is None:
        return None
    if (
        m
        and re.search(r"illegible|unreadable|\.{4,}|\?{2,}", body, re.I)
        and not re.search(r"[A-Za-z]{4,}", re.sub(r"illegible|unreadable", "", body, flags=re.I))
    ):
        return RxLine("UNREADABLE", None, None, None, None, None, None, None, line.strip(), line_no, True)
    body = re.sub(r"\s*\|\s*", " | ", body).strip()
    if not m and not (registries.medicine(body) or _FREQ.search(body)):
        return None
    cut = len(body)
    for rx in (_FREQ, _DOSE, _DUR, _FOOD, re.compile(r"\|")):
        hit = rx.search(body)
        if hit:
            cut = min(cut, hit.start())
    name_part = body[:cut]
    # a brand with its strength in the name ("Dolo 650"): the number stays as the dose, the name is the words
    nm = re.match(
        r"^(?P<name>[A-Za-z][A-Za-z\- +&./]*?)(?:\s+(?P<num>\d{2,4}))?\s*$", name_part.strip(" ,:-")
    )
    if not nm:
        return None
    name = nm.group("name").strip(" ,:-+&/.")
    if len(name) < 3:
        return None
    dose = _DOSE.search(body)
    dose_text = (
        f"{re.sub(r'\s+', '', dose.group('n'))} {re.sub(r'\s+', '', dose.group('u').lower())}"
        if dose
        else (nm.group("num") or None)
    )
    dose_num = (
        (None if "/" in dose.group("n") else float(dose.group("n")))
        if dose
        else (float(nm.group("num")) if nm.group("num") else None)
    )
    f = _FREQ.search(body)
    freq = re.sub(r"\s+", "", f.group("f")) if f and "-" in f.group("f") else (f.group("f") if f else None)
    offset = f.end() if f else 0
    d = next(
        (
            h
            for h in (*_DUR.finditer(body, offset), *_DUR.finditer(body))
            if not (dose and h.start() < dose.end() and dose.start() < h.end())  # "5/160 mg" is a strength
        ),
        None,
    )
    days = days_of(int(d.group("n")), d.group("unit7"), d.group("u")) if d else None
    food = _FOOD.search(body)
    return RxLine(
        name=name,
        dose=dose_text,
        dose_num=dose_num,
        frequency=freq,
        per_day=per_day(freq),
        days=days,
        duration_text=f"{days} days" if days else None,
        food=food.group(1).lower() if food else None,
        quote=line.strip(),
        line_no=line_no,
        unreadable=bool(re.search(r"illegible|unreadable|\.{4,}|\?{2,}", line, re.I)),
    )


def parse_prescription_text(text: str) -> list[RxLine]:
    out: list[RxLine] = []
    for n, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue
        line = parse_line(raw, n)
        if line is not None:
            out.append(line)
    return out
