"""Deterministic medicine-safety rules: run BEFORE the Medication Safety specialist.

Every medicine is normalised to its active ingredients (registry/brand_ingredients.yaml, then registry/medicines.yaml
brands and generics), then four rule families from registry/medication_rules.yaml run: the same ingredient in more
than one medicine (with the total daily dose against the usual maximum), kidney rules by eGFR, high-risk medicines at
65 and over, and a short list of serious interactions. Each finding names its rule, the medicines, the evidence ids it
rests on and a severity, in wording the treating doctor can act on. The specialist is given the findings and may add
to them but never remove them (see `merge_into_review`). Rules and wording: reviewed: false (draft for doctor review).
Pure code, no model call."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from app.casemodel import registries
from app.casemodel.glossary import _load
from app.casemodel.rxparse import per_day

SEVERITY_ORDER = {"critical": 0, "high": 1, "moderate": 2, "low": 3}
_MG = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|µg|g)\b", re.I)
_EGFR = re.compile(r"\begfr\b|glomerular filtration", re.I)
_NUM = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)")


@dataclass(frozen=True)
class MedLine:
    """One written medicine as the case states it. `ref` is the evidence id (fact or entity id)."""

    ref: str
    name: str
    dose: str | None = None
    freq: str | None = None


@dataclass(frozen=True)
class Measure:
    value: float
    ref: str | None = None


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str  # critical | high | moderate
    text: str  # for the treating doctor
    medicines: list[str]  # names as written
    medicine_refs: list[str]  # evidence ids of the medicine lines
    evidence: list[str]  # every evidence id the finding rests on (medicines, eGFR, age)
    ingredients: list[str] = field(default_factory=list)
    reviewed: bool = False

    def key(self) -> str:
        return f"{self.rule_id}:{'+'.join(sorted(self.ingredients))}:{'+'.join(sorted(self.medicine_refs))}"

    def dump(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "text": self.text,
            "medicines": self.medicines,
            "medicine_refs": self.medicine_refs,
            "evidence": self.evidence,
            "ingredients": self.ingredients,
            "reviewed": self.reviewed,
        }


@lru_cache(maxsize=1)
def _brands() -> dict[str, Any]:
    return _load("brand_ingredients.yaml")


@lru_cache(maxsize=1)
def rules() -> dict[str, Any]:
    return _load("medication_rules.yaml")


@lru_cache(maxsize=1)
def _brand_rx() -> list[tuple[re.Pattern[str], int, dict[str, float]]]:
    out = []
    for name, parts in (_brands().get("brands") or {}).items():
        words = [re.escape(w) for w in re.split(r"[\s\-]+", str(name).lower()) if w]
        rx = re.compile(r"(?<![a-z0-9])" + r"[\s\-]?".join(words) + r"(?![a-z])", re.I)
        out.append((rx, len(str(name)), {str(k): float(v) for k, v in parts.items()}))
    return sorted(out, key=lambda t: -t[1])


@lru_cache(maxsize=1)
def _extra_rx() -> list[tuple[re.Pattern[str], str]]:
    names = [str(n) for n in _brands().get("extra_generics") or []]
    return [
        (re.compile(r"(?<![a-z])" + re.escape(n.replace("_", " ")) + r"(?![a-z])", re.I), n) for n in names
    ]


def _expand(key: str) -> list[str]:
    return list((_brands().get("combos") or {}).get(key) or [key])


def ingredients(name: str) -> dict[str, float | None]:
    """Active ingredients of a written medicine name -> strength per unit in mg when known (from the brand table)."""
    text = name.lower().replace("_", " ")
    for rx, _size, parts in _brand_rx():  # longest brand first
        if rx.search(text):
            return dict(parts)
    for brand, members in registries.brand_contains().items():
        if brand in text:
            return {i: None for m in members for i in _expand(m)}
    found: dict[str, float | None] = {}
    for key, entry in registries.medicines().items():
        if any(rx.search(text) for rx, _n in entry["_rx"]):
            for i in _expand(key):
                found[i] = None
    for rx, n in _extra_rx():
        if rx.search(text):
            found[n] = None
    if not found:
        slip = registries.medicine_key(name)  # one-letter slips ("Paracetmol")
        if slip:
            found = {i: None for i in _expand(slip)}
    # a combination key and its own ingredient both matched: keep the ingredients only
    return found


def _mg(dose: str | None) -> float | None:
    m = _MG.search(dose or "")
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower()
    return v * 1000 if u == "g" else v / 1000 if u in ("mcg", "µg") else v


def _members(group: str) -> set[str]:
    g = (rules().get("groups") or {}).get(group)
    if g is None:
        return {group}  # a plain ingredient
    out = set(g.get("members") or [])
    tags = set(g.get("tags") or [])
    if tags:
        for key, entry in registries.medicines().items():
            clin = entry.get("clinical") if isinstance(entry.get("clinical"), dict) else {}
            if tags & set(clin.get("tags") or []):
                out.update(_expand(key))
    return out


def _max_daily(ingredient: str) -> float | None:
    table = (rules().get("duplicate") or {}).get("max_daily_mg") or {}
    if ingredient in table:
        return float(table[ingredient])
    entry = registries.medicines().get(ingredient) or {}
    raw = entry.get("clinical")
    clin: dict[str, Any] = raw if isinstance(raw, dict) else {}
    day = (clin.get("dose") or {}).get("day")
    return float(day) if day else None


def _pretty(ingredient: str) -> str:
    entry = registries.medicines().get(ingredient)
    return str(entry["generic"]) if entry else ingredient.replace("_", " ").capitalize()


def _fmt(v: float) -> str:
    return f"{v:g}"


def check(lines: list[MedLine], egfr: Measure | None = None, age: Measure | None = None) -> list[Finding]:
    """All findings for one medicine list, most severe first. Unknown medicines are skipped silently."""
    r = rules()
    held = [(m, ingredients(m.name)) for m in lines if m.name]
    held = [(m, ing) for m, ing in held if ing]
    out: list[Finding] = []

    # 1) the same ingredient in more than one medicine
    d = r["duplicate"]
    by_ing: dict[str, list[tuple[MedLine, float | None]]] = {}
    for m, ing in held:
        for i, strength in ing.items():
            by_ing.setdefault(i, []).append((m, strength))
    for i, owners in sorted(by_ing.items()):
        refs = list(dict.fromkeys(m.ref for m, _s in owners))
        if len(refs) < 2:
            continue
        total: float | None = 0.0
        for m, strength in owners:
            single = len(ingredients(m.name)) == 1
            unit = (
                (_mg(m.dose) or strength) if single else strength
            )  # a written strength wins for a single medicine
            times = per_day(m.freq)
            if unit is None or times is None or total is None:
                total = None
            else:
                total += unit * times
        mx = _max_daily(i)
        over = total is not None and mx is not None and total > mx
        names = [m.name for m, _s in owners]
        text = d["text"].format(ingredient=_pretty(i), count=len(refs), medicines=", ".join(names))
        if total is not None and mx is not None:
            text += d["text_total"].format(ingredient=_pretty(i), total=_fmt(total), max=_fmt(mx))
        out.append(
            Finding(d["id"], d["severity_over_max"] if over else d["severity"], text, names, refs, refs, [i])
        )

    # 2) kidney rules by eGFR
    if egfr is not None:
        ev = [egfr.ref] if egfr.ref else []
        for rule in r.get("renal") or []:
            lo, hi = rule.get("egfr_from"), rule["egfr_below"]
            if not (egfr.value < hi and (lo is None or egfr.value >= lo)):
                continue
            wanted = _members(rule["group"]) if rule.get("group") else {rule["ingredient"]}
            for m, ing in held:
                hit = sorted(set(ing) & wanted)
                if hit:
                    text = rule["text"].format(medicine=m.name, egfr=_fmt(egfr.value))
                    out.append(
                        Finding(rule["id"], rule["severity"], text, [m.name], [m.ref], [m.ref, *ev], hit)
                    )

    # 3) high-risk medicines at 65 and over
    e = r.get("elderly") or {}
    if age is not None and e and age.value >= e["age_from"]:
        ev = [age.ref] if age.ref else []
        for m, ing in held:
            for i in sorted(set(ing) & set(e["medicines"])):
                text = e["text"].format(medicine=m.name, age=_fmt(age.value), why=e["medicines"][i])
                out.append(Finding(e["id"], e["severity"], text, [m.name], [m.ref], [m.ref, *ev], [i]))

    # 4) serious interactions between two different medicines
    seen: set[tuple[str, str, str]] = set()
    for rule in r.get("interactions") or []:
        a, b = _members(rule["a"]), _members(rule["b"])
        for x, (m1, _i1) in enumerate(held):
            for m2, _i2 in held[x + 1 :]:
                if m1.ref == m2.ref:
                    continue
                for p, q in ((m1, m2), (m2, m1)):
                    ip, iq = ingredients(p.name), ingredients(q.name)
                    ha, hb = sorted(set(ip) & a), sorted(set(iq) & b)
                    k = (rule["id"], *sorted((p.ref, q.ref)))
                    if ha and hb and k not in seen:
                        seen.add(k)
                        text = rule["text"].format(a=p.name, b=q.name)
                        out.append(
                            Finding(
                                rule["id"],
                                rule["severity"],
                                text,
                                [p.name, q.name],
                                [p.ref, q.ref],
                                [p.ref, q.ref],
                                ha + hb,
                            )
                        )
    return sorted(out, key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.rule_id, f.key()))


# ---- adapters --------------------------------------------------------------------------------------------------


def egfr_from(items: list[tuple[str, str | None, str | None, str | None]]) -> Measure | None:
    """(name, value, ref, date) results -> the newest readable eGFR."""
    best: tuple[str, Measure] | None = None
    for name, value, ref, date in items:
        if not _EGFR.search(name or ""):
            continue
        m = _NUM.search(value or "")
        if not m:
            continue
        cand = (date or "", Measure(float(m.group(1)), ref))
        if best is None or cand[0] >= best[0]:
            best = cand
    return best[1] if best else None


def from_case_v1(case: Any) -> list[Finding]:
    """For the orchestration CaseV1 (the specialist's input)."""
    lines = [
        MedLine(m.fact_ref, m.name, m.dose, m.freq)
        for m in case.medications
        if (m.status or "active") == "active"
    ]
    egfr = egfr_from([(i.name, i.value, i.fact_ref, i.date) for i in case.investigations.labs])
    age = Measure(float(case.demographics.age), None) if case.demographics else None
    return check(lines, egfr, age)


def from_case_model(case: Any, age: float | None) -> list[Finding]:
    """For the plain-code CaseModel (the report)."""
    from app.casemodel.entities import UNREADABLE

    lines = [MedLine(m.id, m.name, m.dose, m.frequency) for m in case.medications if m.name != UNREADABLE]
    egfr = egfr_from([(o.name, o.value, o.id, o.date) for o in case.observations if not o.unreadable])
    return check(lines, egfr, Measure(age, None) if age is not None else None)


# ---- the specialist may add, never remove ------------------------------------------------------------------------

_KIND = {"MED-DUP": "possible_duplication", "MED-INT": "possible_interaction"}


def prompt_block(findings: list[Finding]) -> str:
    if not findings:
        return "(no rule finding for this medicine list)"
    rows = [
        f"- [{f.rule_id}] ({f.severity}) {f.text} | medicines: {', '.join(f.medicines)} | evidence: {', '.join(f.evidence)}"
        for f in findings
    ]
    return (
        "These findings come from fixed rules and are already in the report. Keep every one of them as a concern "
        "(cite its rule id in the statement); you may add others, but never remove or contradict these.\n"
        + "\n".join(rows)
    )


def merge_into_review(review: dict[str, Any], findings: list[Finding]) -> dict[str, Any]:
    """Adds every rule finding the review does not already carry (by rule id + medicines) as a concern.
    Concerns the model wrote are kept as they are."""
    meds = review.get("medicines") or []
    by_ref: dict[str, str] = {}
    for entry in meds:
        for ref in entry.get("fact_refs") or []:
            by_ref.setdefault(ref, entry["id"])
    concerns = list(review.get("concerns") or [])
    have = {
        (
            c["statement"].split("]")[0].lstrip("[") if c["statement"].startswith("[") else "",
            frozenset(c.get("medication_ids") or []),
        )
        for c in concerns
    }
    for n, f in enumerate(findings, 1):
        ids = [by_ref[r] for r in f.medicine_refs if r in by_ref]
        if not ids:
            continue  # the review lists no entry for these medicines: nothing to attach the concern to
        if (f.rule_id, frozenset(ids)) in have or any(
            f.rule_id in c["statement"] and set(ids) <= set(c.get("medication_ids") or []) for c in concerns
        ):
            continue
        concerns.append(
            {
                "id": f"rule_{n}_{f.rule_id.lower().replace('-', '_')}",
                "kind": _KIND.get(f.rule_id.rsplit("-", 1)[0], "other"),
                "statement": f"[{f.rule_id}] {f.text}",
                "basis": "patient_record",
                "medication_ids": ids,
                "fact_refs": [e for e in f.evidence if e],
                "source_ids": [],
            }
        )
    return {**review, "concerns": concerns}
