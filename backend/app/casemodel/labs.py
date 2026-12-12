"""Lab values, ranges and units as fixed rules (Indian formats included). Pure code, unit-tested.

* A printed range belongs to ONE analyte: the text from its own name up to the next analyte's name on the line, so
  MCH is never read with MCV's or MCHC's range.
* Blood counts are compared in one unit (per microlitre): lakh/uL, lakh/cumm (x10^5/uL), thousand/uL, cells/cumm,
  /cmm, /uL and x10^9/L all mean the same thing, and none of them is an "unexpected unit".
* A value inside the laboratory's own printed range is never called impossible or unexpected.
"""

import re
from dataclasses import dataclass

# ── analytes ────────────────────────────────────────────────────────────────────────────────────────────
# Checked in this order: the longer name first, so "MCHC" is never taken for "MCH".
_ANALYTES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("mchc", re.compile(r"\bmchc\b|mean corpuscular h(?:a)?emoglobin conc", re.I)),
    ("mch", re.compile(r"\bmch\b|mean corpuscular h(?:a)?emoglobin(?! conc)", re.I)),
    ("mcv", re.compile(r"\bmcv\b|mean corpuscular volume", re.I)),
    ("hematocrit", re.compile(r"h(?:a)?ematocrit|\bpcv\b|\bhct\b|packed cell volume", re.I)),
    ("hemoglobin", re.compile(r"h(?:a)?emoglobin(?! a1c)|\bhb\b|\bhgb\b", re.I)),
    ("hba1c", re.compile(r"hba1c|glycated|glycosylated", re.I)),
    (
        "wbc",
        re.compile(
            r"leuc?ocyte count|leuk?ocyte count|\btlc\b|\bwbc\b|white blood cell|total (?:wbc|leuc?ocyte)",
            re.I,
        ),
    ),
    ("platelet", re.compile(r"platelet|\bplt\b|\bplatelets\b", re.I)),
    ("rbc", re.compile(r"\brbc\b|red blood cell|erythrocyte count|total rbc", re.I)),
    ("crp", re.compile(r"c-?\s?reactive protein|\bcrp\b|hs-?crp", re.I)),
    ("esr", re.compile(r"\besr\b|erythrocyte sedimentation", re.I)),
    ("glucose", re.compile(r"glucose|blood sugar|\bfbs\b|\brbs\b|\bppbs\b", re.I)),
    ("creatinine", re.compile(r"creatinine", re.I)),
    ("urea", re.compile(r"\burea\b|\bbun\b", re.I)),
    ("sodium", re.compile(r"sodium|\bna\b", re.I)),
    ("potassium", re.compile(r"potassium|\bk\+?\b", re.I)),
    ("tsh", re.compile(r"\btsh\b|thyroid stimulating", re.I)),
)


def analyte_of(name: str) -> str | None:
    for key, pattern in _ANALYTES:
        if pattern.search(name):
            return key
    return None


# ── units ───────────────────────────────────────────────────────────────────────────────────────────────
_COUNT_ANALYTES = frozenset({"wbc", "platelet", "rbc"})
# multiplier to "per microlitre" (1 cumm = 1 cmm = 1 uL)
_PER_UL: tuple[tuple[re.Pattern[str], float], ...] = (
    (re.compile(r"^(?:lakhs?|lacs?)/(?:u?l|µl|μl|cumm|cu\.?\s?mm|cmm|mm3|mm\^3)$"), 1e5),
    (re.compile(r"^(?:x|\*)?10(?:\^|\*\*)?5/(?:u?l|µl|μl|cumm|cmm|mm3)$"), 1e5),
    (re.compile(r"^(?:thousands?|thou|k)/(?:u?l|µl|μl|cumm|cmm|mm3)$"), 1e3),
    (re.compile(r"^(?:x|\*)?10(?:\^|\*\*)?3/(?:u?l|µl|μl|cumm|cmm|mm3)$"), 1e3),
    (re.compile(r"^(?:x|\*)?10(?:\^|\*\*)?9/l$"), 1e3),
    (re.compile(r"^(?:x|\*)?10(?:\^|\*\*)?12/l$"), 1e6),
    (re.compile(r"^(?:x|\*)?10(?:\^|\*\*)?6/(?:u?l|µl|μl|cumm|cmm|mm3)$"), 1e6),
    (re.compile(r"^(?:cells?|counts?)?/(?:u?l|µl|μl|cumm|cu\.?\s?mm|cmm|mm3|mm\^3)$"), 1.0),
    (re.compile(r"^(?:cells?|counts?)/(?:u?l|µl|μl|cumm|cu\.?\s?mm|cmm|mm3|mm\^3)$"), 1.0),
    (re.compile(r"^(?:millions?|mill?)/(?:u?l|µl|μl|cumm|cmm|mm3)$"), 1e6),
)


def clean_unit(unit: str | None) -> str:
    return re.sub(r"\s+", "", (unit or "").lower().replace("μ", "µ").replace("per", "/")).strip(".")


def per_ul(value: float, unit: str | None) -> float | None:
    """A blood-count value as a number per microlitre, or None when the unit is not a count unit."""
    u = clean_unit(unit)
    for pattern, factor in _PER_UL:
        if pattern.match(u):
            return value * factor
    return None


# Plausible limits per analyte in a stated unit family: (min, max, accepted units). Counts are in per-uL.
_LIMITS: dict[str, tuple[float, float, tuple[str, ...]]] = {
    "hemoglobin": (2, 25, ("g/dl", "gm/dl", "g%", "gm%", "g/l")),
    "hematocrit": (5, 70, ("%", "l/l", "ratio")),
    "mcv": (30, 160, ("fl", "µm3", "um3", "cu.µm", "fl.")),
    "mch": (8, 60, ("pg", "pg.", "µµg", "uug")),
    "mchc": (15, 45, ("g/dl", "gm/dl", "g/l", "%")),
    "hba1c": (2, 20, ("%", "mmol/mol")),
    "glucose": (10, 2000, ("mg/dl", "mmol/l", "mg%", "mgs%")),
    "creatinine": (0.1, 30, ("mg/dl", "mg%", "umol/l", "µmol/l")),
    "urea": (1, 500, ("mg/dl", "mmol/l", "mg%")),
    "sodium": (80, 200, ("mmol/l", "meq/l")),
    "potassium": (1, 12, ("mmol/l", "meq/l")),
    "tsh": (0.001, 500, ("miu/l", "uiu/ml", "µiu/ml", "miu/ml")),
    "crp": (0, 1000, ("mg/l", "mg/dl", "mg/l.", "mg%")),
    "esr": (0, 200, ("mm/hr", "mm/h", "mm/1sthour", "mm/1sthr", "mm")),
}
_COUNT_LIMITS: dict[str, tuple[float, float]] = {  # per microlitre
    "wbc": (100, 500_000),
    "platelet": (1_000, 3_000_000),
    "rbc": (500_000, 12_000_000),
}


# ── ranges ──────────────────────────────────────────────────────────────────────────────────────────────
_NUM = r"\d[\d,]*(?:\.\d+)?"
_RANGE_LO_HI = re.compile(rf"(?P<lo>{_NUM})\s*(?:-|\u2013|\u2014|to)\s*(?P<hi>{_NUM})", re.I)
_RANGE_LT = re.compile(rf"(?:<|<=|upto|up to|less than|below|not more than)\s*(?P<hi>{_NUM})", re.I)
_RANGE_GT = re.compile(rf"(?:>|>=|more than|above|not less than)\s*(?P<lo>{_NUM})", re.I)


def _f(x: str) -> float:
    return float(x.replace(",", ""))


@dataclass(frozen=True)
class PrintedRange:
    text: str
    low: float | None
    high: float | None


def parse_range(segment: str, value: float | None = None) -> PrintedRange | None:
    """The first reference range in a piece of text: "27-32", "27.0 to 32.0", "(<6)", "up to 6", "> 13"."""
    for m in _RANGE_LO_HI.finditer(segment):
        lo, hi = _f(m.group("lo")), _f(m.group("hi"))
        if lo < hi and not (value is not None and lo == value and hi == value):
            return PrintedRange(m.group(0).strip(), lo, hi)
    m2 = _RANGE_LT.search(segment)
    if m2:
        return PrintedRange(m2.group(0).strip(), None, _f(m2.group("hi")))
    m3 = _RANGE_GT.search(segment)
    if m3:
        return PrintedRange(m3.group(0).strip(), _f(m3.group("lo")), None)
    return None


def own_segment(line: str, label: str, other_labels: list[str]) -> str:
    """The part of a result line that belongs to `label`: from its own name to the next other analyte's name."""
    pat = re.compile(rf"(?<![A-Za-z]){re.escape(label.strip())}(?![A-Za-z])", re.I)
    m = pat.search(line)
    start = m.start() if m else 0
    end = len(line)
    for other in other_labels:
        if other.strip().lower() == label.strip().lower():
            continue
        for om in re.finditer(rf"(?<![A-Za-z]){re.escape(other.strip())}(?![A-Za-z])", line, re.I):
            if om.start() > start + len(label) and om.start() < end:
                end = om.start()
                break
    return line[start:end]


def printed_range(
    page_text: str, quote: str, label: str, value: float | None, other_labels: list[str]
) -> PrintedRange | None:
    """The laboratory's printed range for ONE result: found on the line that holds it, within its own segment."""
    line = next((ln for ln in page_text.splitlines() if quote[:25] and quote[:25] in ln), None)
    if line is None:
        line = next((ln for ln in page_text.splitlines() if quote and quote in ln), None)
    if line is None:
        return None
    seg = own_segment(line, label, other_labels) if label else line
    # the value and its unit come first; the range is what follows them
    after = seg
    if value is not None:
        vm = re.search(rf"{re.escape(f'{value:g}')}|{_NUM}", seg)
        after = seg[vm.end() :] if vm else seg
    return parse_range(after, value) or parse_range(seg, value)


def status(value: float | None, rng: PrintedRange | None) -> str:
    if value is None or rng is None or (rng.low is None and rng.high is None):
        return "no_range"
    if rng.low is not None and value < rng.low:
        return "low"
    if rng.high is not None and value > rng.high:
        return "high"
    return "normal"


# ── "cannot be right as printed" ───────────────────────────────────────────────────────────────────────
_TO_TABLE_UNIT = {("glucose", "mmol/l"): 18.0}


def implausible(name: str, value: float | None, unit: str | None, inside_printed_range: bool) -> str | None:
    """None, or why the value cannot be right as printed: "value" (outside what a person can have) or "unit".
    A value inside the laboratory's own printed range is NEVER implausible, and a unit that cannot be judged
    (not in our table) is never called unexpected."""
    key = analyte_of(name)
    if value is None or key is None or inside_printed_range:
        return None
    if key in _COUNT_ANALYTES:
        per = per_ul(value, unit)
        if per is None:
            return None  # a count unit we do not know: not judged
        lo, hi = _COUNT_LIMITS[key]
        return None if lo <= per <= hi else "value"
    limits = _LIMITS.get(key)
    if limits is None:
        return None
    lo, hi, units = limits
    u = clean_unit(unit)
    if (key, u) in _TO_TABLE_UNIT:  # the limits are kept in one unit: 7.0 mmol/L glucose is 126 mg/dL
        value = value * _TO_TABLE_UNIT[(key, u)]
    if u and u not in {x.replace(" ", "") for x in units}:
        # A unit outside the table (7.0 mmol/L for a limit kept in mg/dL): the limits do not apply, so the value is
        # never called impossible; a value that fits the table's scale is only flagged as an unexpected unit.
        return "unit" if lo <= value <= hi else None
    return None if lo <= value <= hi else "value"


def display_name(name: str) -> str:
    """ "Total Leucocyte Count (TLC)" -> "TLC", "C-Reactive Protein (CRP)" -> "CRP"; other names stay as printed."""
    n = name.strip()
    if n.endswith(")") and "(" in n:
        inner = n[n.rindex("(") + 1 : -1].strip()
        if 2 <= len(inner) <= 8 and inner.replace("-", "").isalnum():
            return inner
    return n
