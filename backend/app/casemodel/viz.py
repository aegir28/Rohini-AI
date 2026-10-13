"""Stage 9 (chart selection), plain code: which visuals this case supports, chosen from the SHAPE of the data.

A model never writes chart code or numbers. This module computes every number and every title/takeaway from validated
entities; the frontend renders the spec with tested components. Rules: fewer than 3 dated points is no trend chart; at
most 6 visuals; every spec carries a text alternative; red is reserved for out-of-range values and conflicts."""

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.casemodel.entities import CaseModel, Observation
from app.casemodel.names import join_points, plain_name, short_points

VizType = Literal[
    "range_bullets",
    "trend_line",
    "swimlane_timeline",
    "med_gantt",
    "symptom_line",
    "body_map",
    "image_viewer",
    "compare_slider",
    "conflict_cards",
    "status_checklist",
    "donut",
    "bar_compare",
]
MAX_VISUALS = 6
MIN_TREND_POINTS = 3


class VizSeries(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_ids: list[str]
    label: str


class VizSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    viz_id: str
    type: VizType
    title: str
    takeaway: str
    series: list[VizSeries] = Field(default_factory=list)
    reference_band: tuple[float, float] | None = None
    unit: str | None = None
    priority: int = 3
    alt_text: str
    data: dict[str, Any] = Field(default_factory=dict)
    # Title and takeaway in the other registers, filled by the translation step for Hindi / Hinglish reports.
    i18n: dict[str, dict[str, str]] = Field(default_factory=dict)


_BODY_PARTS = {
    "finger": "hand",
    "thumb": "hand",
    "hand": "hand",
    "wrist": "wrist",
    "forearm": "forearm",
    "elbow": "elbow",
    "arm": "arm",
    "shoulder": "shoulder",
    "hip": "hip",
    "thigh": "thigh",
    "knee": "knee",
    "leg": "leg",
    "ankle": "ankle",
    "foot": "foot",
    "toe": "foot",
    "chest": "chest",
    "rib": "chest",
    "spine": "back",
    "neck": "neck",
    "head": "head",
    "skull": "head",
    "jaw": "head",
}


def select_visuals(case: CaseModel) -> list[VizSpec]:
    specs: list[VizSpec] = []
    n = 0

    def vid() -> str:
        nonlocal n
        n += 1
        return f"v{n}"

    specs += _conflicts(case, vid)
    specs += _timeline(case, vid)
    specs += _range_bullets(case, vid)
    specs += _trends(case, vid)
    specs += _images(case, vid)
    specs += _checklist(case, vid)
    specs += _body_map(case, vid)
    specs += _gantt(case, vid)
    specs += _symptoms(case, vid)
    specs += _compare(case, vid)
    specs += _donut(case, vid)
    specs += _bars(case, vid)
    specs.sort(key=lambda s: s.priority)  # stable: spec order inside a priority is kept
    return specs[:MAX_VISUALS]


def _flag(o: Observation) -> str:
    return {"low": "below range", "high": "above range", "normal": "in range"}.get(
        o.status, "not classifiable"
    )


def _range_bullets(case: CaseModel, vid: Any) -> list[VizSpec]:
    by_date: dict[str, list[Observation]] = {}
    for o in case.observations:
        if o.category == "lab" and o.date and o.value_num is not None:
            by_date.setdefault(o.date, []).append(o)
    out: list[VizSpec] = []
    for when, obs in sorted(by_date.items(), reverse=True):
        if len(obs) < 3:
            continue
        # abnormal first, then not classifiable, then normal; a stable order inside each group
        order = {"low": 0, "high": 0, "not_classifiable": 1, "no_range": 2, "normal": 3}
        obs = sorted(obs, key=lambda o: order.get(o.status, 3))
        outside = [o for o in obs if o.status in ("low", "high")]
        unclassified = [o for o in obs if o.status in ("not_classifiable", "no_range")]
        takeaway = (
            f"{len(outside)} of {len(obs)} results are outside the laboratory's printed range: "
            + ", ".join(o.name for o in outside)
            + "."
            if outside
            else f"All {len(obs) - len(unclassified)} results with a printed range are within it"
            + (
                f"; {len(unclassified)} cannot be classified ({', '.join(o.name for o in unclassified)})."
                if unclassified
                else "."
            )
        )
        out.append(
            VizSpec(
                viz_id=vid(),
                type="range_bullets",
                title=f"Laboratory results on {when}",
                takeaway=takeaway,
                series=[VizSeries(entity_ids=[o.id for o in obs], label="Results")],
                priority=2,
                alt_text="; ".join(f"{o.name} {o.value} {o.unit or ''} ({_flag(o)})".strip() for o in obs),
                data={
                    "date": when,
                    "rows": [
                        {
                            "id": o.id,
                            "name": o.name,
                            "value": o.value_num,
                            "unit": o.unit,
                            "low": o.range_low,
                            "high": o.range_high,
                            "status": o.status,
                        }
                        for o in obs
                    ],
                },
            )
        )
        break  # one board per report: the most recent date with enough results
    return out


def _trends(case: CaseModel, vid: Any) -> list[VizSpec]:
    series: dict[tuple[str, str], list[Observation]] = {}
    for o in case.observations:
        if o.value_num is not None and o.date and o.category in ("lab", "vital"):
            series.setdefault((o.name.lower().strip(), (o.unit or "").lower()), []).append(o)
    out: list[VizSpec] = []
    for (_name, _unit), obs in sorted(series.items(), key=lambda kv: -len(kv[1])):
        by_day = {o.date: o for o in obs}
        if len(by_day) < MIN_TREND_POINTS:
            continue
        pts = sorted(by_day.values(), key=lambda o: o.date or "")
        band = None
        if pts[-1].range_low is not None and pts[-1].range_high is not None:
            band = (pts[-1].range_low, pts[-1].range_high)
        first, last = pts[0], pts[-1]
        direction = (
            "rose"
            if (last.value_num or 0) > (first.value_num or 0)
            else ("fell" if (last.value_num or 0) < (first.value_num or 0) else "did not change")
        )
        out.append(
            VizSpec(
                viz_id=vid(),
                type="trend_line",
                title=f"{pts[0].name} over time",
                takeaway=f"{pts[0].name} {direction} from {first.value} to {last.value} {last.unit or ''} between "
                f"{first.date} and {last.date}.".replace("  ", " "),
                series=[VizSeries(entity_ids=[o.id for o in pts], label=pts[0].name)],
                reference_band=band,
                unit=pts[0].unit,
                priority=2,
                alt_text="; ".join(f"{o.date}: {o.value} {o.unit or ''}".strip() for o in pts),
                data={
                    "points": [
                        {"id": o.id, "date": o.date, "value": o.value_num, "status": o.status} for o in pts
                    ]
                },
            )
        )
        if len(out) == 2:
            break
    return out


def _timeline(case: CaseModel, vid: Any) -> list[VizSpec]:
    items: list[dict[str, Any]] = []
    for e in case.events:
        if e.date:
            items.append(
                {
                    "id": e.id,
                    "lane": "Events",
                    "date": e.date,
                    "label": e.label,
                    "precision": e.date_precision,
                    "tolerance_days": e.tolerance_days,
                    "source": e.source,
                }
            )
    for d in case.documents:
        if d.doc_date and d.doc_type in (
            "lab",
            "imaging_report",
            "image",
            "prescription",
            "discharge",
            "note",
        ):
            lane = "Imaging" if d.doc_type in ("imaging_report", "image") else "Tests and notes"
            items.append(
                {
                    "id": d.id,
                    "lane": lane,
                    "date": d.doc_date,
                    "label": plain_name(d).removeprefix("your "),
                    "precision": "day",
                    "tolerance_days": 0,
                    "source": d.source,
                }
            )
    for m in case.medications:
        if m.start_date:
            items.append(
                {
                    "id": m.id,
                    "lane": "Medicines",
                    "date": m.start_date,
                    "label": f"Start: {m.name}",
                    "precision": "day",
                    "tolerance_days": 0,
                    "source": m.source,
                }
            )
    for s in case.symptoms:
        if s.onset and len(s.onset) == 10 and s.onset[4] == "-":
            items.append(
                {
                    "id": s.id,
                    "lane": "Symptoms",
                    "date": s.onset,
                    "label": s.name,
                    "precision": "day",
                    "tolerance_days": 0,
                    "source": s.source,
                }
            )
    if len({i["date"] for i in items}) < 3:
        return []
    items.sort(key=lambda i: i["date"])
    conflicts = [d.id for d in case.discrepancies if d.rule_id in ("R01", "R04")]
    related = {r for d in case.discrepancies if d.rule_id in ("R01", "R04") for r in d.related}
    for i in items:
        i["conflict"] = i["id"] in related
    return [
        VizSpec(
            viz_id=vid(),
            type="swimlane_timeline",
            title="Timeline of the case",
            takeaway=f"{len(items)} dated items from {items[0]['date']} to {items[-1]['date']}"
            + (f"; {len(related)} sit on a date that conflicts with another record." if related else "."),
            series=[VizSeries(entity_ids=[i["id"] for i in items], label="Dated items")],
            priority=1,
            alt_text="; ".join(f"{i['date']}: {i['label']}" for i in items),
            data={"items": items, "lanes": sorted({i["lane"] for i in items}), "conflict_rules": conflicts},
        )
    ]


def _conflicts(case: CaseModel, vid: Any) -> list[VizSpec]:
    real = [d for d in case.discrepancies if d.rule_id not in ("R11",)]
    if not real:
        return []
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    real.sort(key=lambda d: order[d.severity])
    return [
        VizSpec(
            viz_id=vid(),
            type="conflict_cards",
            title="Where the records do not agree",
            takeaway=f"{len(real)} point(s) where documents differ. Each is a question for a clinician, not a conclusion.",
            series=[VizSeries(entity_ids=[d.id for d in real], label="Differences")],
            priority=1,
            alt_text=join_points([d.text for d in real]),
            data={
                "cards": [
                    {
                        "id": d.id,
                        "rule_id": d.rule_id,
                        "severity": d.severity,
                        "text": d.text,
                    }
                    for d in real
                ]
            },
        )
    ]


def _images(case: CaseModel, vid: Any) -> list[VizSpec]:
    out: list[VizSpec] = []
    for img in [s for s in case.imaging if s.is_image][:3]:
        points = short_points(img.findings)
        out.append(
            VizSpec(
                viz_id=vid(),
                type="image_viewer",
                title=f"{img.modality} image with AI observations",
                takeaway="AI observation, needs clinician confirmation: it shows how the image appears, not what caused it.",
                series=[VizSeries(entity_ids=[img.id], label=img.modality)],
                priority=2,
                alt_text=". ".join(points) or "No observations were recorded for this image.",
                data={
                    "doc_id": img.doc_id,
                    "observations": [{"text": t, "bbox": None} for t in points],
                    "checklist": [c.model_dump() for c in img.checklist],
                },
            )
        )
    return out


def _checklist(case: CaseModel, vid: Any) -> list[VizSpec]:
    rows = [
        {"id": g.id, "item": g.text, "status": "not found", "why": g.why_it_matters}
        for g in case.gaps
        if g.rule_id in ("R05", "R10")
    ]
    for i in case.imaging:
        if not i.is_image:
            rows.insert(
                0,
                {
                    "id": i.id,
                    "item": f"{i.modality} report ({i.study_date or 'undated'})",
                    "status": "in records",
                    "why": "",
                },
            )
    if len(rows) < 2:
        return []
    missing = sum(r["status"] == "not found" for r in rows)
    return [
        VizSpec(
            viz_id=vid(),
            type="status_checklist",
            title="Tests and follow-up: found and not found",
            takeaway=f"{missing} expected item(s) were not found in the records.",
            series=[VizSeries(entity_ids=[r["id"] for r in rows], label="Items")],
            priority=3,
            alt_text="; ".join(f"{r['item']}: {r['status']}" for r in rows),
            data={"rows": rows},
        )
    ]


_CENTRE = {"head", "chest", "neck", "back"}  # one body part: it has no left or right


def _where(p: dict[str, Any]) -> str:
    """ "right hand", "head" or "hand (side not stated)": never "both head"."""
    if p["region"] in _CENTRE:
        return str(p["region"])
    if p["side"] == "both":
        return f"{p['region']} (side not stated)"
    return f"{p['side']} {p['region']}"


def _body_map(case: CaseModel, vid: Any) -> list[VizSpec]:
    parts: dict[str, dict[str, Any]] = {}
    for ent_id, text, laterality in [
        *((c.id, c.name, c.laterality) for c in case.conditions),
        *((s.id, s.name, []) for s in case.symptoms),
        *(
            (i.id, " ".join([i.body_part or "", *i.findings[:1]]), i.laterality)
            for i in case.imaging
            if not i.is_image
        ),
    ]:
        low = text.lower()
        for word, region in _BODY_PARTS.items():
            if word in low:
                side = (
                    "right"
                    if "right" in low or "right" in laterality
                    else ("left" if "left" in low or "left" in laterality else "both")
                )
                slot = parts.setdefault(
                    f"{side}:{region}", {"region": region, "side": side, "entity_ids": [], "labels": []}
                )
                slot["entity_ids"].append(ent_id)
                slot["labels"].append(text[:60])
                break
    for key in [k for k in parts if k.startswith("both:")]:
        region = key.split(":", 1)[1]
        if f"right:{region}" in parts or f"left:{region}" in parts:
            parts[next(k for k in (f"right:{region}", f"left:{region}") if k in parts)]["entity_ids"] += (
                parts[key]["entity_ids"]
            )
            del parts[key]
    # a body picture only helps when a document or an injury points to the place; a headache or a cough in a
    # fever case is a symptom, not a place
    symptom_ids = {s.id for s in case.symptoms}
    if not parts or all(set(p["entity_ids"]) <= symptom_ids for p in parts.values()):
        return []
    return [
        VizSpec(
            viz_id=vid(),
            type="body_map",
            title="Where on the body the records point",
            takeaway=f"{len(parts)} area(s) mentioned: " + ", ".join(_where(p) for p in parts.values()) + ".",
            series=[
                VizSeries(
                    entity_ids=sorted({e for p in parts.values() for e in p["entity_ids"]}), label="Areas"
                )
            ],
            priority=3,
            alt_text="Areas named in the records: " + ", ".join(_where(p) for p in parts.values()),
            data={"areas": list(parts.values())},
        )
    ]


def _gantt(case: CaseModel, vid: Any) -> list[VizSpec]:
    meds = [m for m in case.medications if m.start_date]
    if not meds:
        return []
    return [
        VizSpec(
            viz_id=vid(),
            type="med_gantt",
            title="Medicine courses",
            takeaway=f"{len(meds)} medicine(s) with a stated start date.",
            series=[VizSeries(entity_ids=[m.id for m in meds], label="Medicines")],
            priority=3,
            alt_text="; ".join(
                f"{m.name}: from {m.start_date}" + (f" to {m.end_date}" if m.end_date else " (no end stated)")
                for m in meds
            ),
            data={
                "rows": [
                    {"id": m.id, "name": m.name, "start": m.start_date, "end": m.end_date, "dose": m.dose}
                    for m in meds
                ]
            },
        )
    ]


def _symptoms(case: CaseModel, vid: Any) -> list[VizSpec]:
    pts = [s for s in case.symptoms if s.severity is not None and s.onset and len(s.onset) == 10]
    if len({s.onset for s in pts}) < MIN_TREND_POINTS:
        return []
    pts.sort(key=lambda s: s.onset or "")
    return [
        VizSpec(
            viz_id=vid(),
            type="symptom_line",
            title="Symptom severity over time (0-10, as reported)",
            takeaway=f"Reported severity went from {pts[0].severity} to {pts[-1].severity}.",
            series=[VizSeries(entity_ids=[s.id for s in pts], label="Severity")],
            priority=3,
            alt_text="; ".join(f"{s.onset}: {s.severity}/10" for s in pts),
            data={
                "points": [{"id": s.id, "date": s.onset, "value": s.severity, "name": s.name} for s in pts]
            },
        )
    ]


def _compare(case: CaseModel, vid: Any) -> list[VizSpec]:
    photos = [i for i in case.imaging if i.is_image and i.modality == "photo" and i.study_date]
    if len(photos) < 2:
        return []
    photos.sort(key=lambda p: p.study_date or "")
    return [
        VizSpec(
            viz_id=vid(),
            type="compare_slider",
            title="Photos over time",
            takeaway=f"Earliest photo {photos[0].study_date}, latest {photos[-1].study_date}.",
            series=[VizSeries(entity_ids=[photos[0].id, photos[-1].id], label="Before and after")],
            priority=3,
            alt_text=f"Two photos, {photos[0].study_date} and {photos[-1].study_date}, to compare.",
            data={"before_doc": photos[0].doc_id, "after_doc": photos[-1].doc_id},
        )
    ]


def _donut(case: CaseModel, vid: Any) -> list[VizSpec]:
    """Parts of a whole: the laboratory results split by status. Only when there are at least four results AND at
    least two different statuses; a single slice is not a chart."""
    labs = [o for o in case.observations if o.category == "lab"]
    if len(labs) < 4:
        return []
    groups: dict[str, list[Observation]] = {}
    for o in labs:
        groups.setdefault(o.status, []).append(o)
    if len(groups) < 2:
        return []
    total = len(labs)
    order = ("normal", "low", "high", "not_classifiable", "no_range")
    parts = [
        {
            "label": k.replace("_", " "),
            "status": k,
            "count": len(groups[k]),
            "pct": round(100 * len(groups[k]) / total, 1),
            "entity_ids": [o.id for o in groups[k]],
        }
        for k in order
        if k in groups
    ]
    normal = len(groups.get("normal", []))
    return [
        VizSpec(
            viz_id=vid(),
            type="donut",
            title="Blood and other lab results",
            takeaway=f"{normal} of {total} results are in the normal range.",
            series=[VizSeries(entity_ids=[o.id for o in labs], label="Results")],
            priority=4,
            alt_text="; ".join(f"{p['label']}: {p['count']} ({p['pct']}%)" for p in parts),
            data={"parts": parts, "total": total},
        )
    ]


_INT = re.compile(r"\d+")


def _bars(case: CaseModel, vid: Any) -> list[VizSpec]:
    """Compare a few values side by side: view counts a report and an image disagree on (R03), and two results for
    the same test on the same day (R12). Nothing else is a bar chart."""
    out: list[VizSpec] = []
    for d in case.discrepancies:
        if d.rule_id == "R03" and len(d.side_by_side) >= 2:
            found = [_INT.search(v) for _, v in d.side_by_side[:2]]
            nums = [int(m.group(0)) for m in found if m is not None]
            if len(nums) == 2:
                bars = [
                    {"id": f"{d.id}_{i}", "label": where, "value": n, "entity_ids": [d.id, *d.related]}
                    for i, ((where, _), n) in enumerate(zip(d.side_by_side[:2], nums, strict=True))
                ]
                out.append(
                    VizSpec(
                        viz_id=vid(),
                        type="bar_compare",
                        title="Views: report and picture",
                        takeaway=f"The report lists {bars[0]['value']} views; the picture shows {bars[1]['value']}.",
                        series=[VizSeries(entity_ids=[d.id], label="Views")],
                        priority=2,
                        alt_text="; ".join(f"{b['label']}: {b['value']} views" for b in bars),
                        data={"bars": bars, "unit": "views"},
                    )
                )
        if d.rule_id == "R12" and len(d.related) >= 2:
            obs = [o for o in case.observations if o.id in d.related and o.value_num is not None]
            if len(obs) >= 2:
                bars = [
                    {
                        "id": o.id,
                        "label": plain_name(doc).removeprefix("your ")
                        if (doc := case.doc(o.doc_id))
                        else o.name,
                        "value": o.value_num,
                        "entity_ids": [o.id, d.id],
                    }
                    for o in obs[:4]
                ]
                out.append(
                    VizSpec(
                        viz_id=vid(),
                        type="bar_compare",
                        title=f"{obs[0].name}: two results on one day",
                        takeaway=f"{obs[0].name} has different numbers on {obs[0].date}.",
                        series=[VizSeries(entity_ids=[o.id for o in obs], label=obs[0].name)],
                        unit=obs[0].unit,
                        priority=2,
                        alt_text="; ".join(f"{o.value} {o.unit or ''}".strip() for o in obs),
                        data={"bars": bars, "unit": obs[0].unit or ""},
                    )
                )
    return out[:2]
