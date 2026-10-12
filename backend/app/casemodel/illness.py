"""Timeline maths for an illness: the onset date and today's day of illness from what the records say.

"Fever, day 4" on a report dated 29/09 means the fever started on 26/09 (day 1), so 12 October is day 17. These are
derived dates, never conflicts: they are only compared with a date that cannot agree with them."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

_WORDS = {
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
_NUM = r"(?P<n>\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten)"
_WHAT = r"(?P<what>fever|illness|symptoms?|cough|cold|headache|pain|complaints?)"
# "day 4 of fever", "fever day 4", "fever, day 4", "4th day of fever", "day-4 fever"
_DAY_OF = (
    re.compile(rf"\bday[\s\-]*{_NUM}\s*(?:of|with)\s*(?:the\s*)?{_WHAT}", re.I),
    re.compile(rf"\b{_WHAT}[\s,:;\-]*(?:on\s*)?day[\s\-]*{_NUM}\b", re.I),
    re.compile(rf"\b{_NUM}(?:st|nd|rd|th)\s*day\s*(?:of\s*)?{_WHAT}", re.I),
)
# "fever for 4 days", "fever x 4 days", "fever since 4 days"
_FOR_DAYS = re.compile(rf"\b{_WHAT}\s*(?:for|x|since|from)\s*{_NUM}\s*days?\b", re.I)
_DATE = re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})(?:[/.\-](\d{2,4}))?\b")


@dataclass(frozen=True)
class Onset:
    what: str
    onset: date
    reference: date
    day_on_reference: int
    quote: str


def _n(raw: str) -> int:
    return int(raw) if raw.isdigit() else _WORDS[raw.lower()]


def _date_in(text: str, default_year: int) -> date | None:
    m = _DATE.search(text)
    if not m:
        return None
    d, mo = int(m.group(1)), int(m.group(2))
    y = int(m.group(3)) if m.group(3) else default_year
    y += 2000 if y < 100 else 0
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def find_onset(text: str, reference: date) -> Onset | None:
    """The onset implied by "day N of <what>" in a document dated `reference`. A date written in the same line
    ("day 4 of fever on 29/09") is the reference for that line; otherwise the document's own date is."""
    for line in text.splitlines():
        hit = None
        for pattern in _DAY_OF:
            hit = pattern.search(line)
            if hit:
                break
        if hit is None:
            hit = _FOR_DAYS.search(line)
            if hit is not None:
                n = _n(hit.group("n"))
                ref = _date_in(line, reference.year) or reference
                return Onset(
                    hit.group("what").lower(), ref - timedelta(days=n), ref, n + 1, line.strip()[:160]
                )
            continue
        n = _n(hit.group("n"))
        if not 1 <= n <= 120:
            continue
        ref = _date_in(line, reference.year) or reference
        return Onset(hit.group("what").lower(), ref - timedelta(days=n - 1), ref, n, line.strip()[:160])
    return None


def day_of_illness(onset: date, today: date) -> int:
    """Day 1 is the day it started."""
    return (today - onset).days + 1
