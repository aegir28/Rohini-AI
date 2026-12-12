"""Stage 5, plain code: the rule engine. R01-R12, each with an id, a severity and a plain-language template.

Deterministic, unit-tested, and never a verdict: a rule states that two things in the records differ, or that something
expected is not in them. Wording never says a document or a person is wrong; it says what the records show and leaves
the question to a clinician."""

import re
from collections.abc import Sequence
from datetime import date, timedelta
from typing import cast

from app.casemodel import docmeta, labs
from app.casemodel.entities import (
    CaseModel,
    Discrepancy,
    Document,
    Entity,
    Gap,
    ImagingStudy,
    Observation,
    Severity,
)
from app.casemodel.i18n import Say, say
from app.casemodel.namematch import same_person
from app.casemodel.names import join_points, plain_list, plain_name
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
        ask: Say | None = None,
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
                ask=dict(ask) if ask else {},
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


_LONG_TERM = re.compile(
    r"diagnos|diabet|hypertens|blood pressure|thyroid|kidney disease|\bckd\b|asthma|copd|arthritis|cholesterol",
    re.I,
)


# ── R01 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r01_date_order(case: CaseModel, emit: _Emit) -> None:
    found = injury(case)
    if found is None:
        return
    when, tol, ev = found
    is_injury = getattr(ev, "event_type", "") == "injury"
    label = getattr(ev, "label", "") or ""
    if not is_injury and _LONG_TERM.search(label):
        return  # tests done before a long-term condition was diagnosed are how it gets diagnosed: never a conflict
    for doc in case.documents:
        d = _d(doc.doc_date)
        # A blood test (or any document) older than the problem is a baseline, not a conflict. What cannot be right is
        # an injury's own record dated before the injury, or a scan said to show the problem dated before it began.
        relevant = (
            doc.doc_type not in ("other", "lab") if is_injury else doc.doc_type in ("imaging_report", "image")
        )
        if d is not None and d < when - timedelta(days=tol) and relevant:
            name = plain_name(doc)
            emit.discrepancy(
                "R01",
                say(
                    "R01",
                    ("estimated" if tol else "x") if is_injury else "onset",
                    doc=name,
                    when=d.strftime("%d %b %Y"),
                    inj=when.strftime("%d %b %Y"),
                ),
                [doc, ev],
                [(name, d.isoformat()), ("Injury" if is_injury else "Problem began", when.isoformat())],
            )


# ── R02 ─────────────────────────────────────────────────────────────────────────────────────────────────
def _initials(name: str) -> str:
    return "".join(w[0] for w in re.findall(r"[A-Za-z]+", name)).lower()


def _mark_other_person(case: CaseModel, named: list[Document]) -> None:
    """When the papers carry names that cannot be the same person, results on the papers that do not carry the
    person's name are never reported as theirs. The person's name is the one on most of the named papers; with a tie
    nobody can tell, so every result on a named paper in the conflict is held back."""
    for o in case.observations:
        o.other_person = o.owner_unclear = False
    for doc in case.documents:
        doc.other_person = False
    groups: list[list[Document]] = []
    for d in named:
        for g in groups:
            if same_person(g[0].patient_name, d.patient_name):
                g.append(d)
                break
        else:
            groups.append([d])
    if len(groups) < 2:
        return
    groups.sort(key=len, reverse=True)
    if len(groups[0]) == len(groups[1]):
        # A tie: nobody can tell whose papers these are. The results stay listed beside the name alert, but none is
        # said to be the person's ("your blood pressure is raised") until they confirm.
        unclear = {d.id for g in groups for d in g}
        for o in case.observations:
            if o.doc_id in unclear:
                o.owner_unclear = True
        return
    main = groups[0]
    other_ids = {d.id for g in groups for d in g if g is not main}
    for o in case.observations:
        if o.doc_id in other_ids:
            o.other_person = True
    for doc in case.documents:
        if doc.id in other_ids:
            doc.other_person = True


def r02_identity(case: CaseModel, emit: _Emit) -> None:
    named = [d for d in case.documents if d.patient_name]
    unnamed = [
        d
        for d in case.documents
        if not d.patient_name and d.doc_type not in ("other", "symptoms", "timeline")
    ]
    for i, a in enumerate(named):
        for b in named[i + 1 :]:
            # Case, titles (Mr, Mrs, Dr, Master, Baby), spacing, a small spelling slip and an initial all still match.
            if not same_person(a.patient_name, b.patient_name):
                emit.discrepancy(
                    "R02",
                    say("R02", "conflict", a=a.patient_name or "", b=b.patient_name or ""),
                    [a, b],
                    [
                        (plain_name(a), a.patient_name or ""),
                        (plain_name(b), b.patient_name or ""),
                    ],
                    severity="high",
                )
    _mark_other_person(case, named)
    if named and unnamed:
        count = len(unnamed)
        said = say(
            "R02",
            "named",
            labels=plain_list(named),
            names=", ".join(sorted({n.patient_name or "" for n in named}, key=str.casefold)),
            n=str(count),
        )
        # "1 other document carries no name", "5 other documents carry no name": the plural follows the number
        plural = f"{count} other document{'s' if count != 1 else ''}"
        said = cast(Say, {k: str(v).replace(f"{count} other document(s)", plural) for k, v in said.items()})
        emit.discrepancy(
            "R02",
            said,
            [*named, *unnamed[:3]],
            [(plain_name(n), n.patient_name or "") for n in named]
            + [(plain_name(u), "no name") for u in unnamed[:3]],
        )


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
# "a thyroid antibody test advised": the test first, the verb after
_ORDER_AFTER = re.compile(
    r"(?:^|\b)(?:an?\s+|the\s+|some\s+)?(?P<t>[^.;\n,]{3,60}?)\s+(?:was\s+|were\s+)?(?:advised|requested|ordered|recommended)\b",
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
        blob = e.quote or e.label
        for m in [*_ORDER.finditer(blob), *_ORDER_AFTER.finditer(blob)]:
            # "a blood test and rest" names one test: the phrase stops at the next "and", "or" or verb of advice
            phrase = re.split(
                r"\s+(?:and|or|advised|requested|ordered|recommended)\s+", m.group("t").strip()
            )[0].strip()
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
                            ask=say("ASK", "result", what=phrase),
                        )
    del texts


# ── R06 ─────────────────────────────────────────────────────────────────────────────────────────────────
def r06_no_prescription(case: CaseModel, emit: _Emit) -> None:
    # A medicine read from ANY document that lists medicines (a prescription, a discharge summary) is in the records.
    has_rx = any(d.doc_type in ("prescription", "discharge") for d in case.documents) or any(
        m.has_prescription for m in case.medications
    )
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
            ask=say("ASK", "prescription"),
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
                            ("Image (AI observation)", join_points(img.findings[:2])),
                            ("Report", join_points(rep.findings[:2])),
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
        *((e, e.label) for e in case.events if e.event_type in ("injury", "onset")),
        *(
            (i, " ".join(f"{side} {i.body_part}" for side in i.laterality if i.body_part))
            for i in case.imaging
        ),
        *((i, " ".join(i.findings)) for i in case.imaging),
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
_FAHRENHEIT = frozenset({"f", "°f", "degf", "fahrenheit", "ºf"})


def _implausible(o: Observation) -> str | None:
    if o.value_num is None:
        return None
    inside = o.status == "normal"  # the laboratory's own printed range says it is normal
    if re.search(r"\btemp(?:erature)?\b", o.name, re.I):
        celsius = (
            (o.value_num - 32) * 5 / 9
            if labs.clean_unit(o.unit) in _FAHRENHEIT or (not o.unit and o.value_num > 45)
            else o.value_num
        )
        return None if 25 <= celsius <= 45 else "value"
    if labs.analyte_of(o.name) is not None:
        return labs.implausible(o.name, o.value_num, o.unit, inside)
    key = next((k for k in BOUNDS if k in o.name.lower()), None)
    if key is None or inside:
        return None
    lo, hi, units = BOUNDS[key]
    unit = (o.unit or "").lower().replace(" ", "")
    bad_unit = bool(unit) and not any(unit == u.replace(" ", "") for u in units)
    if o.value_num < lo or o.value_num > hi:
        return "value"
    return "unit" if bad_unit else None


def r09_impossible(case: CaseModel, emit: _Emit) -> None:
    for o in case.observations:
        why = _implausible(o)
        if why is None:
            continue
        if why == "value":
            o.implausible = True  # the report then says only that it may be a typing mistake, never "raised"
        emit.discrepancy(
            "R09",
            say(
                "R09",
                "x",
                name=o.name,
                value=f"{o.value or o.value_num} {o.unit or ''}".strip(),
                why="an unexpected unit" if why == "unit" else "a value outside what a person can have",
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
                # "No second study" is only true when a first one exists: with none at all, nothing is said here.
                if len(valid) == 1:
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
