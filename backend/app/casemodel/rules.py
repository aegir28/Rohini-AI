"""Stage 5, plain code: the rule engine. R01-R12, each with an id, a severity and a plain-language template.

Deterministic, unit-tested, and never a verdict: a rule states that two things in the records differ, or that something
expected is not in them. Wording never says a document or a person is wrong; it says what the records show and leaves
the question to a clinician."""

import re
from collections.abc import Sequence
from datetime import date, timedelta

from app.casemodel import docmeta
from app.casemodel.entities import CaseModel, Discrepancy, Entity, Gap, ImagingStudy, Observation, Severity
from app.casemodel.i18n import Say, say
from app.casemodel.packs import RulePack, select

RULES: dict[str, tuple[Severity, str]] = {
    "R01": ("high", "date order"),
    "R02": ("medium", "identity"),
    "R03": ("medium", "views"),
    "R04": ("medium", "report date vs image date"),
    "R05": ("medium", "test ordered, no result"),
    "R06": ("high", "medicines without a prescription"),
    "R07": ("medium", "image vs report"),
    "R08": ("high", "laterality"),
    "R09": ("high", "impossible value"),
    "R10": ("medium", "expected follow-up"),
    "R11": ("low", "authenticity"),
    "R12": ("high", "duplicate test, different values"),
}

# Plausible human limits per test (min, max, units accepted). A value outside the limits, or in an unexpected unit,
# is flagged as "cannot be right as printed": it is never corrected.
BOUNDS: dict[str, tuple[float, float, tuple[str, ...]]] = {
    "hemoglobin": (2, 25, ("g/dl", "g/l", "gm/dl")),
    "haemoglobin": (2, 25, ("g/dl", "g/l", "gm/dl")),
    "glucose": (10, 2000, ("mg/dl", "mmol/l")),
    "creatinine": (0.1, 30, ("mg/dl", "umol/l", "µmol/l", "μmol/l")),
    "urea": (1, 500, ("mg/dl", "mmol/l")),
    "sodium": (80, 200, ("mmol/l", "meq/l")),
    "potassium": (1, 12, ("mmol/l", "meq/l")),
    "platelet": (1, 3000, ("10^9/l", "x10^9/l", "10*9/l", "/µl", "lakh/cumm", "10^3/ul", "10^3/µl", "/ul")),
    "white blood cell": (0.1, 500, ("10^9/l", "x10^9/l", "10*9/l", "/µl", "/cumm", "10^3/ul", "/ul")),
    "hba1c": (2, 20, ("%", "mmol/mol")),
    "spo2": (30, 100, ("%",)),
    "heart rate": (10, 300, ("bpm", "/min")),
    "temperature": (25, 45, ("c", "°c", "f", "°f")),
    "systolic": (30, 350, ("mmhg",)),
    "diastolic": (10, 250, ("mmhg",)),
    "tsh": (0.001, 500, ("miu/l", "uiu/ml", "µiu/ml")),
    "weight": (0.3, 500, ("kg", "g")),
}
_DAY = timedelta(days=1)


def _d(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(iso) if iso else None
    except ValueError:
        return None


def _split(text: "str | Say") -> tuple[str, dict[str, str]]:
    if isinstance(text, str):
        return text, {}
    flat: dict[str, str] = {k: str(v) for k, v in text.items()}
    return flat["en"], {k: v for k, v in flat.items() if k != "en"}


class _Emit:
    def __init__(self, case: CaseModel) -> None:
        self.case = case
        self.n: dict[str, int] = {}

    def _id(self, rule: str) -> str:
        self.n[rule] = self.n.get(rule, 0) + 1
        return f"{rule}_{self.n[rule]:02d}"

    def discrepancy(
        self,
        rule: str,
        text: str | Say,
        related: Sequence[Entity],
        side: list[tuple[str, str]] | None = None,
        severity: Severity | None = None,
    ) -> None:
        first = related[0] if related else None
        en, others = _split(text)
        self.case.discrepancies.append(
            Discrepancy(
                id=self._id(rule),
                source="derived",
                doc_id=first.doc_id if first else None,
                page=first.page if first else None,
                quote=first.quote if first else None,
                confidence=0.9,
                extractor=f"rule_{rule}",
                rule_id=rule,
                severity=severity or RULES[rule][0],
                text=en,
                texts=others,
                related=[e.id for e in related],
                side_by_side=side or [],
            )
        )

    def gap(
        self,
        rule: str,
        text: str | Say,
        why: str,
        related: Sequence[Entity] | None = None,
        severity: Severity | None = None,
    ) -> None:
        related = related or []
        en, others = _split(text)
        self.case.gaps.append(
            Gap(
                id=self._id(rule),
                source="derived",
                doc_id=related[0].doc_id if related else None,
                confidence=0.9,
                extractor=f"rule_{rule}",
                rule_id=rule,
                severity=severity or RULES[rule][0],
                text=en,
                texts=others,
                why_it_matters=why,
                related=[e.id for e in related],
            )
        )


def run_rules(case: CaseModel, packs: list[RulePack] | None = None, today: date | None = None) -> CaseModel:
    """Add the gaps and discrepancies the rules find. Idempotent: any earlier rule output is replaced."""
    case.gaps = [g for g in case.gaps if not g.rule_id.startswith("R")]
    case.discrepancies = [d for d in case.discrepancies if not d.rule_id.startswith("R")]
    emit = _Emit(case)
    r01_date_order(case, emit)
    r02_identity(case, emit)
    r03_views(case, emit)
    r04_dates(case, emit)
    r05_ordered_not_done(case, emit)
    r06_no_prescription(case, emit)
    r07_image_vs_report(case, emit)
    r08_laterality(case, emit)
    r09_impossible(case, emit)
    r10_followups(case, emit, packs if packs is not None else select(_case_text(case)))
    r11_authenticity(case, emit)
    r12_duplicates(case, emit)
    return case


def _case_text(case: CaseModel) -> str:
    return " ".join(
        [
            *(c.name for c in case.conditions),
            *(s.name for s in case.symptoms),
            *(p.name for p in case.procedures),
            *(e.label for e in case.events),
            *case.patient_concerns,
        ]
    )


def injury(case: CaseModel) -> tuple[date, int, Entity] | None:
    """The earliest injury or onset date, with its tolerance in days. None when the records give none."""
    best: tuple[date, int, Entity] | None = None
    for e in case.events:
        d = _d(e.date)
        if e.event_type in ("injury", "onset") and d is not None and (best is None or d < best[0]):
            best = (d, e.tolerance_days, e)
    return best


# ── R01 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r01_date_order(case: CaseModel, emit: _Emit) -> None:
    found = injury(case)
    if found is None:
        return
    when, tol, ev = found
    for doc in case.documents:
        d = _d(doc.doc_date)
        if d is not None and d < when - timedelta(days=tol) and doc.doc_type != "other":
            name = f"image {doc.title}" if doc.title else doc.doc_type.replace("_", " ")
            emit.discrepancy(
                "R01",
                say(
                    "R01",
                    "x",
                    doc=name,
                    when=d.strftime("%d %b %Y"),
                    inj=when.strftime("%d %b %Y"),
                    est=", an estimate" if tol else "",
                ),
                [doc, ev],
                [(name, d.isoformat()), ("Injury / onset", when.isoformat())],
            )


# ── R02 ─────────────────────────────────────────────────────────────────────────────────────────────────
def _initials(name: str) -> str:
    return "".join(w[0] for w in re.findall(r"[A-Za-z]+", name)).lower()


def r02_identity(case: CaseModel, emit: _Emit) -> None:
    named = [d for d in case.documents if d.patient_name]
    unnamed = [
        d
        for d in case.documents
        if not d.patient_name and d.doc_type not in ("other", "symptoms", "timeline")
    ]
    # Two different names or initials
    for i, a in enumerate(named):
        for b in named[i + 1 :]:
            na, nb = (a.patient_name or "").lower(), (b.patient_name or "").lower()
            if na != nb and _initials(na)[:1] != _initials(nb)[:1] and na not in nb and nb not in na:
                emit.discrepancy(
                    "R02",
                    say("R02", "conflict", a=a.patient_name or "", b=b.patient_name or ""),
                    [a, b],
                    [
                        (a.title or a.doc_type, a.patient_name or ""),
                        (b.title or b.doc_type, b.patient_name or ""),
                    ],
                    severity="high",
                )
    # One document names a person, the others name nobody: nothing links them to the same person
    if named and unnamed:
        labels = ", ".join(n.title or n.doc_type for n in named)
        clinicians = [d for d in named if d.clinician]
        extra = f" and a clinician ({clinicians[0].clinician})" if clinicians else ""
        emit.discrepancy(
            "R02",
            say(
                "R02",
                "named",
                labels=labels,
                names=", ".join(sorted({n.patient_name or "" for n in named})),
                clin=extra,
                n=str(len(unnamed)),
            ),
            [*named, *unnamed[:3]],
            [(n.title or n.doc_type, n.patient_name or "") for n in named]
            + [(u.title or u.doc_type, "no name") for u in unnamed[:3]],
        )


# ── R03 / R04 ───────────────────────────────────────────────────────────────────────────────────────────
def _pairs(case: CaseModel) -> list[tuple[ImagingStudy, ImagingStudy]]:
    reports = [s for s in case.imaging if not s.is_image]
    images = [s for s in case.imaging if s.is_image]
    return [
        (r, i)
        for r in reports
        for i in images
        if r.modality == i.modality or "imaging" in (r.modality, i.modality)
    ]


def r03_views(case: CaseModel, emit: _Emit) -> None:
    for rep, img in _pairs(case):
        if rep.views_count and img.views_count and rep.views_count != img.views_count:
            emit.discrepancy(
                "R03",
                say("R03", "x", a=str(rep.views_count), b=str(img.views_count)),
                [rep, img],
                [
                    ("Report", f"{rep.views_count} views ({', '.join(rep.views) or 'not named'})"),
                    ("Image", f"{img.views_count} views"),
                ],
            )


def r04_dates(case: CaseModel, emit: _Emit) -> None:
    for rep, img in _pairs(case):
        a, b = _d(rep.study_date), _d(img.study_date)
        if a and b and abs((a - b).days) > 1:
            emit.discrepancy(
                "R04",
                say(
                    "R04",
                    "x",
                    a=a.strftime("%d %b %Y"),
                    b=b.strftime("%d %b %Y"),
                    days=str(abs((a - b).days)),
                ),
                [rep, img],
                [("Report", a.isoformat()), ("Image", b.isoformat())],
            )


# ── R05 ─────────────────────────────────────────────────────────────────────────────────────────────────
_ORDER = re.compile(
    r"(?:advised|requested|ordered|asked to (?:get|have|do)|recommended|referred for|needs?|to get)\s+"
    r"(?:to get\s+|to have\s+)?(?:an?\s+|the\s+|some\s+)?(?P<t>[^.;\n,]{3,60})",
    re.I,
)
_TEST_WORDS: dict[str, tuple[str, str]] = {
    "x-ray": ("imaging", r"x-?ray|radiograph"),
    "xray": ("imaging", r"x-?ray|radiograph"),
    "mri": ("imaging", r"\bmri\b"),
    "ct": ("imaging", r"\bct\b|computed tomography"),
    "ultrasound": ("imaging", r"ultrasound|sonograph"),
    "ecg": ("imaging", r"\becg\b|\bekg\b"),
    "blood": ("lab", r"."),
    "cbc": ("lab", r"hemoglobin|haemoglobin|white blood|platelet|\bwbc\b|\brbc\b"),
    "hba1c": ("lab", r"hba1c|glycated"),
    "kidney": ("lab", r"creatinine|urea|egfr"),
    "liver": ("lab", r"bilirubin|\balt\b|\bast\b|\balp\b|sgpt|sgot"),
    "thyroid": ("lab", r"\btsh\b|thyroxine|\bt3\b|\bt4\b"),
    "urine": ("lab", r"urine"),
}
_NOT_DONE = re.compile(
    r"\b(not included|missing|pending|awaited|not provided|not available|not uploaded|to be done)\b", re.I
)


def r05_ordered_not_done(case: CaseModel, emit: _Emit) -> None:
    texts = [
        (d, e.quote or e.label)
        for d in case.documents
        for e in case.events
        if e.event_type == "treatment" and e.doc_id == d.id
    ]
    seen: set[str] = set()
    for e in case.events:
        if e.event_type != "treatment":
            continue
        blob = f"{e.label} {e.quote or ''}"
        for m in _ORDER.finditer(blob):
            phrase = m.group("t").strip()
            for key, (kind, pattern) in _TEST_WORDS.items():
                if key in phrase.lower() and key not in seen:
                    done = (
                        any(
                            re.search(pattern, " ".join([s.modality, *s.findings]), re.I)
                            for s in case.imaging
                        )
                        if kind == "imaging"
                        else any(re.search(pattern, o.name, re.I) for o in case.observations)
                    )
                    if kind == "lab" and key == "blood":
                        done = bool(case.observations)
                    if not done:
                        seen.add(key)
                        emit.gap(
                            "R05",
                            say("R05", "x", what=phrase),
                            "Without the result, the assessment cannot take it into account.",
                            [e],
                        )
    del texts


# ── R06 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r06_no_prescription(case: CaseModel, emit: _Emit) -> None:
    has_rx = any(d.doc_type == "prescription" for d in case.documents)
    if has_rx:
        return
    meds = [m for m in case.medications]
    said = [
        e
        for e in case.events
        if e.event_type == "treatment"
        and re.search(r"prescri|medicine|tablet|medication|drug", f"{e.label} {e.quote or ''}", re.I)
    ]
    if meds or said:
        shown = ", ".join(m.name for m in meds if m.name != "UNREADABLE")[:120]
        emit.gap(
            "R06",
            say("R06", "x", names=f" ({shown})" if shown else ""),
            "Medicine safety and effect cannot be reviewed without the prescription.",
            [*meds[:3], *said[:2]],
        )


# ── R07 ─────────────────────────────────────────────────────────────────────────────────────────────────
_FINDING = re.compile(
    r"fractur|fragment|interrupt|displac|angul|dislocat|opacity|mass|lesion|effusion|swelling", re.I
)
_NEG = re.compile(r"\b(no|not|without|absent|negative|normal|unremarkable)\b", re.I)


def r07_image_vs_report(case: CaseModel, emit: _Emit) -> None:
    reports = [s for s in case.imaging if not s.is_image]
    for img in (s for s in case.imaging if s.is_image):
        seen_img = {
            m.group(0).lower()[:6] for t in img.findings for m in _FINDING.finditer(t) if not _NEG.search(t)
        }
        for rep in reports:
            seen_rep = {
                m.group(0).lower()[:6]
                for t in rep.findings
                for m in _FINDING.finditer(t)
                if not _NEG.search(t)
            }
            denied = {
                m.group(0).lower()[:6] for t in rep.findings for m in _FINDING.finditer(t) if _NEG.search(t)
            }
            for kind in sorted(seen_img - seen_rep):
                if kind in denied:
                    emit.discrepancy(
                        "R07",
                        say("R07", "denied", kind=kind),
                        [img, rep],
                        [
                            ("Image (AI observation)", "; ".join(img.findings[:2])),
                            ("Report", "; ".join(rep.findings[:2])),
                        ],
                    )
                elif reports and not seen_rep:
                    emit.discrepancy(
                        "R07",
                        say("R07", "unmentioned", kind=kind),
                        [img, rep],
                        severity="medium",
                    )


# ── R08 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r08_laterality(case: CaseModel, emit: _Emit) -> None:
    sides: dict[str, dict[str, list[Entity]]] = {}
    sources: list[tuple[Entity, str]] = [
        *((c, c.name) for c in case.conditions),
        *((s, s.name) for s in case.symptoms),
        *((i, " ".join([i.body_part or "", *i.laterality, *i.findings])) for i in case.imaging),
    ]
    for ent, text in sources:
        for part, found in docmeta.laterality_of_parts(text).items():
            for side in found:
                sides.setdefault(part, {}).setdefault(side, []).append(ent)
    for part, by_side in sides.items():
        if len(by_side) > 1:
            ents = [e for v in by_side.values() for e in v]
            emit.discrepancy(
                "R08",
                say("R08", "x", part=part),
                ents[:4],
                [(side, ", ".join(sorted({e.id for e in v}))) for side, v in by_side.items()],
            )


# ── R09 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r09_impossible(case: CaseModel, emit: _Emit) -> None:
    for o in case.observations:
        if o.value_num is None:
            continue
        key = next((k for k in BOUNDS if k in o.name.lower()), None)
        if key is None:
            continue
        lo, hi, units = BOUNDS[key]
        unit = (o.unit or "").lower().replace(" ", "")
        bad_unit = bool(unit) and not any(unit == u.replace(" ", "") for u in units)
        if o.value_num < lo or o.value_num > hi or bad_unit:
            why = (
                "an unexpected unit"
                if bad_unit and lo <= o.value_num <= hi
                else "a value outside what a person can have"
            )
            emit.discrepancy(
                "R09",
                say(
                    "R09", "x", name=o.name, value=f"{o.value or o.value_num} {o.unit or ''}".strip(), why=why
                ),
                [o],
            )


# ── R10 ─────────────────────────────────────────────────────────────────────────────────────────────────
def _pack_say(text: str, expect: str) -> Say:
    """The pack's own English wording, with the generic translation of the same check for the other registers."""
    base = (
        say("R10", expect)
        if expect in ("second_imaging_study", "follow_up_plan")
        else say("R10", "observation", text=text)
    )
    return {**base, "en": text}


def r10_followups(case: CaseModel, emit: _Emit, packs: list[RulePack]) -> None:
    found = injury(case)
    latest = max((d for doc in case.documents if (d := _d(doc.doc_date))), default=None)
    done: set[str] = set()
    for pack in packs:
        for fu in pack.followups:
            if fu.id in done:
                continue  # the generic pack repeats a check a specific pack already made
            done.add(fu.id)
            too_early = (
                found is None or latest is None or (latest - found[0]).days < (fu.min_days_since_injury or 0)
            )
            if (
                fu.expect in ("second_imaging_study", "follow_up_plan")
                and fu.min_days_since_injury
                and too_early
            ):
                continue
            if fu.expect == "second_imaging_study":
                valid = [
                    s
                    for s in case.imaging
                    if (d := _d(s.study_date)) and found and d >= found[0] - timedelta(days=found[1])
                ]
                if len(valid) < 2:
                    emit.gap("R10", _pack_say(fu.text, fu.expect), fu.why, valid[:1])
            elif fu.expect == "follow_up_plan":
                plan = any(
                    e.event_type == "treatment"
                    and re.search(
                        r"follow[- ]?up|next (?:visit|appointment|review)|treatment plan|plan:|review (?:in|after|on)|"
                        r"splint|cast\b|immobili|physio|hand therapy|surgery|operat",
                        f"{e.label} {e.quote or ''}",
                        re.I,
                    )
                    for e in case.events
                )
                if not plan and (found is not None or pack.id == "generic"):
                    emit.gap("R10", _pack_say(fu.text, fu.expect), fu.why)
            elif fu.expect == "observation_named":
                hits = [o for o in case.observations if any(n in o.name.lower() for n in fu.names)]
                recent = [
                    o
                    for o in hits
                    if fu.within_days is None
                    or latest is None
                    or not (d := _d(o.date))
                    or (latest - d).days <= fu.within_days
                ]
                if not recent:
                    emit.gap("R10", fu.text, fu.why)
            elif fu.expect == "imaging_named":
                if not any(
                    any(n in " ".join([s.modality, s.body_part or "", *s.findings]).lower() for n in fu.names)
                    for s in case.imaging
                ):
                    emit.gap("R10", fu.text, fu.why)


# ── R11 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r11_authenticity(case: CaseModel, emit: _Emit) -> None:
    by_flag: dict[str, list[Entity]] = {}
    for a in case.authenticity:
        by_flag.setdefault(a.flag, []).append(a)
    for flag, ents in by_flag.items():
        emit.discrepancy(
            "R11", say("R11", flag), ents[:4], severity="info" if flag == "synthetic_label" else "low"
        )


# ── R12 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r12_duplicates(case: CaseModel, emit: _Emit) -> None:
    groups: dict[tuple[str, str], list[Observation]] = {}
    for o in case.observations:
        if o.date and o.value_num is not None:
            groups.setdefault((re.sub(r"\W+", " ", o.name.lower()).strip(), o.date), []).append(o)
    for (_name, when), obs in groups.items():
        values = {(o.value_num, (o.unit or "").lower()) for o in obs}
        if len(obs) > 1 and len(values) > 1:
            emit.discrepancy(
                "R12",
                say(
                    "R12",
                    "x",
                    name=obs[0].name,
                    when=when,
                    values="; ".join(f"{o.value} {o.unit or ''}".strip() for o in obs),
                ),
                obs[:4],
                [(o.doc_id or "", f"{o.value} {o.unit or ''}".strip()) for o in obs],
            )
