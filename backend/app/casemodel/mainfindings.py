"""The main findings a reader expects at the top of the summary, taken from the record itself (plain code, no model):

* what a written scan report found (the line a doctor would read first: a fracture, a nodule, "lungs clear");
* a test that has moved the same way at every result (creatinine 1.6 -> 1.9 -> 2.3), which one value cannot show;
* a note that describes a problem the scan or photo report says is not there ("foot sore" vs "no lesion seen").

Each item carries the entity ids it rests on, so the guard can check it against the record. Nothing is interpreted:
the report's own words are quoted, a trend is only the printed numbers in date order, and a disagreement is only
stated, never resolved (that is for the doctor)."""

import re
from dataclasses import dataclass, field
from itertools import pairwise

from app.casemodel.entities import CaseModel, ImagingStudy, Observation
from app.casemodel.labs import display_name

_ABNORMAL = re.compile(
    r"\b(fractur\w*|break|broken|dislocat\w*|nodul\w*|mass|lesion|opacit\w*|enlarg\w*|tear|torn|stone|calcul\w*|"
    r"effusion|displaced|collapse|narrowing|thicken\w*|cyst|tumou?r|growth|bleed\w*|haemorrhag\w*|hemorrhag\w*|"
    r"infarct\w*|block\w*|stenos\w*|abscess|consolidat\w*|swelling)\b",
    re.I,
)
_NEGATED = re.compile(r"\b(no|without|not seen|absent|negative for)\b", re.I)
_NO_FINDING = re.compile(
    r"\b(no (?:lesion|abnormality|mass|ulcer|wound|sore|fracture|opacity)|skin intact|normal study|"
    r"no significant abnormality|within normal limits)\b",
    re.I,
)
_LOCAL_PROBLEM = re.compile(r"\b(sore|ulcer|wound|lesion|lump|swelling|mass|growth|rash|patch)\b", re.I)
_PREFIX = re.compile(r"^\s*(?:findings?|impression|conclusion|report)\s*:\s*", re.I)
MAX_WORDS = 16


@dataclass
class Finding:
    key: str  # SCAN | TREND | CONFLICT
    text: str
    evidence: list[str] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    test: str | None = None  # for TREND: the test it covers (its single-value line is then left out)
    hi: str = ""  # Hindi and Hinglish lead-ins around the record's own (English) words
    hinglish: str = ""

    def say(self) -> dict[str, str]:
        return {
            "en": self.text,
            "simple": self.text,
            "hi": self.hi or self.text,
            "hinglish": self.hinglish or self.text,
        }


def _clip(text: str, n: int = MAX_WORDS) -> str:
    words = text.split()
    if len(words) <= n:
        return text.rstrip(" .") + "."
    cut = " ".join(words[:n])
    cut = cut.rsplit(",", 1)[0] if "," in cut else cut
    return cut.rstrip(" .,;") + "..."


def _sentences(study: ImagingStudy) -> list[str]:
    out: list[str] = []
    for f in study.findings:
        for part in re.split(r"(?<=\.)\s+", _PREFIX.sub("", f.strip())):
            part = _PREFIX.sub("", part).strip()
            if part and not re.search(
                r"cannot be (?:reliably )?(?:established|assessed)|comparison", part, re.I
            ):
                out.append(part)
    return out


def _abnormal(sentence: str) -> bool:
    m = _ABNORMAL.search(sentence)
    return m is not None and not _NEGATED.search(sentence[: m.start()])


def scan_finding(case: CaseModel) -> Finding | None:
    """The written report's main line: an abnormal finding first, otherwise its first (normal) line."""
    reports = [s for s in case.imaging if not s.is_image and s.findings]
    best: tuple[int, ImagingStudy, str] | None = None
    for s in reports:
        for n, sent in enumerate(_sentences(s)):
            rank = (0 if _abnormal(sent) else 1, n)
            if best is None or rank < (best[0], 0):
                best = (rank[0], s, sent)
                if rank[0] == 0:
                    break
        if best is not None and best[0] == 0:
            break
    if best is None:
        return None
    level, study, sent = best
    if level == 1:  # a normal report: its first two lines ("No opacity. Lungs clear.")
        sent = " ".join(_sentences(study)[:2])
    mod = study.modality if study.modality not in ("imaging", "photo") else "scan"
    if study.modality == "photo":
        mod = "photo"
    body = sent[0].lower() + sent[1:] if not sent[:2].isupper() else sent
    clipped = _clip(body)
    return Finding(
        "SCAN",
        _clip(f"The {mod} report says: {body}"),
        [study.id],
        [mod],
        hi=f"{mod} रिपोर्ट में लिखा है: {clipped}",
        hinglish=f"{mod} report mein likha hai: {clipped}",
    )


def _own_labs(case: CaseModel) -> dict[str, list[Observation]]:
    by: dict[str, list[Observation]] = {}
    for o in case.observations:
        if (
            o.category != "lab"
            or o.unreadable
            or o.implausible
            or o.owner_unclear
            or o.value_num is None
            or not o.date
        ):
            continue
        by.setdefault(display_name(o.name).lower(), []).append(o)
    return by


def trend_findings(case: CaseModel, limit: int = 1) -> list[Finding]:
    """A test with 3 or more dated results that moved the same way every time, by at least a fifth overall, ending
    outside its range: the direction is the finding, not any single value."""
    out: list[Finding] = []
    for series in _own_labs(case).values():
        by_date: dict[str, Observation] = {}
        for o in sorted(series, key=lambda x: x.date or ""):
            by_date.setdefault(
                o.date or "", o
            )  # one value per day; same-day duplicates are rule R12's business
        pts = list(by_date.values())
        if len(pts) < 3:
            continue
        vals = [p.value_num for p in pts if p.value_num is not None]
        if len(vals) != len(pts) or vals[0] == 0:
            continue
        up = all(b > a for a, b in pairwise(vals))
        down = all(b < a for a, b in pairwise(vals))
        change = abs(vals[-1] - vals[0]) / abs(vals[0])
        last = pts[-1]
        if not (up or down) or change < 0.2 or last.status not in ("high", "low"):
            continue
        nm = display_name(last.name)
        nums = ", then ".join(str(p.value) for p in pts[-4:])
        word = "gone up" if up else "gone down"
        text = _clip(f"{nm} has {word} at each test: {nums} {last.unit or ''}".strip(), 18)
        vals_txt = ", ".join(str(p.value) for p in pts[-4:]) + f" {last.unit or ''}".rstrip()
        out.append(
            Finding(
                "TREND",
                text,
                [p.id for p in pts],
                [nm],
                test=nm.lower(),
                hi=f"{nm} हर जाँच में {'बढ़ा' if up else 'घटा'} है: {vals_txt}।",
                hinglish=f"{nm} har jaanch mein {'badha' if up else 'ghata'} hai: {vals_txt}.",
            )
        )
    return out[:limit]


def history_vs_report(case: CaseModel) -> Finding | None:
    """The note describes a local problem (a sore, a lump) and a written scan or photo report says none was seen."""
    named: list[tuple[str, str]] = [(s.id, s.name) for s in case.symptoms] + [
        (c.id, c.name) for c in case.conditions
    ]
    said = next(
        ((eid, m.group(1).lower()) for eid, name in named if (m := _LOCAL_PROBLEM.search(name))),
        None,
    )
    if said is None:
        return None
    for study in case.imaging:
        if study.is_image:
            continue
        neg = next((f for f in study.findings if _NO_FINDING.search(f)), None)
        if neg:
            doc = case.doc(study.doc_id)
            title = f"{doc.title or ''}" if doc else ""
            photo = study.modality == "photo" or re.search(
                r"photo", f"{neg} {study.quote or ''} {title}", re.I
            )
            mod = "photo" if photo else study.modality
            mod = "scan" if mod == "imaging" else mod
            return Finding(
                "CONFLICT",
                f"Your note describes a {said[1]}, but the {mod} report says none was seen.",
                [said[0], study.id],
                [said[1]],
                hi=f"आपके नोट में {said[1]} लिखा है, पर {mod} रिपोर्ट में कुछ नहीं दिखा।",
                hinglish=f"Aapke note mein {said[1]} likha hai, par {mod} report mein kuch nahin dikha.",
            )
    return None
