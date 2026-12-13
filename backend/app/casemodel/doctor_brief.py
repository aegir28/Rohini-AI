"""The doctor brief: a short, clinician-readable summary of one patient's records, shown to a clinic once
it ACCEPTS an appointment the patient attached a finished case to.

Plain code over the stored `case_report` (case_report.v3): no model call, no tokens, nothing generated. Every
line is a fact Rohini AI already extracted and verified for the patient's own report, re-cut for a doctor:

* clinical register: results with flags and reference ranges, medicines in the 1-0-1 notation, dated events;
* one phone screen: every section is capped and every line is shortened;
* no other clinician or facility: "Dr ..." names, hospital, clinic and lab names, phone numbers, emails and
  record numbers are removed, and the identity / authenticity checks (rules R02, R11, which quote names) are
  dropped.

The redaction is rule-based and best-effort, like `app.safety.deidentify`: a safety net, not a guarantee. A
brand name with no "Hospital" / "Clinic" / ... suffix (a chain's bare name) is not recognised."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.safety.deidentify import deidentify

SCHEMA = "doctor_brief.v1"

# How much of each section a doctor sees. The brief is one phone screen; the patient keeps the full records.
LIMITS = {
    "problems": 3,
    "symptoms": 6,
    "warning_signs": 3,
    "abnormal_results": 8,
    "imaging": 4,
    "medicines": 10,
    "treatment_so_far": 6,
    "tests_done": 6,
    "tests_pending": 4,
    "flags": 4,
    "missing": 4,
    "patient_questions": 3,
}
MAX_LINE_WORDS = 28
# Identity (names on documents) and authenticity checks: they quote names and do not help treatment.
_DROPPED_RULES = frozenset({"R02", "R11"})

CAVEAT = (
    "Prepared by Rohini AI from records the patient uploaded and agreed to share. AI-assisted extraction: "
    "verify against the original documents. Not a diagnosis. Confirm allergies, medicines and history with the "
    "patient."
)

# ── redaction for the doctor's eyes
_WORD = r"[A-Z][A-Za-z'&.-]*"
_FACILITY_KINDS: list[tuple[str, str]] = [
    (r"Nursing\s+Home|Hospitals?|Medicity|Infirmary", "a hospital"),
    (
        r"Poly\s?clinic|Clinics?|Medical\s+Cent(?:re|er)s?|Health\s?care|Heart\s+Cent(?:re|er)|Cent(?:re|er)",
        "a clinic",
    ),
    (r"Diagnostics?|Path(?:ology)?\s+Labs?|Pathology|Laborator(?:y|ies)|Labs?|Imaging|Scans?", "a lab"),
    (r"Institute(?:\s+of(?:\s+[A-Z][A-Za-z]+)+)?", "a hospital"),
]
# One to five capitalised words, then the kind: "Sunrise Heart Hospital", "City Path Labs", "St. Mary's Clinic".
_FACILITY = [(re.compile(rf"\b(?:{_WORD}\s+){{1,5}}(?:{kind})\b"), repl) for kind, repl in _FACILITY_KINDS]
# A titled person, initials and all-capital names included: "Dr. A. K. Sharma", "Mr. R. NAIR", "Dr Mehta".
_TITLED = re.compile(
    r"\b(?P<t>Dr|Doctor|Prof|Mr|Mrs|Ms|Miss|Shri|Smt|Sri|Kumari)\b\.?\s+(?:[A-Z][A-Za-z'-]*\.?\s*){1,4}"
)
_PLACEHOLDER = {"[EMAIL]": "", "[URL]": "", "[PHONE]": "", "[ID]": "", "[ADDRESS]": "", "[DATE_OF_BIRTH]": ""}
# The patient's own report speaks to them ("your ECG report"); the doctor reads about the patient.
_VOICE = [
    (re.compile(r"\byour\b"), "the"),
    (re.compile(r"\bYour\b"), "The"),
    (re.compile(r"\byou\b"), "the patient"),
    (re.compile(r"\bYou\b"), "The patient"),
]


def redact(text: str) -> str:
    """One line as a doctor may see it: no other clinician, facility, contact detail or record number."""

    def titled(m: re.Match[str]) -> str:
        return "a previous doctor " if m.group("t") in ("Dr", "Doctor", "Prof") else ""

    out = _TITLED.sub(titled, text)
    for pattern, repl in _FACILITY:
        out = pattern.sub(repl, out)
    out = deidentify(out).text
    for token, repl in _PLACEHOLDER.items():
        out = out.replace(token, repl)
    out = re.sub(r"\[NAME\]", "", out)
    for pattern, repl in _VOICE:
        out = pattern.sub(repl, out)
    # Tidy what the removals left behind.
    out = re.sub(r"\(\s*[,;]?\s*\)", "", out)
    out = re.sub(r"\s+([,.;:)])", r"\1", out)
    out = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", out)
    out = re.sub(r"\s{2,}", " ", out).strip(" ,;:-")
    return out


def _short(text: str, words: int = MAX_LINE_WORDS) -> str:
    tokens = text.split()
    if len(tokens) <= words:
        return text
    return " ".join(tokens[:words]).rstrip(",;:") + "…"


def _clean(text: str) -> str:
    text = _short(redact(text))
    return text[:1].upper() + text[1:] if text else text


# ── reading the stored report
def _en(item: Any) -> str:
    """The English text of a report item: a plain string, {"en": ...}, or {"text": {"en": ...}}."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        text = item.get("text", item)
        if isinstance(text, str):
            return text
        if isinstance(text, dict) and isinstance(text.get("en"), str):
            return str(text["en"])
    return ""


def _list(node: Any) -> list[Any]:
    return node if isinstance(node, list) else []


def _dict(node: Any) -> dict[str, Any]:
    return node if isinstance(node, dict) else {}


def _rule_of(item: Any) -> str | None:
    if not isinstance(item, dict):
        return None
    if isinstance(item.get("rule"), str):
        return str(item["rule"])
    ident = item.get("id")
    if isinstance(ident, str) and re.match(r"^R\d{2}_", ident):
        return ident[:3]
    for ev in _list(item.get("evidence")):
        if isinstance(ev, str) and re.match(r"^R\d{2}_", ev):
            return ev[:3]
    return None


def _unique(lines: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        key = re.sub(r"\W+", " ", line.lower()).strip()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(line)
        if len(out) == limit:
            break
    return out


@dataclass(frozen=True, slots=True)
class PatientBasics:
    """What the clinic needs to know about the person, from their profile. Never a name."""

    age_years: int | None = None
    sex: str | None = None  # "F", "M" or "X"
    pregnant: bool | None = None


_SEX = {"F": "Female", "M": "Male", "X": "Other"}
_FLAG = {"high": "H", "low": "L", "critical": "Critical", "not_classifiable": "unclassified"}


def _patient_line(basics: PatientBasics | None) -> str | None:
    if basics is None:
        return None
    parts = []
    if basics.age_years is not None:
        parts.append(f"{basics.age_years} y")
    if basics.sex in _SEX:
        parts.append(_SEX[basics.sex])
    if basics.pregnant:
        parts.append("pregnant")
    return ", ".join(parts) or None


def _abnormal_results(report: dict[str, Any]) -> tuple[list[str], int]:
    abnormal: list[str] = []
    normal = 0
    for lab in _list(report.get("labs")):
        status = lab.get("status") if isinstance(lab, dict) else None
        text = _en(lab)
        if not text:
            continue
        if status == "normal":
            normal += 1
            continue
        line = f"{text} ({_FLAG.get(str(status), str(status or 'flagged').replace('_', ' '))}"
        if isinstance(lab.get("reference_range"), str) and lab["reference_range"]:
            line += f"; ref {lab['reference_range']}"
        line += ")"
        if isinstance(lab.get("date"), str) and lab["date"]:
            line += f" · {lab['date']}"
        abnormal.append(line)
    if not abnormal:  # an older report: fall back on the doctor view's flagged results
        abnormal = [_en(x) for x in _list(_dict(report.get("doctor_view")).get("key_results"))]
    return abnormal, normal


def _medicines(report: dict[str, Any]) -> list[str]:
    out = []
    for med in _list(report.get("medicines")):
        text = _en(med)
        if not text:
            continue
        freq = med.get("frequency") if isinstance(med, dict) else None
        if isinstance(freq, str) and freq and freq not in text:
            text += f" {freq}"
        if isinstance(med, dict) and med.get("has_prescription") is False:
            text += " (no prescription seen)"
        out.append(text)
    if not out:
        out = [_en(x) for x in _list(_dict(report.get("doctor_view")).get("medicines"))]
    return out


def _tests(report: dict[str, Any]) -> tuple[list[str], list[str]]:
    done: list[str] = []
    pending: list[str] = []
    for t in _list(report.get("tests")):
        text = _en(t)
        if not text:
            continue
        (done if (isinstance(t, dict) and t.get("status") == "done") else pending).append(text)
    for gap in _list(report.get("gaps")):
        if _rule_of(gap) == "R05":
            pending.append(_en(gap))
    return done, pending


def _warning_signs(report: dict[str, Any], dv: dict[str, Any]) -> list[str]:
    signs = [_en(x) for x in _list(report.get("red_flags"))]
    urgent = _dict(report.get("urgent"))
    if urgent.get("show"):
        by_id = {
            x.get("id"): _en(x)
            for key in ("symptoms", "presenting", "key_results")
            for x in _list(dv.get(key))
            if isinstance(x, dict)
        }
        signs += [by_id[e] for e in _list(urgent.get("evidence")) if e in by_id]
        if not signs:
            signs.append("The records carry a warning sign that may need prompt attention.")
    return signs


def build_doctor_brief(
    case_report: dict[str, Any],
    basics: PatientBasics | None = None,
    *,
    visit: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The brief for one accepted appointment. `visit` is {"date", "slot"} of that appointment, when known."""
    report = _dict(case_report)
    dv = _dict(report.get("doctor_view"))

    symptoms = [_en(x) for x in _list(dv.get("symptoms"))] or [_en(x) for x in _list(report.get("symptoms"))]
    day = _dict(report.get("day_of_illness")).get("day")
    duration = f"about {day} days" if isinstance(day, int) and day > 0 else None

    abnormal, normal_count = _abnormal_results(report)
    tests_done, tests_pending = _tests(report)

    flags = [
        _en(a)
        for a in _list(report.get("alerts"))
        if _rule_of(a) not in _DROPPED_RULES and _rule_of(a) != "R05"
    ] + [_en(d) for d in _list(dv.get("discrepancies")) if _rule_of(d) not in _DROPPED_RULES]
    missing = [
        _en(g)
        for g in _list(report.get("gaps"))
        if _rule_of(g) not in _DROPPED_RULES and _rule_of(g) != "R05"
    ] or [_en(g) for g in _list(dv.get("gaps")) if _rule_of(g) not in _DROPPED_RULES]

    specialist = next(
        (
            s
            for s in _list(_dict(report.get("specialist")).get("who"))
            if isinstance(s, dict) and s.get("who")
        ),
        None,
    )
    questions = _list(_dict(report.get("questions")).get("second")) or _list(
        _dict(report.get("questions")).get("current")
    )

    def section(lines: list[str], name: str) -> list[str]:
        return _unique([_clean(x) for x in lines if x], LIMITS[name])

    brief: dict[str, Any] = {
        "schema_version": SCHEMA,
        "patient": _patient_line(basics),
        "visit": visit or None,
        "urgent": bool(_dict(report.get("urgent")).get("show")),
        "warning_signs": section(_warning_signs(report, dv), "warning_signs"),
        "problems": section([_en(x) for x in _list(dv.get("presenting"))], "problems"),
        "symptoms": section(symptoms, "symptoms"),
        "duration": duration,
        "abnormal_results": section(abnormal, "abnormal_results"),
        "normal_results_count": normal_count,
        "imaging": section([_en(x) for x in _list(dv.get("imaging"))], "imaging"),
        "medicines": section(_medicines(report), "medicines"),
        "treatment_so_far": section([_en(x) for x in _list(dv.get("timeline"))], "treatment_so_far"),
        "tests_done": section(tests_done, "tests_done"),
        "tests_pending": section(tests_pending, "tests_pending"),
        "flags": section(flags, "flags"),
        "missing": section(missing, "missing"),
        "patient_questions": section([_en(q) for q in questions], "patient_questions"),
        "referred_for": _clean(f"{specialist['who']}: {specialist.get('why', '')}".rstrip(": "))
        if specialist and not str(specialist["who"]).lower().startswith("a specialist in")
        else None,
        "caveat": CAVEAT,
    }
    brief["words"] = word_count(brief)
    return brief


def word_count(brief: dict[str, Any]) -> int:
    """How long the brief reads, without the fixed caveat."""
    n = 0
    for key, value in brief.items():
        if key in ("caveat", "schema_version", "words", "visit"):
            continue
        if isinstance(value, str):
            n += len(value.split())
        elif isinstance(value, list):
            n += sum(len(str(v).split()) for v in value)
    return n


__all__ = ["CAVEAT", "LIMITS", "SCHEMA", "PatientBasics", "build_doctor_brief", "redact", "word_count"]
