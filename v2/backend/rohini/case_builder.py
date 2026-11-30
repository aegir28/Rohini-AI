"""Case Builder (code only): merge duplicates, timeline, trends with unit normalisation, medicine list, conflicts.
Writes Timeline / Trend / Medicine / Conflict (single-writer: case_builder). Never edits facts."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from . import units
from .schemas import CaseRecord, Conflict, Fact, Medicine, TimelineEvent, Trend, TrendPoint, make_id

REL_TOL = 0.02


@dataclass
class BuildReport:
    duplicate_groups: list[list[str]] = field(default_factory=list)   # fact ids that say the same thing
    conflicts: int = 0
    unit_conversion_failures: list[str] = field(default_factory=list)


def _live_facts(record: CaseRecord) -> list[Fact]:
    return [f for f in record.facts if f.status != "rejected" and "@v" not in f.id]


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= REL_TOL * max(abs(a), abs(b), 1e-9)


def dup_key(f: Fact) -> tuple:
    v = units.to_float(f.value)
    if f.kind == "lab_value" and v is not None:
        cv, cu, ok = units.convert(f.name, v, f.unit)
        return (f.kind, units.canonical_name(f.name), round(cv, 3), cu, f.date)
    return (f.kind, units.canonical_name(f.name), (f.value or "").strip().lower(),
            (f.extra.get("dose", "") if f.kind == "medicine" else ""), f.date)


def build_case(record: CaseRecord) -> BuildReport:
    rep = BuildReport()
    facts = _live_facts(record)

    # ---- duplicates (kept as groups; facts themselves are untouched, both sources stay citable)
    groups: dict[tuple, list[Fact]] = defaultdict(list)
    for f in facts:
        groups[dup_key(f)].append(f)
    rep.duplicate_groups = [[x.id for x in g] for g in groups.values() if len(g) > 1]
    reps = [g[0] for g in groups.values()]  # one representative per distinct statement

    # ---- timeline
    by_date: dict[str, list[Fact]] = defaultdict(list)
    for f in reps:
        if f.date:
            by_date[f.date].append(f)
    events = []
    for d in sorted(by_date):
        fs = by_date[d]
        kinds: dict[str, int] = defaultdict(int)
        for f in fs:
            kinds[f.kind] += 1
        label = ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))
        events.append(TimelineEvent(id=make_id("tl", d, *[f.id for f in fs]), date=d,
                                    fact_ids=[f.id for f in fs], label=label))
    record.write("timeline", events, "case_builder")

    # ---- trends (unit-normalised)
    by_measure: dict[str, list[Fact]] = defaultdict(list)
    for f in reps:
        if f.kind == "lab_value" and units.to_float(f.value) is not None:
            by_measure[units.canonical_name(f.name)].append(f)
    trends = []
    for m, fs in sorted(by_measure.items()):
        pts, normalised = [], True
        for f in sorted(fs, key=lambda x: (x.date or "9999", x.id)):
            v = units.to_float(f.value)
            cv, cu, ok = units.convert(f.name, v, f.unit)
            if not ok:
                normalised = False
                rep.unit_conversion_failures.append(f.id)
            pts.append(TrendPoint(date=f.date, value=round(cv, 4), unit=cu, fact_id=f.id))
        units_seen = {p.unit for p in pts}
        if len(units_seen) > 1:
            normalised = False
        dated = [p for p in pts if p.date]
        if len(dated) < 2 or not normalised:
            direction = "single"
        else:
            a, b = dated[0].value, dated[-1].value
            direction = "flat" if _same(a, b) else ("up" if b > a else "down")
        trends.append(Trend(id=make_id("tr", m, *[p.fact_id for p in pts]), measure=m, points=pts,
                            direction=direction, unit_normalised=normalised))
    record.write("trends", trends, "case_builder")

    # ---- medicines (merge by normalised name)
    meds_by_name: dict[str, list[Fact]] = defaultdict(list)
    for f in facts:
        if f.kind == "medicine":
            meds_by_name[f.name.strip().lower()].append(f)
    allergies = [f for f in facts if f.kind == "allergy"]
    conflicts: list[Conflict] = []
    meds = []
    for name, fs in sorted(meds_by_name.items()):
        doses = {(f.extra.get("dose") or f.value or "").replace(" ", "").lower() for f in fs} - {""}
        freqs = {(f.extra.get("frequency") or "").lower() for f in fs} - {""}
        dated = sorted({f.date for f in fs if f.date})
        cids: list[str] = []
        # same medicine, different dose/frequency on the same date (or an undated source) = conflict
        if len(doses) > 1 or len(freqs) > 1:
            same_day = defaultdict(set)
            for f in fs:
                same_day[f.date].add(((f.extra.get("dose") or "").replace(" ", "").lower(),
                                      (f.extra.get("frequency") or "").lower()))
            if any(len(v) > 1 for v in same_day.values()) or (None in same_day and len(doses) > 1):
                c = Conflict(id=make_id("cf", "med", name, *[f.id for f in fs]), type="medicine",
                             fact_ids=[f.id for f in fs],
                             description=f"{fs[0].name} is listed with different doses or frequencies "
                                         f"({', '.join(sorted(doses | freqs))}) at the same time.")
                conflicts.append(c)
                cids.append(c.id)
        for al in allergies:
            if name.split()[0] in al.name.lower():
                c = Conflict(id=make_id("cf", "allergy", name, al.id), type="medicine",
                             fact_ids=[al.id] + [f.id for f in fs],
                             description=f"{fs[0].name} is listed as a medicine and also matches a listed allergy.")
                conflicts.append(c)
                cids.append(c.id)
        last = sorted(fs, key=lambda x: (x.date or "", x.id))[-1]
        meds.append(Medicine(id=make_id("med", name), name_as_written=fs[0].name, normalised_name=name,
                             dose=last.extra.get("dose") or last.value, frequency=last.extra.get("frequency"),
                             start_date=dated[0] if dated else None, fact_ids=[f.id for f in fs], conflicts=cids))
    record.write("medicines", meds, "case_builder")

    # ---- value conflicts: same analyte, same date, different values (after unit normalisation)
    by_md: dict[tuple, list[tuple[Fact, float]]] = defaultdict(list)
    for f in reps:
        v = units.to_float(f.value) if f.kind == "lab_value" else None
        if v is not None and f.date:
            cv, cu, ok = units.convert(f.name, v, f.unit)
            if ok:
                by_md[(units.canonical_name(f.name), f.date)].append((f, cv))
    for (m, d), items in sorted(by_md.items()):
        if len(items) > 1 and any(not _same(items[0][1], x[1]) for x in items[1:]):
            conflicts.append(Conflict(
                id=make_id("cf", "val", m, d, *[f.id for f, _ in items]), type="value",
                fact_ids=[f.id for f, _ in items],
                description=f"{items[0][0].name} on {d} is reported with different values in different places."))

    # ---- date conflicts: same result statement reported with different dates in different documents
    by_stmt: dict[tuple, list[Fact]] = defaultdict(list)
    for f in facts:
        if f.kind == "lab_value" and f.date:
            v = units.to_float(f.value)
            if v is not None:
                cv, cu, ok = units.convert(f.name, v, f.unit)
                by_stmt[(units.canonical_name(f.name), round(cv, 3))].append(f)
    for (m, _v), fs in sorted(by_stmt.items(), key=lambda kv: str(kv[0])):
        docs = {x.source_refs[0].document_id for x in fs if x.source_refs}
        dates = {x.date for x in fs}
        if len(docs) > 1 and len(dates) > 1:
            conflicts.append(Conflict(
                id=make_id("cf", "date", m, *[f.id for f in fs]), type="date", fact_ids=[f.id for f in fs],
                description=f"The same {fs[0].name} result is shown with different dates ({', '.join(sorted(dates))})."))

    # ---- diagnosis conflicts: negation, or different type of the same condition
    dxs = [f for f in facts if f.kind == "diagnosis"]
    def _core(t: str) -> str:
        return re.sub(r"\b(no|not|without|negative for|absence of|ruled out)\b", "", t.lower()).strip()
    def _neg(t: str) -> bool:
        return bool(re.search(r"\b(no|not|without|negative for|absence of|ruled out)\b", t.lower()))
    def _type(t: str) -> str | None:
        m = re.search(r"\btype\s*(1|2|i{1,2})\b", t.lower())
        return {"i": "1", "ii": "2"}.get(m.group(1), m.group(1)) if m else None
    for i, a in enumerate(dxs):
        for b in dxs[i + 1:]:
            if _core(a.name) == _core(b.name) and _neg(a.name) != _neg(b.name):
                conflicts.append(Conflict(id=make_id("cf", "dx", a.id, b.id), type="diagnosis", fact_ids=[a.id, b.id],
                                          description=f"One place says '{a.name}' and another says '{b.name}'."))
            elif (_type(a.name) and _type(b.name) and _type(a.name) != _type(b.name)
                  and re.sub(r"type\s*\w+", "", a.name.lower()).strip() == re.sub(r"type\s*\w+", "", b.name.lower()).strip()):
                conflicts.append(Conflict(id=make_id("cf", "dx", a.id, b.id), type="diagnosis", fact_ids=[a.id, b.id],
                                          description=f"Different types are written: '{a.name}' and '{b.name}'."))
    record.write("conflicts", conflicts, "case_builder")
    rep.conflicts = len(conflicts)
    return rep
