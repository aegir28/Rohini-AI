"""Medicine checks from the reviewed clinical facts: only ever QUESTIONS for the doctor or pharmacist.

Looks at the medicines of one case and notices: two medicines of one kind (duplicate therapy, including a brand that
already holds a listed medicine), a written dose above the usual adult maximum for a day, two medicines that are worth
asking about together, a medicine with a caution for pregnancy, a child, an older person or the kidneys/liver the case
mentions, and an antibiotic written for a viral illness. Nothing here says to start, stop or change a medicine; the text is
always "Is it safe...", "Is it intended...". Pure code, registry-driven (registry/medicines.yaml `clinical`,
registry/interactions.yaml); an item the registry does not know is silently skipped."""

import re
from dataclasses import dataclass

from app.casemodel import registries
from app.casemodel.docmeta import demographics
from app.casemodel.entities import UNREADABLE, CaseModel, MedicationStatement
from app.casemodel.rxparse import per_day

_MG = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|µg|g)\b", re.I)
_VIRAL = re.compile(r"\b(viral|common cold|cold and cough|dengue|influenza|flu\b|covid)", re.I)
_PREG = re.compile(r"\b(pregnan|expecting|gestation|antenatal|lmp\b|trimester)", re.I)
_KIDNEY = re.compile(r"\b(kidney|renal|ckd|creatinine)\b", re.I)
_LIVER = re.compile(r"\b(liver|hepat|cirrho|jaundice|alt\b|sgpt)\b", re.I)


@dataclass(frozen=True)
class MedQuestion:
    key: str
    text: str
    evidence: list[str]
    kind: str  # duplicate | dose | interaction | caution | antibiotic
    safety: int = 3
    impact: int = 3


def _clin(key: str) -> dict:  # type: ignore[type-arg]
    c = registries.medicines()[key].get("clinical")
    return c if isinstance(c, dict) else {}


def _keys(case: CaseModel) -> list[tuple[MedicationStatement, str]]:
    out: list[tuple[MedicationStatement, str]] = []
    for m in case.medications:
        if m.name == UNREADABLE:
            continue
        key = registries.medicine_key(m.name)
        if key:
            out.append((m, key))
    return out


def _mg(dose: str | None) -> float | None:
    m = _MG.search(dose or "")
    if not m or "+" in (dose or "") or "/" in (dose or ""):
        return None
    v = float(m.group(1))
    u = m.group(2).lower()
    return v * 1000 if u == "g" else v / 1000 if u in ("mcg", "µg") else v


def _context(case: CaseModel) -> str:
    return " ".join(
        [
            *(c.name for c in case.conditions),
            *(s.name for s in case.symptoms),
            *(o.name for o in case.observations),
            *case.patient_concerns,
            *(e.quote or "" for e in case.entities()),
        ]
    )


def _held(m: MedicationStatement, key: str) -> list[str]:
    """The registry keys a written line holds: itself, or every member of a combination brand."""
    for brand, members in registries.brand_contains().items():
        if brand in m.name.lower():
            return list(members)
    return [key]


def check(case: CaseModel) -> list[MedQuestion]:
    out: list[MedQuestion] = []
    lines = [(m, k, _held(m, k)) for m, k in _keys(case)]
    if not lines:
        return out
    gen = registries.medicines()

    def gname(k: str) -> str:
        return str(gen[k]["generic"])

    # duplicate therapy: one group (or one medicine) held by two different lines
    owners: dict[str, dict[str, set[str]]] = {}  # group -> line id -> held names
    for m, _k, held in lines:
        for h in held:
            g = str(_clin(h).get("dup") or h)
            owners.setdefault(g, {}).setdefault(m.id, set()).add(gname(h))
    for g, by_line in owners.items():
        if len(by_line) > 1:
            names = sorted({n for ns in by_line.values() for n in ns})
            out.append(
                MedQuestion(
                    f"dup:{g}",
                    (
                        f"{names[0]} is in more than one of my medicines. Is it intended to take it twice, or is one enough?"
                        if len(names) == 1
                        else f"{' and '.join(names)} work in a similar way. Is it intended to take them together, or is one enough?"
                    ),
                    list(by_line),
                    "duplicate",
                    4,
                    4,
                )
            )
    ctx = _context(case)
    age, _sex = demographics(ctx)
    pregnant = bool(_PREG.search(ctx))
    child = age is not None and age < 12
    elderly = age is not None and age >= 65
    viral = bool(_VIRAL.search(ctx))
    flags = (
        ("kidney", bool(_KIDNEY.search(ctx)), "my kidneys"),
        ("liver", bool(_LIVER.search(ctx)), "my liver"),
        ("child", child, "a child of this age"),
        ("elderly", elderly, "an older person"),
    )
    for m, _k, held in lines:
        for h in held:
            c, n = _clin(h), gname(h)
            lim = c.get("dose") or {}
            mg, times = (_mg(m.dose), per_day(m.frequency)) if len(held) == 1 else (None, None)
            if mg and times and lim.get("day") and mg * times > lim["day"] and not child:
                out.append(
                    MedQuestion(
                        f"dose:{h}",
                        f"The {n} dose written adds up to more than the usual daily limit. Is this dose right for me?",
                        [m.id],
                        "dose",
                        4,
                        4,
                    )
                )
            if pregnant and c.get("preg") in ("avoid", "ask"):
                out.append(
                    MedQuestion(
                        f"caution:{h}:pregnancy",
                        f"I am pregnant. Is {n} safe for me and the baby?",
                        [m.id],
                        "caution",
                        4,
                        3,
                    )
                )
            for flag, on, label in flags:
                if on and c.get(flag):
                    out.append(
                        MedQuestion(
                            f"caution:{h}:{flag}",
                            f"Is {n} suitable with {label}?"
                            if flag in ("kidney", "liver")
                            else f"Is {n} suitable for {label}?",
                            [m.id],
                            "caution",
                            3,
                            3,
                        )
                    )
            if viral and c.get("antibiotic"):
                out.append(
                    MedQuestion(
                        f"antibiotic:{h}",
                        f"The diagnosis sounds like a viral illness. Is the antibiotic {n} needed?",
                        [m.id],
                        "antibiotic",
                        3,
                        3,
                    )
                )
    # interactions between two different lines
    done: set[frozenset[str]] = set()
    for p in registries.interactions():
        for i, (m1, _a, held1) in enumerate(lines):
            for m2, _b, held2 in lines[i + 1 :]:
                for h1 in held1:
                    for h2 in held2:
                        t1, t2 = set(_clin(h1).get("tags", [])), set(_clin(h2).get("tags", []))
                        hit = (p["a"] in t1 and p["b"] in t2) or (p["b"] in t1 and p["a"] in t2)
                        pair = frozenset((h1, h2))
                        if not hit or h1 == h2 or pair in done:
                            continue
                        done.add(pair)
                        n1, n2 = sorted((gname(h1), gname(h2)))
                        out.append(
                            MedQuestion(
                                f"inter:{'+'.join(sorted(pair))}",
                                f"Is it safe to take {n1} with {n2}? ({str(p['why']).capitalize()}.)",
                                [m1.id, m2.id],
                                "interaction",
                                4,
                                4,
                            )
                        )
    return out
