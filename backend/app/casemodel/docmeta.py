"""Deterministic reading of what a document says about ITSELF: its date, whose it is, which views, which side, whether it
looks like a sample. Regular expressions over the page text; nothing is guessed (a value the text does not state stays
None), and every result keeps the quote it came from."""

import re
from dataclasses import dataclass, field

from app.docintel.dates import parse_date

_MONTH = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
    r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
)
_DATE = re.compile(
    rf"\b(\d{{1,2}}[\s\-/.]+{_MONTH}\.?[\s\-/.,]+\d{{4}}|{_MONTH}\.?\s+\d{{1,2}},?\s+\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}}|"
    rf"\d{{1,2}}/\d{{1,2}}/\d{{4}})\b",
    re.I,
)
_DATE_LABELLED = re.compile(
    r"(?P<label>encounter date|date of (?:encounter|report|study|examination|exam|collection|visit)|"
    r"report(?:ed)? date|study date|collection date|exam date|date of imaging|imaging date|date|dated|"
    r"investigation date|radiograph date)\s*[:\-]?\s*(?P<d>[^\n;|]{6,30})",
    re.I,
)
_ESTIMATED = re.compile(r"estimated date\s*[:\-]?\s*(?P<d>[^\n);]{6,24})", re.I)
_NAME = re.compile(
    r"(?:patient(?:'s)?\s*name|name of patient|patient|name)\s*[:\-]\s*(?P<n>[^\n,;|]{1,60})", re.I
)
# The end of a name on a header line: a bracketed tag, a wide gap, or the next field ("Age/Sex:", "UHID", ...).
_NAME_END = re.compile(
    r"\s*\(|\s{2,}|\t|\s+(?:age|sex|gender|dob|d\.o\.b|uhid|mrn|id|ref|sample|date)\b", re.I
)
# Words that follow "Patient:" in a synthetic or descriptive line and are not a person's name.
_NOT_A_NAME = re.compile(
    r"\b(fictional|synthetic|male|female|man|woman|boy|girl|years?|yrs?|sample|unknown|anonymi[sz]ed|n/?a|not stated|unreadable|not readable|illegible)\b",
    re.I,
)
_CLINICIAN = re.compile(r"\b(?:Dr\.?|Doctor)[ ]+(?P<n>[A-Z][A-Za-z.']*(?:[ ]+[A-Z][A-Za-z.']*){0,2})")
_SIGNED = re.compile(
    r"\b(signed|signature|e-?signed|stamp|seal|reg(?:istration)?\.?\s*(?:no|number|#)|mci|nmc|licen[cs]e\s*no|"
    r"consultant|radiologist|pathologist)\b",
    re.I,
)
_SYNTHETIC = re.compile(
    r"\b(synthetic(?:\s+(?:test\s+)?(?:fixture|report|sample|data|case))?|fictional(?:\s+(?:training\s+)?(?:sample|case|scenario))?|"
    r"sample\s+(?:report|document|only)|specimen\s+report|not\s+a\s+real\s+medical\s+record|not\s+for\s+(?:clinical|"
    r"diagnostic|medical)\s+use|for\s+(?:software\s+)?testing\s+only|training\s+sample|demo\s+(?:only|data))\b",
    re.I,
)
_VIEW_TOKENS = [
    ("AP/PA", re.compile(r"\bap\s*/\s*pa\b|\bap\b|\bpa\b|\banteroposterior\b|\bposteroanterior\b", re.I)),
    ("oblique", re.compile(r"\boblique\b", re.I)),
    ("lateral", re.compile(r"\blateral\b", re.I)),
    ("axial", re.compile(r"\baxial\b", re.I)),
    ("coronal", re.compile(r"\bcoronal\b", re.I)),
    ("sagittal", re.compile(r"\bsagittal\b", re.I)),
]
_COUNT_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_VIEWS_COUNT = re.compile(
    r"\b(?P<n>\d|one|two|three|four|five|six)\s+(?:x-?ray\s+|radiographic\s+|standard\s+)?views?\b", re.I
)
_MODALITIES = (
    ("X-ray", re.compile(r"x-?ray|radiograph", re.I)),
    ("MRI", re.compile(r"\bmri\b|magnetic resonance", re.I)),
    ("CT", re.compile(r"\bct\b|computed tomography", re.I)),
    ("ultrasound", re.compile(r"ultrasound|sonograph|\busg\b", re.I)),
    ("ECG", re.compile(r"\becg\b|\bekg\b|electrocardiogra", re.I)),
)
_SIDE = re.compile(r"\b(right|left)\b", re.I)
_BODY_PART = re.compile(
    r"\b(?:(?P<side>right|left)\s+)?(?:(?P<digit>index|middle|ring|little|thumb)\s+)?"
    r"(?P<part>finger|thumb|hand|wrist|forearm|elbow|arm|shoulder|hip|thigh|knee|leg|ankle|foot|toe|rib|chest|"
    r"spine|neck|skull|head|jaw|clavicle)\b",
    re.I,
)


@dataclass
class DocMeta:
    doc_date: str | None = None
    doc_date_text: str | None = None
    doc_date_quote: str | None = None
    all_dates: list[tuple[str, str]] = field(default_factory=list)  # (iso, text)
    patient_name: str | None = None
    patient_name_quote: str | None = None
    patient_age: float | None = None  # age in years printed in the header
    patient_sex: str | None = None  # "male" | "female" printed in the header
    clinician: str | None = None
    views: list[str] = field(default_factory=list)
    views_count: int | None = None
    views_quote: str | None = None
    modality: str | None = None
    laterality: list[str] = field(default_factory=list)
    synthetic_quotes: list[str] = field(default_factory=list)
    has_signature_or_stamp: bool = False
    estimated_dates: list[tuple[str, str]] = field(default_factory=list)


def _norm_date_text(raw: str) -> str:
    """ "14-Sep-2026" and "14.Sep.2026" become "14 Sep 2026"; numeric forms are left for parse_date to judge."""
    return " ".join(re.findall(r"\d+|[A-Za-z]+", raw)) if re.search(r"[A-Za-z]", raw) else raw.strip()


def find_dates(text: str) -> list[tuple[str, str]]:
    """Every readable date in the text as (iso day, as written). Ambiguous numeric dates are not guessed."""
    out: list[tuple[str, str]] = []
    for m in _DATE.finditer(text):
        raw = m.group(1)
        d = parse_date(_norm_date_text(raw))
        if d.start and d.precision == "day":
            out.append((d.start, raw.strip()))
    return out


def first_labelled_date(text: str) -> tuple[str, str, str] | None:
    for m in _DATE_LABELLED.finditer(text):
        for iso, raw in find_dates(m.group("d")):
            return iso, raw, m.group(0).strip()
    return None


def read(text: str) -> DocMeta:
    """What the text says about itself. `text` is the whole document (or image transcription)."""
    meta = DocMeta()
    meta.all_dates = find_dates(text)
    labelled = first_labelled_date(text)
    if labelled:
        meta.doc_date, meta.doc_date_text, meta.doc_date_quote = labelled
    elif meta.all_dates:
        meta.doc_date, meta.doc_date_text = max(meta.all_dates)
        meta.doc_date_quote = meta.doc_date_text
    for m in _ESTIMATED.finditer(text):
        meta.estimated_dates += find_dates(m.group("d"))
    for m in _NAME.finditer(text):
        name = _NAME_END.split(m.group("n"), maxsplit=1)[0].strip(" .")
        if name and not _NOT_A_NAME.search(name) and len(name) <= 40:
            meta.patient_name, meta.patient_name_quote = name, m.group(0).strip()
            break
    meta.patient_age, meta.patient_sex = demographics("\n".join(text.splitlines()[:12]))  # the header only
    c = _CLINICIAN.search(text)
    if c:
        meta.clinician = c.group(0).strip()
    for m in _VIEWS_COUNT.finditer(text):
        word = m.group("n").lower()
        meta.views_count = int(word) if word.isdigit() else _COUNT_WORDS[word]
        meta.views_quote = m.group(0)
        break
    views_blob = " ".join(s for s in re.findall(r"[^\n.]*\bviews?\b[^\n.]*", text, re.I))
    for name, pattern in _VIEW_TOKENS:
        if views_blob and pattern.search(views_blob) and name not in meta.views:
            meta.views.append(name)
    if meta.views and meta.views_count is None:
        meta.views_count = len(meta.views)
        meta.views_quote = views_blob.strip()[:160]
    for name, pattern in _MODALITIES:
        if pattern.search(text):
            meta.modality = name
            break
    meta.laterality = sorted({m.group(1).lower() for m in _SIDE.finditer(text)})
    meta.synthetic_quotes = [m.group(0) for m in _SYNTHETIC.finditer(text)][:3]
    meta.has_signature_or_stamp = bool(_SIGNED.search(text))
    return meta


def laterality_of_parts(text: str) -> dict[str, set[str]]:
    """Body part -> sides the text names for it ("right index finger" -> {"finger": {"right"}})."""
    out: dict[str, set[str]] = {}
    for m in _BODY_PART.finditer(text):
        part = (
            m.group("digit") and m.group("part") and "finger" if m.group("digit") else m.group("part")
        ).lower()
        if m.group("digit") and m.group("digit").lower() == "thumb":
            part = "thumb"
        if m.group("side"):
            out.setdefault(part, set()).add(m.group("side").lower())
    return out


_AGE_SEX = re.compile(
    r"\b(?:age|age/sex|age\s*/\s*gender)\s*[:\-]?\s*(?P<n>\d{1,3})\s*(?P<u>years?|yrs?|y|months?|mths?|m|days?|d)?\b"
    r"(?:\s*[/,]?\s*(?P<s1>male|female|m|f)\b)?",
    re.I,
)
_SEX = re.compile(r"\b(?:sex|gender)\s*[:\-]?\s*(?P<s>male|female|m|f)\b", re.I)
_AGE_SLASH = re.compile(r"\b(?P<n>\d{1,3})\s*(?P<u>y|yrs?|years?)\s*/\s*(?P<s>m|f|male|female)\b", re.I)


def demographics(text: str) -> tuple[float | None, str | None]:
    """(age in years, "male" | "female") when the document states them ("Age/Sex: 45 Y / M"); None when it does not."""
    age: float | None = None
    sex: str | None = None
    m = _AGE_SLASH.search(text) or _AGE_SEX.search(text)
    if m:
        n = float(m.group("n"))
        unit = (m.groupdict().get("u") or "y").lower()
        age = n / 12 if unit.startswith("m") else (n / 365 if unit.startswith("d") else n)
        raw = (m.groupdict().get("s") or m.groupdict().get("s1") or "").lower()
        sex = {"m": "male", "f": "female", "male": "male", "female": "female"}.get(raw)
    if sex is None:
        sm = _SEX.search(text)
        if sm:
            sex = {"m": "male", "f": "female"}.get(sm.group("s").lower(), sm.group("s").lower())
    if age is not None and not (0 <= age <= 120):
        age = None
    return age, sex
