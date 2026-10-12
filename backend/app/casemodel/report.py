"""Stage 12, plain code: the report JSON (`case_report.v3`). The page is generated from this one document.

Every claim is an item with its source entity ids (`evidence`); a badge says when it is an AI observation, the person's
own report, or uncertain. Text that a rule wrote is carried in four registers (`en`, `simple`, `hi`, `hinglish`);
anything else is English in every register and the page says so. No file-export key exists anywhere in the document."""

import re
from datetime import date
from typing import Any

from app.casemodel import docmeta
from app.casemodel.entities import UNREADABLE, CaseModel, Entity
from app.casemodel.guard import enforce, find_red_flags
from app.casemodel.i18n import DISCLAIMER, EMERGENCY, LABELS, LANGS, Say
from app.casemodel.packs import RulePack
from app.casemodel.questions import SECOND_OPINION_OPENER, build_questions
from app.casemodel.second_opinion import build_second_opinion, doctor_view
from app.casemodel.viz import select_visuals

SCHEMA = "case_report.v3"

_SEEK_HELP: Say = {
    "en": "Seek urgent care for chest pain, trouble breathing, heavy bleeding that does not stop, fainting, "
    "sudden weakness or numbness, a very high fever, or if the area turns pale, blue or cold. Otherwise, contact your "
    "doctor if things are getting worse instead of better.",
    "simple": "Get help right away for chest pain, trouble breathing, bleeding that will not stop, fainting, sudden "
    "weakness or numbness, a very high fever, or if the area turns pale, blue or cold. Tell your doctor if things get "
    "worse instead of better.",
    "hi": "सीने में दर्द, साँस लेने में तकलीफ़, न रुकने वाला खून, बेहोशी, अचानक कमज़ोरी या सुन्नपन, बहुत तेज़ बुखार, या "
    "उस जगह के पीला, नीला या ठंडा पड़ने पर तुरंत मदद लें। हालत सुधरने के बजाय बिगड़े तो डॉक्टर को बताएँ।",
    "hinglish": "Seene mein dard, saans lene mein takleef, na rukne wala khoon, behoshi, achanak kamzori ya sunnpan, bahut "
    "tez bukhar, ya us jagah ke peela, neela ya thanda padne par turant madad lein. Haalat sudharne ke bajay bigde to "
    "doctor ko batayein.",
}


def t4(en: str, translations: Say | None = None) -> dict[str, str]:
    """A text in the four registers. Without a translation the English is repeated and `translated` is False."""
    if translations is None:
        return {"en": en, "simple": en, "hi": en, "hinglish": en, "translated": False}  # type: ignore[dict-item]
    return {**{k: translations[k] for k in LANGS}, "translated": True}  # type: ignore[literal-required, dict-item]


def _texts(text: str, texts: dict[str, str]) -> dict[str, Any]:
    if not texts:
        return t4(text)
    return {"en": text, **{k: texts.get(k, text) for k in LANGS if k != "en"}, "translated": True}


def _date(iso: str | None) -> str | None:
    try:
        return date.fromisoformat(iso).strftime("%d %b %Y") if iso else None
    except ValueError:
        return iso


def _item(ent_ids: list[str], text: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"text": text, "evidence": list(dict.fromkeys(ent_ids)), "badge": None, **extra}


def _evidence_map(report: dict[str, Any], case: CaseModel) -> dict[str, Any]:
    wanted: set[str] = set()

    def collect(v: Any) -> None:
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("evidence", "evidence_ids", "entity_ids"):
                    wanted.update(i for i in x if isinstance(i, str))
                else:
                    collect(x)
        elif isinstance(v, list):
            for x in v:
                collect(x)

    collect({k: v for k, v in report.items() if k != "evidence_map"})
    ents = case.by_id()
    # a derived entity (rule output) points at its inputs: show those, too
    for i in list(wanted):
        parent = ents.get(i)
        if parent is not None and hasattr(parent, "related"):
            wanted.update(parent.related)
    out: dict[str, Any] = {}
    for i in sorted(wanted):
        e: Entity | None = ents.get(i)
        if e is None:
            continue
        doc = case.doc(e.doc_id)
        out[i] = {
            "kind": e.kind,
            "source": e.source,
            "doc_id": e.doc_id,
            "doc_label": (doc.title or doc.doc_type.replace("_", " ")) if doc else None,
            "page": e.page,
            "bbox": list(e.bbox) if e.bbox else None,
            "quote": e.quote,
            "confidence": round(e.confidence, 2),
            "extractor": e.extractor,
        }
    return out


def _area(text: str) -> str:
    parts = docmeta.laterality_of_parts(text)
    return next(iter(sorted(parts)), "general") if parts else "general"


def build_report(
    case: CaseModel,
    packs: list[RulePack] | None = None,
    source_text: str = "",
) -> dict[str, Any]:
    """The checked report for one case. `case` must already have been through `run_rules`."""
    so = build_second_opinion(case, packs)
    questions = build_questions(case, packs)
    visuals = select_visuals(case)
    flags = find_red_flags(case)
    synthetic = any(a.flag == "synthetic_label" for a in case.authenticity)

    summary: list[dict[str, Any]] = []
    for c in case.conditions[:3]:
        summary.append(_item([c.id], t4(f"Records mention: {c.name}.")))
    for s in case.symptoms[:3]:
        summary.append(_item([s.id], t4(f"Reported symptom: {s.name}.")))
    if case.discrepancies or case.gaps:
        ids = [d.id for d in case.discrepancies if d.rule_id != "R11"][:3] + [g.id for g in case.gaps][:3]
        n_d = sum(1 for d in case.discrepancies if d.rule_id != "R11")
        if ids:
            summary.append(
                _item(
                    ids,
                    t4(
                        f"The records contain {n_d} point(s) where two things differ and {len(case.gaps)} thing(s) "
                        "that are not in them. They are listed below as things to ask about."
                    ),
                )
            )

    alerts = [
        _item(
            [d.id, *d.related],
            _texts(d.text, d.texts),
            severity=d.severity,
            rule=d.rule_id,
            side_by_side=[{"where": w, "says": s} for w, s in d.side_by_side],
        )
        for d in case.discrepancies
        if d.rule_id != "R11"
    ]
    authenticity = [
        _item([d.id, *d.related], _texts(d.text, d.texts), severity=d.severity, rule=d.rule_id)
        for d in case.discrepancies
        if d.rule_id == "R11"
    ]

    timeline = [
        _item(
            [e.id],
            t4(e.label),
            date=e.date,
            date_label=_date(e.date),
            precision=e.date_precision,
            event_type=e.event_type,
        )
        for e in sorted((e for e in case.events if e.date), key=lambda e: e.date or "")
    ]

    areas: dict[str, list[dict[str, Any]]] = {}
    for c in case.conditions:
        areas.setdefault(_area(c.name), []).append(
            _item([c.id], t4(c.name), certainty=c.certainty, kind="condition")
        )
    for s in case.symptoms:
        areas.setdefault(_area(s.name), []).append(_item([s.id], t4(s.name), kind="symptom"))
    for p in case.procedures:
        areas.setdefault(_area(p.name), []).append(_item([p.id], t4(p.name), kind="procedure"))
    findings = [
        {"area": area, "items": items}
        for area, items in sorted(areas.items(), key=lambda kv: kv[0] == "general")
    ]
    # `findings` is a list of areas for the page; the guard walks flat claim lists, so a flat copy is kept too
    findings_flat = [it for a in findings for it in a["items"]]

    images = [
        _item(
            [img.id],
            t4(f"{img.modality} image" + (f" ({img.body_part})" if img.body_part else "")),
            modality=img.modality,
            checklist=[c.model_dump() for c in img.checklist],
            observations=list(img.findings[:4]),
            views=img.views,
        )
        for img in case.imaging
        if img.is_image
    ]
    reports = [
        _item(
            [s.id],
            t4("; ".join(s.findings[:3]) or f"{s.modality} report"),
            modality=s.modality,
            date=s.study_date,
        )
        for s in case.imaging
        if not s.is_image
    ]

    labs = [
        _item(
            [o.id],
            t4(f"{o.name}: {o.value or ''} {o.unit or ''}".strip()),
            status=o.status,
            reference_range=o.reference_range,
            date=o.date,
            category=o.category,
        )
        for o in case.observations
    ]
    medicines = [
        _item(
            [m.id],
            t4(
                ("Medicine name unreadable" if m.name == UNREADABLE else m.name)
                + (f" {m.dose}" if m.dose else "")
            ),
            dose=m.dose,
            frequency=m.frequency,
            has_prescription=m.has_prescription,
            effect=m.user_reported_effect,
        )
        for m in case.medications
    ]
    tests = [
        _item([g.id, *g.related], _texts(g.text, g.texts), status="not_done")
        for g in case.gaps
        if g.rule_id == "R05"
    ] + [
        _item([s.id], t4(f"{s.modality} {'image' if s.is_image else 'report'} present"), status="done")
        for s in case.imaging
    ]
    anchor = case.conditions[0].id if case.conditions else (case.events[0].id if case.events else "")
    usual = [
        _item(
            [anchor] if anchor else [],
            t4(f"{u.topic}. Usual practice: {u.usual}"),
            topic=u.topic,
            usual=u.usual,
            records_show=u.records_show,
            question=u.question,
            reviewed=u.reviewed,
        )
        for u in so.usual_practice
    ]
    gaps = [
        _item([g.id, *g.related], _texts(g.text, g.texts), severity=g.severity, why=g.why_it_matters)
        for g in case.gaps
    ]

    def qlist(audience: str) -> list[dict[str, Any]]:
        return [
            {
                "id": q.id,
                "text": q.text,
                "evidence": q.evidence_ids,
                "trigger": q.trigger,
                "score": q.score,
                "badge": None,
            }
            for q in questions
            if q.audience == audience
        ]

    report: dict[str, Any] = {
        "schema_version": SCHEMA,
        "case_id": case.case_id,
        "synthetic": synthetic,
        "banner": "Demo / Prototype - do not upload real medical information",
        "urgent": {
            "show": bool(flags),
            "text": dict(EMERGENCY) if flags else None,
            "evidence": flags,
        },
        "authenticity": authenticity,
        "summary": summary,
        "alerts": alerts,
        "timeline": timeline,
        "findings": findings_flat,
        "findings_by_area": findings,
        "images": images,
        "image_reports": reports,
        "labs": labs,
        "medicines": medicines,
        "tests": tests,
        "usual_practice": usual,
        "specialist": {
            "who": [{"who": s.who, "why": s.why, "reviewed": s.reviewed} for s in so.specialists],
            "bring": so.bring,
        },
        "gaps": gaps,
        "questions": {
            "current": qlist("current_doctor"),
            "second": qlist("second_opinion_doctor"),
            "second_opener": SECOND_OPINION_OPENER,
        },
        "seek_help": t4(_SEEK_HELP["en"], _SEEK_HELP),
        "disclaimer": t4(DISCLAIMER["en"], DISCLAIMER),
        "visuals": [v.model_dump(mode="json") for v in visuals],
        "doctor_view": doctor_view(case, so),
        "pack_note": so.pack_note,
        "labels": LABELS,
        "section_order": [
            "summary",
            "alerts",
            "timeline",
            "findings",
            "images",
            "labs",
            "medicines",
            "tests",
            "usual_practice",
            "specialist",
            "gaps",
            "questions",
            "seek_help",
            "disclaimer",
        ],
        "protection": {
            "file_output": "none",
            "watermark": True,
            "cache_control": "no-store",
        },
    }
    report = enforce(report, case, source_text)
    report["evidence_map"] = _evidence_map(report, case)
    return report


_ = re  # re is kept for report text helpers added with new sections
