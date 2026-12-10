"""Reading lab results straight from a document's text layer (or OCR text): the first of the two independent readings.

One result per line, in the layouts Indian laboratories print: "Hb 13.2 g/dL (13.0-17.0)", "Hemoglobin | 13.2 | g/dL |
13.0 - 17.0", "Platelet Count   1.42   L   lakh/cumm   1.5-4.0", "CRP 18.4 mg/L  Ref: <6", "NS1 Antigen: NEGATIVE" and
"Dengue NS1 Index 0.32 (Cut-off <0.9) NEGATIVE". Lab comments are notes, not tests. Kit quality lines ("Internal
control line: Valid") are hidden. Pure code: nothing is guessed, and a line that is not clearly a result is skipped."""

import re
from dataclasses import dataclass, field

from app.casemodel import labs, registries

_NUM = r"\d[\d,]*(?:\.\d+)?"
# header and identity lines: never results
_NOT_A_TEST = re.compile(
    r"\b(patient|name|age|sex|gender|date|sample|collected|reported|registered|referred|ref\.? by|phone|mobile|"
    r"address|lab no|sr\.? no|barcode|accession|bill|invoice|doctor|dr\.|pin|page|clinical|history|report|"
    r"specimen|received|printed|authori[sz]ed|email|website|nabl|license|reg\.? no|cin|uhid|visit|time|"
    r"collection|contact|customer|client|synthetic|fictional|fixture|prescription|medicine|follow-?up)\b",
    re.I,
)
_HEADER = re.compile(
    r"\b(?:test name|investigation|parameter|test)\b.*\b(?:result|value|unit|reference)\b", re.I
)
_KIT_CONTROL = re.compile(
    r"internal control|control line|quality control|\bqc\b|kit control|test validity|validity|\bc line\b|"
    r"control band|procedural control|invalid test",
    re.I,
)
_NOTE_START = re.compile(
    r"^\s*(?:note|notes|comment|comments|remarks?|interpretation|advice|method|disclaimer|kindly|please|"
    r"\*+|#|\(|test done|results? (?:are|may)|this (?:test|report))\b",
    re.I,
)
_SENTENCE_WORDS = re.compile(
    r"\b(suggests?|indicates?|may|should|could|is|are|was|were|above|below|consult|advised|correlate|"
    r"depends?|useful|cannot|can|will|please|kindly)\b",
    re.I,
)
_FLAG = re.compile(r"^(?:H|L|HH|LL|High|Low|\*|↑|↓|Abnormal|Critical)(?=\s|$)")
_UNIT = re.compile(
    r"^(?:%|/[A-Za-zµ]+(?:\.[A-Za-z]+)?|(?:x\s?)?10\^?\d+/[A-Za-zµμ0-9.]+|[A-Za-zµμ][A-Za-zµμ0-9.^*]*(?:/[A-Za-zµμ0-9.^*]+)+|"
    r"fL|fl|pg|sec|secs|seconds|mg|g|ml|meq|iu|ratio|index|titre|titer|lakhs?|lacs?|"
    r"bpm|mm\s?hg|kg|cm|°\s?[CF]|deg(?:rees?)?\s?[CF]|[CF])(?=\s|$|\))",
    re.I,
)
_INTERP = re.compile(
    r"\b(non[- ]?reactive|reactive|not detected|detected|negative|positive|absent|present|not seen|nil|"
    r"normal|abnormal|borderline|equivocal|indeterminate)\b",
    re.I,
)
_NEG_WORDS = re.compile(
    r"^(?:negative|non[- ]?reactive|not detected|absent|not seen|nil|normal|no growth)$", re.I
)
_POS_WORDS = re.compile(r"^(?:positive|reactive|detected|present|seen|trace|[1-4]\+)$", re.I)
_QUAL = re.compile(
    r"^\s*(?:\d+[.)]\s+)?(?P<label>[A-Za-z][A-Za-z0-9 ()/.,%&'+\-]{1,60}?)\s*[:|]\s*"
    r"(?P<word>non[- ]?reactive|reactive|not detected|detected|negative|positive|absent|present|not seen|"
    r"seen|nil|trace|[1-4]\+)\b(?P<tail>.*)$",
    re.I,
)
_QUAL_COLUMNS = re.compile(
    r"^\s*(?:\d+[.)]\s+)?(?P<label>(?:\d{1,3}-)?[A-Za-z][A-Za-z0-9 ()/.,%&'+\-]{1,60}?)\s{2,}"
    r"(?P<word>non[- ]?reactive|reactive|not detected|detected|negative|positive|absent|present|not seen|"
    r"seen|nil|trace|[1-4]\+|\+{1,4})(?=\s|$|[*,;])(?P<tail>.*)$",
    re.I,
)
# OCR confusions glued to a number ("145O", "1O5", "12l"): the value is not trustworthy and must not be read
_GARBLED_TAIL = re.compile(r"^[OoIl](?=\s|$|\d)")
_TITRE = re.compile(
    r"^\s*(?P<label>[A-Za-z][A-Za-z0-9 ()/.,%&'+\-]{1,40}?)\s*[:|]?\s+(?P<v>\d{1,2}\s?:\s?\d{1,4})\b"
)
_ROW = re.compile(
    rf"^\s*(?:\d+[.)]\s+)?(?P<label>(?:\d{{1,3}}-)?[A-Za-z][A-Za-z0-9 ()/.,%&'+\-]*?)\s*(?:[:|]|\s)\s*"
    rf"(?P<lt>[<>]=?)?\s*(?P<val>{_NUM})(?![\d/:\-]\d)(?P<rest>.*)$"
)
_AFTER_LABEL = re.compile(rf"^\s*(?:[:|]\s*)?(?P<lt>[<>]=?)?\s*(?P<val>{_NUM})(?![\d/:\-]\d)(?P<rest>.*)$")
_DATE_TAIL = re.compile(r"^\s*(?:/\d|-\d{2}|\.\d{2}\.\d)")


@dataclass
class Parsed:
    label: str
    value: str  # exactly as printed ("11,800", "NEGATIVE", "1:80")
    value_num: float | None
    unit: str | None
    ref_text: str | None
    ref_low: float | None  # in the unit of the value
    ref_high: float | None
    flag: str | None  # H / L as printed
    interpretation: str | None  # negative | positive | None (the lab's own word)
    quote: str
    line_no: int
    qualitative: bool = False


@dataclass
class LabRead:
    results: list[Parsed] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # lab comments: shown as notes, never counted as tests
    hidden: list[str] = field(default_factory=list)  # kit quality checks: never shown, never counted


def _f(x: str) -> float:
    return float(x.replace(",", ""))


def _tidy(line: str) -> str:
    line = line.replace("\t", "  ").replace("│", "|").replace("μ", "µ")
    line = re.sub(r"\s*/\s*", "/", line)
    line = re.sub(
        r"(?<=\s)(H|L|HH|LL)/(?=[A-Za-z\u00b5])", r"\1 /", line
    )  # "13,750 H /uL": a flag, then the unit
    line = re.sub(r"10\s*\^\s*", "10^", line)
    line = re.sub(r"(?<=\d)\s*[\u2013\u2014]\s*(?=\d)", "-", line)
    return re.sub(r"[ ]{2,}", "  ", line).strip()


def _wordy(label: str) -> bool:
    return len(label.split()) > 6 or bool(_SENTENCE_WORDS.search(label))


def _scale_range_to_unit(
    lo: float | None,
    hi: float | None,
    analyte: str | None,
    value: float,
    unit: str | None,
    range_unit: str | None,
) -> tuple[float | None, float | None]:
    """The printed range in the unit of the VALUE. A count range may be printed in another unit than the value
    ("11,800 cells/cumm" against "1.5-4.0 lakh", "2,071 cells/uL" against "1.0-3.0"): a unit written next to the range is
    used; without one the scale is the one that puts the range on the same magnitude as the reviewed usual range for
    that test, or, for a test we do not know, as the value itself."""
    value_ul = labs.per_ul(value, unit)
    if value_ul is None or (lo is None and hi is None):
        return lo, hi
    f_value = labs.per_ul(1.0, unit) or 1.0
    f_range = labs.per_ul(1.0, range_unit) if range_unit else None
    if f_range is None:
        top = (hi if hi is not None else lo) or 0.0
        mid = ((lo + hi) / 2) if (lo is not None and hi is not None) else top
        f_range = f_value
        usual = registries.usual_range(analyte) if analyte else None
        if usual and usual[1] and top:
            for guess in (f_value, 1.0, 1e3, 1e5, 1e6):
                if usual[1] / 12 <= top * guess <= usual[1] * 12:
                    f_range = guess
                    break
        elif mid > 0 and value_ul > 0:
            import math

            best = min((1.0, 1e3, 1e5, 1e6), key=lambda g: abs(math.log10(mid * g / value_ul)))
            if abs(math.log10(mid * best / value_ul)) < abs(math.log10(mid * f_value / value_ul)) - 0.5:
                f_range = best
    k = f_range / f_value
    return (round(lo * k, 6) if lo is not None else None, round(hi * k, 6) if hi is not None else None)


def _parse_rest(
    rest: str, label: str, value: float, unit_hint: str | None
) -> tuple[str | None, str | None, str | None, float | None, float | None, str | None, str | None]:
    """(unit, flag, ref_text, low, high, interpretation, raw rest) from what follows the value."""
    s = rest.strip()
    flag = None
    unit = None
    m = _FLAG.match(s)
    if m:
        flag, s = m.group(0), s[m.end() :].strip()
    s = s.lstrip("|:").strip()
    mu = _UNIT.match(s)
    if mu:
        unit, s = mu.group(0), s[mu.end() :].strip()
    m = _FLAG.match(s)
    if m and flag is None:
        flag, s = m.group(0), s[m.end() :].strip()
    interp = None
    # the lab's own word ("NEGATIVE"), not the words of a range label ("Normal Range")
    words = re.sub(r"(?i)\b(?:normal|abnormal|reference|biological)\b\s*(?:range|values?|interval)?", " ", s)
    mi = _INTERP.search(words)
    if mi and mi.group(1).lower() not in ("normal", "abnormal", "borderline", "equivocal", "indeterminate"):
        interp = mi.group(1).lower()
    # reference range: after "ref", "range", "interval", "normal", "cut-off" or in brackets
    seg = re.sub(
        r"(?i)biological reference interval|reference range|ref\.? ?range|ref\.?|normal range|"
        r"normal values?|cut[- ]?off|range|interval|expected",
        " ",
        s,
    )
    rng = labs.parse_range(seg, value)
    ref_text = rng.text if rng else None
    lo = rng.low if rng else None
    hi = rng.high if rng else None
    range_unit = None
    if rng:
        tail = seg[seg.find(rng.text) + len(rng.text) :].strip(" )|]") if rng.text in seg else ""
        tm = _UNIT.match(tail)
        range_unit = tm.group(0) if tm else None
        if range_unit and re.fullmatch(r"(?i)lakhs?|lacs?", range_unit):
            range_unit = f"{range_unit}/cumm"
    analyte = labs.analyte_of(label)
    key = registries.lab_analyte(label) or analyte
    lo, hi = _scale_range_to_unit(lo, hi, key if key else None, value, unit or unit_hint, range_unit)
    return unit, flag, ref_text, lo, hi, interp, s


_LABEL_ONLY = re.compile(r"^[A-Za-z][A-Za-z ()/.,%&'+\-]{2,60}$")
_VALUE_LEAD = re.compile(r"^\s*(?:[<>]=?\s*)?\d[\d,]*(?:\.\d+)?\b")
_PAREN_UNIT = re.compile(r"\s*\((?P<u>[^()]*(?:/|%)[^()]*)\)\s*$")


def _join_two_row_layout(lines: list[str]) -> list[str]:
    """Some reports print the test name on one line and its result on the next ("Haemoglobin" / "13.2 g/dL 13.0-17.0")."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        cur = lines[i].strip()
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if (
            _LABEL_ONLY.match(cur)
            and _VALUE_LEAD.match(nxt)
            and not _NOT_A_TEST.search(cur)
            and not _NOTE_START.match(cur)
            and len(cur.split()) <= 6
        ):
            out.append(f"{cur} {nxt}")
            i += 2
            continue
        out.append(lines[i])
        i += 1
    return out


_RANGE_WORDS = re.compile(
    r"(?i)biological reference interval|reference range|reference interval|ref\.? ?range|ref\.?|normal range|normal values?|"
    r"normal|range|interval|expected|bio\.? ?ref\.?"
)


def _is_range_only(line: str) -> bool:
    """A line that carries only a reference range ("(13.0 - 17.0)", "Ref: 4000-11000 /cumm")."""
    rng = labs.parse_range(line.replace("\u2013", "-"))
    if rng is None:
        return False
    rest = _RANGE_WORDS.sub(" ", line.replace(rng.text, " "))
    rest = re.sub(r"[\s()\[\]:;|\-]+", " ", rest).strip()
    return rest == "" or (_UNIT.match(rest) is not None and len(rest.split()) <= 2)


def _join_range_lines(lines: list[str]) -> list[str]:
    """Some reports print the range on the line after the result; it is joined to the result it belongs to."""
    out: list[str] = []
    for line in lines:
        prev = out[-1] if out else ""
        if (
            prev
            and _is_range_only(_tidy(line))
            and re.match(r"^\s*[A-Za-z]", prev)
            and re.search(r"\d", prev)
            and labs.parse_range(prev.split(":", 1)[-1]) is None
        ):
            out[-1] = f"{prev} {line.strip()}"
            continue
        out.append(line)
    return out


def _range_elsewhere(
    text: str, label: str, value: float, unit: str | None, skip: str
) -> tuple[str, float | None, float | None] | None:
    """The range the report prints for this test somewhere else (a footer table: "Hb 13.0-17.0 g/dL; WBC 4000-11000")."""
    key = registries.lab_analyte(label) or labs.analyte_of(label)
    if key is None:
        return None
    for line in text.splitlines():
        t = _tidy(line)
        if not t or t == skip:
            continue
        for seg in re.split(r"[;|]|\s{3,}", t):
            head = re.split(r"[\d<>]", seg, maxsplit=1)[0]
            head = _RANGE_WORDS.sub(" ", head).strip(" :-()")
            if not head or len(head.split()) > 5:
                continue
            if (registries.lab_analyte(head) or labs.analyte_of(head)) != key:
                continue
            rng = labs.parse_range(seg[len(head) :] if seg.startswith(head) else seg)
            if rng is None:
                continue
            tail = seg[seg.find(rng.text) + len(rng.text) :].strip(" )|]")
            tm = _UNIT.match(tail)
            ru = tm.group(0) if tm else None
            lo, hi = _scale_range_to_unit(rng.low, rng.high, key, value, unit, ru)
            return rng.text, lo, hi
    return None


_REF_TABLE = re.compile(
    r"^(?:biological\s+|normal\s+)?(?:reference|normal)\s+(?:ranges?|values?|intervals?)\s*(?:table)?\s*:?\s*$",
    re.I,
)
_RANGE_CONTINUES = re.compile(r"^\s*(?:-|\u2013|\u2014|to)\s*\d", re.I)


_SENTENCE_BREAK = re.compile(r"(?<=[%\w)])\.\s+(?=[A-Z][A-Za-z])")


def _split_sentences(lines: list[str]) -> list[str]:
    """A line that holds several results ("HbA1c 8.1 %. LDL 162 mg/dL (target below 100). Creatinine 1.0 mg/dL.") is
    read one result at a time, so one result never takes another's value or range. Only done when every piece
    carries a number."""
    out: list[str] = []
    for line in lines:
        parts = [p.strip().rstrip(".") for p in _SENTENCE_BREAK.split(line) if p.strip()]
        if len(parts) >= 2 and all(re.search(r"\d", p) for p in parts):
            out.extend(parts)
        else:
            out.append(line)
    return out


def parse_lab_text(text: str) -> LabRead:
    out = LabRead()
    page_text = text
    in_ref_table = (
        False  # the rows of a "Reference ranges" table at the end of a report are ranges, not results
    )
    for n, raw in enumerate(
        _join_range_lines(_split_sentences(_join_two_row_layout(text.splitlines()))), start=1
    ):
        line = _tidy(raw)
        if not line:
            in_ref_table = False
            continue
        if len(line) < 3:
            continue
        if _REF_TABLE.match(line):
            in_ref_table = True
            continue
        if in_ref_table:
            continue
        if _HEADER.search(line) and not re.search(r"\d", line):
            continue
        if _KIT_CONTROL.search(line):
            out.hidden.append(line)
            continue
        if _NOTE_START.match(line):
            out.notes.append(line)
            continue
        q = _QUAL.match(line)
        if q and not _NOT_A_TEST.search(q.group("label")) and not _wordy(q.group("label")):
            word = q.group("word")
            out.results.append(
                Parsed(
                    label=q.group("label").strip(" :-"),
                    value=word.upper() if word.isupper() else word,
                    value_num=None,
                    unit=None,
                    ref_text=None,
                    ref_low=None,
                    ref_high=None,
                    flag=None,
                    interpretation="negative" if _NEG_WORDS.match(word) else "positive",
                    quote=line,
                    line_no=n,
                    qualitative=True,
                )
            )
            continue
        qc = _QUAL_COLUMNS.match(line)
        if qc and not _NOT_A_TEST.search(qc.group("label")) and not _wordy(qc.group("label")):
            word = qc.group("word")
            out.results.append(
                Parsed(
                    label=qc.group("label").strip(" :-"),
                    value=word.upper() if word.isupper() else word,
                    value_num=None,
                    unit=None,
                    ref_text=None,
                    ref_low=None,
                    ref_high=None,
                    flag="*" if qc.group("tail").lstrip().startswith("*") else None,
                    interpretation="negative" if _NEG_WORDS.match(word) else "positive",
                    quote=line,
                    line_no=n,
                    qualitative=True,
                )
            )
            continue
        t = _TITRE.match(line)
        if (
            t
            and not _NOT_A_TEST.search(t.group("label"))
            and re.search(r"widal|titre|titer|\bto\b|\bth\b|\bao\b|\bbo\b", t.group("label"), re.I)
        ):
            out.results.append(
                Parsed(
                    t.group("label").strip(" :-"),
                    re.sub(r"\s", "", t.group("v")),
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    line,
                    n,
                    True,
                )
            )
            continue
        m = _ROW.match(line)
        if not m:
            if len(line.split()) >= 8 or _SENTENCE_WORDS.search(line):
                out.notes.append(line)
            continue
        label, val, lt, rest = m.group("label"), m.group("val"), m.group("lt"), m.group("rest")
        if label.count("(") > label.count(")"):
            # "eGFR (CKD-EPI 2021)  65": the number inside the brackets belongs to the test name, not the result
            close = line.find(")", m.start("val"))
            m2 = _AFTER_LABEL.match(line[close + 1 :]) if close != -1 else None
            if m2:
                label, val, lt, rest = line[: close + 1], m2.group("val"), m2.group("lt"), m2.group("rest")
            else:
                continue
        if _RANGE_CONTINUES.match(rest or ""):
            continue  # "Hb 13.0 - 17.0 g/dL": a range printed on its own, not a result
        label = re.sub(r"^\s*\d+[.)]\s+", "", label).strip(" :-|")
        label_unit = None
        pu = _PAREN_UNIT.search(label)
        if pu:  # "Haemoglobin (g/dL)": the bracket holds the unit, not an abbreviation
            label_unit, label = pu.group("u").strip(), label[: pu.start()].strip()
        if not label or _NOT_A_TEST.search(label) or _DATE_TAIL.match(rest):
            continue
        if _wordy(label):
            out.notes.append(line)
            continue
        plus = re.match(r"^\s*(\+{1,3})(?=\s|$|[*,;])", rest)
        if plus:
            # dipstick grade "1+", "2+": a qualitative result, never the number 1 or 2
            grade = val + plus.group(1)
            out.results.append(
                Parsed(
                    label=label,
                    value=grade,
                    value_num=None,
                    unit=None,
                    ref_text=None,
                    ref_low=None,
                    ref_high=None,
                    flag=None,
                    interpretation="positive",
                    quote=line,
                    line_no=n,
                    qualitative=True,
                )
            )
            continue
        if _GARBLED_TAIL.match(rest):
            # "145O": a scan/OCR error glued to the number. Reading it as 145 would state a wrong value as fact.
            token = (lt or "") + val + rest.split()[0] if rest.split() else val
            out.notes.append(
                f"Unclear value for {label}: printed as '{token}'. Please check the original report."
            )
            continue
        value = _f(val)
        unit, flag, ref_text, lo, hi, interp, _s = _parse_rest(rest, label, value, label_unit)
        unit = unit or label_unit
        if (
            unit is None
            and ref_text is None
            and interp is None
            and flag is None
            and not re.search(r"[A-Za-z]", label)
        ):
            continue
        shown = (lt or "") + val
        if ref_text is None and interp is None:
            found = _range_elsewhere(page_text, label, value, unit or label_unit, line)
            if found:
                ref_text, lo, hi = found
        out.results.append(
            Parsed(
                label=label,
                value=shown,
                value_num=value,
                unit=unit,
                ref_text=ref_text,
                ref_low=lo,
                ref_high=hi,
                flag=flag,
                interpretation=(
                    "negative"
                    if _NEG_WORDS.match(interp or "")
                    else "positive"
                    if _POS_WORDS.match(interp or "")
                    else interp
                ),
                quote=line,
                line_no=n,
            )
        )
    return out


def _label_key(label: str) -> str:
    return re.sub(r"[^a-z0-9]", "", label.lower())


def missing_lab_rows(pages: list[tuple[int, str]], known_labels: list[str]) -> list[tuple[int, Parsed]]:
    """Result rows the text reader finds on a page (a value with a printed reference range) for which the model
    returned no fact: (page, row). A row whose test name is already covered is never repeated."""
    known = [k for k in (_label_key(x) for x in known_labels) if k]
    out: list[tuple[int, Parsed]] = []
    for page, text in pages:
        for row in parse_lab_text(text).results:
            if row.qualitative or row.value_num is None or not row.ref_text:
                continue  # only a result with a PRINTED range: that is what can be read as outside it
            key = _label_key(row.label)
            if not key or any(key == k or key.startswith(k) or k.startswith(key) for k in known):
                continue
            known.append(key)
            out.append((page, row))
    return out
