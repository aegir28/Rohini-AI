"""Dates exactly as far as a document states them. Nothing here guesses: a date that cannot be read without
guessing (for example 05/04/2026, which is day-first or month-first) stays `unknown` with its text kept.

A day is `day`; a month or a year covers its whole span (`start`..`end`); "A to B" is a `range`; "about 2019"
or "~March 2020" keeps its precision and is marked `uncertain`. The original wording is always kept in `text`.
"""

import calendar
import re
from typing import Literal

from app.schemas.common import IsoDate, WireModel

DatePrecision = Literal["day", "month", "year", "range", "unknown"]

_MONTHS = {
    m: i
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1
    )
}
_MONTH = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
    r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
)
_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DMY = re.compile(rf"^(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH})\.?,?\s+(\d{{4}})$", re.I)
_MDY = re.compile(rf"^({_MONTH})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})$", re.I)
_MY = re.compile(rf"^({_MONTH})\.?,?\s+(\d{{4}})$", re.I)
_Y = re.compile(r"^(\d{4})$")
_NUMERIC = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$")
_UNCERTAIN = re.compile(r"^(?:~|approx\.?|approximately|about|around|circa|c\.|abt\.?)\s*|\?$", re.I)
_RANGE = re.compile(r"\s+(?:to|until|till)\s+|\s+[-\u2013\u2014]\s+", re.I)
_FROM = re.compile(r"^from\s+", re.I)


class DocDate(WireModel):
    text: str | None = None  # as written; None when the document gives no date
    start: IsoDate | None = None  # first day the statement covers
    end: IsoDate | None = None  # last day it covers (equal to start for a day)
    precision: DatePrecision = "unknown"
    uncertain: bool = False

    @property
    def known(self) -> bool:
        return self.start is not None


def _valid(y: int, m: int, d: int) -> bool:
    return 1 <= m <= 12 and 1 <= d <= calendar.monthrange(y, m)[1]


def _day(y: int, m: int, d: int) -> tuple[str, str, str] | None:
    if not _valid(y, m, d):
        return None
    iso = f"{y:04d}-{m:02d}-{d:02d}"
    return iso, iso, "day"


def _single(text: str) -> tuple[str, str, str] | None:
    """(start, end, precision) for one date expression, or None when it cannot be read without guessing."""
    if m := _ISO.match(text):
        return _day(int(m[1]), int(m[2]), int(m[3]))
    if m := _DMY.match(text):
        return _day(int(m[3]), _MONTHS[m[2][:3].lower()], int(m[1]))
    if m := _MDY.match(text):
        return _day(int(m[3]), _MONTHS[m[1][:3].lower()], int(m[2]))
    if m := _MY.match(text):
        y, mo = int(m[2]), _MONTHS[m[1][:3].lower()]
        return f"{y:04d}-{mo:02d}-01", f"{y:04d}-{mo:02d}-{calendar.monthrange(y, mo)[1]:02d}", "month"
    if m := _Y.match(text):
        y = int(m[1])
        if 1900 <= y <= 2100:
            return f"{y:04d}-01-01", f"{y:04d}-12-31", "year"
        return None
    if m := _NUMERIC.match(text):
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        if a > 12 and b <= 12:  # only day-first is possible
            return _day(y, b, a)
        if b > 12 and a <= 12:  # only month-first is possible
            return _day(y, a, b)
        if a == b:  # 10/10/2026 reads the same either way
            return _day(y, b, a)
    return None  # includes the ambiguous 05/04/2026: never guessed


def parse_date(value: str | None) -> DocDate:
    """What the document says about a date, nothing added. Missing or unreadable: precision `unknown`."""
    if value is None or not value.strip():
        return DocDate()
    text = " ".join(value.split())
    body = text
    uncertain = False
    while (stripped := _UNCERTAIN.sub("", body, count=1).strip()) != body:
        uncertain, body = True, stripped
    body = _FROM.sub("", body)
    parts = [p.strip() for p in _RANGE.split(body) if p.strip()]
    if len(parts) == 2:
        first, last = _single(parts[0]), _single(parts[1])
        if first and last and first[0] <= last[1]:
            return DocDate(text=text, start=first[0], end=last[1], precision="range", uncertain=uncertain)
        return DocDate(text=text, uncertain=uncertain)
    single = _single(body)
    if single is None:
        return DocDate(text=text, uncertain=uncertain)
    start, end, precision = single
    return DocDate(text=text, start=start, end=end, precision=precision, uncertain=uncertain)  # type: ignore[arg-type]
