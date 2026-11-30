"""Code-first extraction from page text: lab values, medicines, dates, diagnoses, vitals, allergies.
Every extracted item keeps the exact line text it came from (verified against the page by readers.py)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import injection

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

_DATE_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DATE_DMY = re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})\b")
_DATE_TXT = re.compile(r"\b(\d{1,2})[\s\-]([A-Za-z]{3,9})[\s\-,.]*(\d{4})\b")
_DATE_LABEL = re.compile(r"\b(date|dated|collected|collection|reported|report date|sample date|visit|admission|discharge date)\b", re.I)


def _iso(y: int, m: int, d: int) -> str | None:
    if y < 100:
        y += 2000
    if 1900 <= y <= 2100 and 1 <= m <= 12 and 1 <= d <= 31:
        return f"{y:04d}-{m:02d}-{d:02d}"
    return None


def find_dates(line: str) -> list[str]:
    out: list[str] = []
    for m in _DATE_ISO.finditer(line):
        d = _iso(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            out.append(d)
    for m in _DATE_TXT.finditer(line):
        mon = MONTHS.get(m.group(2)[:3].lower())
        if mon:
            d = _iso(int(m.group(3)), mon, int(m.group(1)))
            if d:
                out.append(d)
    for m in _DATE_DMY.finditer(line):
        d = _iso(int(m.group(3)), int(m.group(2)), int(m.group(1)))  # Indian dd/mm/yyyy
        if d:
            out.append(d)
    return out


# ---------------------------------------------------------------- patterns
_FORM_PREFIX = r"(?:tab(?:let)?s?|cap(?:sule)?s?|inj(?:ection)?|syp|syrup|oint(?:ment)?|drops?)\.?"
_FREQ = (r"(?:OD|BD|BID|TDS|TID|QID|HS|SOS|PRN|once (?:a )?daily|twice (?:a )?daily|thrice (?:a )?daily|"
         r"three times (?:a )?day|two times (?:a )?day|daily|at night|in the morning|every \d+ hours?|"
         r"\d-\d-\d(?:-\d)?|weekly|once weekly)")
_DOSE = r"\d+(?:\.\d+)?\s*(?:mg|mcg|µg|g|ml|iu|units?)(?:/\d+(?:\.\d+)?\s*(?:mg|ml))?"
MED_RE = re.compile(
    rf"^\s*(?:(?P<prefix>{_FORM_PREFIX})\s+)?(?P<name>[A-Za-z][A-Za-z\-]{{2,}}(?:\s[A-Za-z][A-Za-z\-]{{2,}})?)\s+"
    rf"(?P<dose>{_DOSE})\b(?P<rest>.*)$", re.I)
FREQ_RE = re.compile(rf"\b(?P<freq>{_FREQ})\b", re.I)
_NOT_MED_NAMES = re.compile(r"^(take|dose|advice|page|total|reference|normal|range|dr|doctor|height|weight)\b", re.I)

LAB_RE = re.compile(
    r"^\s*(?P<name>[A-Za-z][A-Za-z0-9 ()/%.+\-]{1,40}?)\s*[:\s]\s*(?P<op>[<>]=?)?\s*(?P<value>\d+(?:\.\d+)?)"
    r"\s*(?P<unit>[A-Za-z%µμ][A-Za-z0-9%µμ.^]*(?:/[A-Za-z0-9.^%µμ]+)*|\d*\^?\d*/[A-Za-z]+)?\s*(?P<rest>.*)$")
RANGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)")
RANGE_ONE_RE = re.compile(r"[<>]=?\s*\d+(?:\.\d+)?")
_DOSE_UNITS = {"mg", "mcg", "g", "ml", "iu", "units", "unit", "µg"}
_BAD_UNITS = {"years", "year", "yrs", "yr", "days", "day", "months", "month", "weeks", "week", "hours", "hrs",
              "times", "pages", "page", "of", "st", "nd", "rd", "th"}
_NOT_LAB_NAMES = re.compile(
    r"^(page|date|phone|tel|mobile|age|id|mrn|uhid|ref|sample|patient|doctor|dr|room|bed|no|sr|registration|"
    r"bp|blood pressure|pulse|hr|heart rate|spo2|temp|temperature|weight|height|bmi|dob|visit|lab no|report no)\b", re.I)

DX_RE = re.compile(r"^\s*(?:final |provisional |clinical |working )?(?P<lbl>diagnosis|dx|impression|assessment|conclusion)\s*[:\-]\s*(?P<txt>.+?)\s*$", re.I)
ALLERGY_RE = re.compile(r"^\s*(?:known )?(?P<lbl>allerg(?:y|ies))\s*[:\-]\s*(?P<txt>.+?)\s*$", re.I)
SYMPTOM_RE = re.compile(r"^\s*(?P<lbl>chief complaints?|complaints?|symptoms?|presenting complaints?)\s*[:\-]\s*(?P<txt>.+?)\s*$", re.I)
HISTORY_RE = re.compile(r"^\s*(?P<lbl>history|past history|h/o|known case of|k/c/o)\s*[:\-]?\s*(?P<txt>.+?)\s*$", re.I)
BP_RE = re.compile(r"^\s*(?:BP|blood pressure)\s*[:\-]?\s*(?P<s>\d{2,3})\s*/\s*(?P<d>\d{2,3})\s*(?P<unit>mmHg)?", re.I)
VITAL_RE = re.compile(r"^\s*(?P<name>pulse|heart rate|HR|SpO2|temp(?:erature)?)\s*[:\-]?\s*(?P<v>\d{2,3}(?:\.\d+)?)\s*(?P<unit>bpm|%|°?\s?[CF])?", re.I)


@dataclass
class Extracted:
    kind: str
    name: str
    value: str | None = None
    unit: str | None = None
    ref_range: str | None = None
    date: str | None = None
    exact_text: str = ""
    extra: dict[str, str] = field(default_factory=dict)
    line_no: int = 0


def _flag_free(rest: str) -> str | None:
    m = RANGE_RE.search(rest)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m = RANGE_ONE_RE.search(rest)
    return m.group(0).replace(" ", "") if m else None


def parse_line(line: str, line_no: int = 0) -> Extracted | None:
    """One line -> at most one fact (code rules, no model)."""
    raw = line.strip()
    if not raw or len(raw) > 200:
        return None
    s = raw.replace("|", "  ").replace("\t", "  ")
    s = re.sub(r"\s{2,}", "  ", s)

    m = BP_RE.match(s)
    if m:
        return Extracted("vitals", "Blood pressure", f"{m.group('s')}/{m.group('d')}", m.group("unit") or "mmHg",
                         exact_text=raw, line_no=line_no)
    m = VITAL_RE.match(s)
    if m:
        nm = {"hr": "Heart rate", "pulse": "Pulse", "heart rate": "Heart rate", "spo2": "SpO2"}.get(
            m.group("name").lower(), "Temperature")
        return Extracted("vitals", nm, m.group("v"), (m.group("unit") or "").strip() or None, exact_text=raw,
                         line_no=line_no)
    m = DX_RE.match(s)
    if m:
        # a single diagnosis line may list several; keep the whole line as the quote for each
        return Extracted("diagnosis", m.group("txt").strip().rstrip("."), exact_text=raw, line_no=line_no)
    m = ALLERGY_RE.match(s)
    if m:
        return Extracted("allergy", m.group("txt").strip().rstrip("."), exact_text=raw, line_no=line_no)
    m = SYMPTOM_RE.match(s)
    if m:
        return Extracted("symptom", m.group("txt").strip().rstrip("."), exact_text=raw, line_no=line_no)
    m = HISTORY_RE.match(s)
    if m and len(m.group("txt")) > 2:
        return Extracted("history", m.group("txt").strip().rstrip("."), exact_text=raw, line_no=line_no)

    m = MED_RE.match(s)
    if m and not _NOT_MED_NAMES.match(m.group("name")):
        fm = FREQ_RE.search(m.group("rest"))
        if m.group("prefix") or fm:
            dates = find_dates(raw)
            extra = {"dose": m.group("dose").strip()}
            if fm:
                extra["frequency"] = fm.group("freq")
            return Extracted("medicine", m.group("name").strip(), m.group("dose").strip(), None, None,
                             dates[0] if dates else None, raw, extra, line_no)

    m = LAB_RE.match(s)
    if m:
        name = m.group("name").strip().rstrip(":-").strip()
        unit = (m.group("unit") or "").strip()
        rest = m.group("rest") or ""
        if (_NOT_LAB_NAMES.match(name) or len(name.split()) > 5 or unit.lower() in _BAD_UNITS
                or _DATE_ISO.search(name) or re.search(r"\d{1,2}[/-]\d{1,2}", name)):
            return None
        spans = [mm.span() for rx in (_DATE_ISO, _DATE_DMY, _DATE_TXT) for mm in rx.finditer(s)]
        if any(a <= m.start("value") < b for a, b in spans):
            return None
        rng = _flag_free(rest)
        if unit.lower() in _DOSE_UNITS and not rng:
            return None
        if not unit and not rng:
            return None
        if re.match(r"^(ref|reference|normal|range|date|time)\b", name, re.I):
            return None
        val = (m.group("op") or "") + m.group("value")
        dates = find_dates(raw)
        return Extracted("lab_value", name, val, unit or None, rng, dates[0] if dates else None, raw,
                         line_no=line_no)
    return None


def extract_page(text: str) -> tuple[list[Extracted], str | None, list[dict]]:
    """Return (facts, page_date, injection_flags). Lines flagged as instruction-like never become facts."""
    flags = injection.scan_text(text)
    bad = {f["line_no"] for f in flags}
    facts: list[Extracted] = []
    page_date: str | None = None
    current: str | None = None
    for i, line in enumerate(text.splitlines(), start=1):
        original = line
        if i in bad:
            # flag, but never drop: only the instruction span is removed, the data in the line is still read
            line = injection.strip_instructions(line)
        ds = find_dates(line)
        if ds and _DATE_LABEL.search(line):
            current = ds[0]
            page_date = page_date or ds[0]
        ex = parse_line(line, i)
        if ex is None:
            continue
        ex.exact_text = original.strip()       # the quote must be the real page text
        if ex.date is None:
            ex.date = current
        facts.append(ex)
    if page_date is None:
        for line in text.splitlines():
            ds = find_dates(line)
            if ds:
                page_date = ds[0]
                break
    return facts, page_date, flags
