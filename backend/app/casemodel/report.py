"""Stage 12, plain code: the report JSON (`case_report.v3`). The page is generated from this one document.

Every claim is an item with its source entity ids (`evidence`); a badge says when it is an AI observation, the person's
own report, or uncertain. Text that a rule wrote is carried in four registers (`en`, `simple`, `hi`, `hinglish`);
anything else is English in every register and the page says so. No file-export key exists anywhere in the document."""

import re
from datetime import date
from typing import Any, cast

from app.casemodel import (
    brief,
    cards,
    completeness,
    consistency,
    dangersigns,
    docmeta,
    explain,
    grounding,
    ledger,
    mainfindings,
    profiles,
    quality,
    registries,
    sections,
    voice,
)
from app.casemodel.advice import Advice, Suggestion, build_advice
from app.casemodel.dates import day_month
from app.casemodel.entities import UNREADABLE, CaseModel, Entity
from app.casemodel.guard import enforce, find_red_flags
from app.casemodel.i18n import CARDS, DISCLAIMER, EMERGENCY, LABELS, LANGS, SHORT, Say, short
from app.casemodel.namematch import same_person
from app.casemodel.names import join_points, plain_name, scrub_tree, short_points
from app.casemodel.packs import RulePack
from app.casemodel.questions import SECOND_OPINION_OPENER, build_questions
from app.casemodel.requests import record_requests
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


def _verify_whole(report: dict[str, Any], case: CaseModel, source_text: str) -> list[quality.Fix]:
    """The fact ledger, the consistency check and the completeness check, in that order. A checker that fails is logged
    and skipped: it never fails the report, and a mismatch it cannot fix removes the line from the default view."""
    fixes: list[quality.Fix] = []
    try:
        led = ledger.build_ledger(case, source_text)
        report["ledger"] = led.dump()  # taken out by the pipeline stage and stored apart; never shown
        fixes.append(
            quality.Fix("ledger", "ledger", ", ".join(f"{k}={v}" for k, v in sorted(led.counts().items())))
        )
        fixes += ledger.enforce(report, led)
        fixes += consistency.repair(report, case, led)
        fixes += completeness.repair(report, case, led)
        for v in consistency.contradictions(report, case, led):
            fixes.append(quality.Fix("contradiction_left", v.section, v.code))
            if v.section == "in_short":  # a line that still disagrees with the data is not shown
                report["in_short"] = [
                    ln
                    for ln in report.get("in_short") or []
                    if not re.search(
                        r"results? (?:needs?|need) attention|has \d+ medicine", ln["text"].get("en", "")
                    )
                ]
    # broad on purpose: translation or build trouble falls back to English; never fails the report
    except Exception as exc:
        fixes.append(quality.Fix("checker_error", "verify", type(exc).__name__))
    return fixes


def seek_help_for(types: list[str]) -> Say:
    """The urgent-help text for THIS kind of case (registry/red_flags.yaml): a fever case never shows chest-pain advice."""
    signs = registries.urgent_signs(types)[:6]
    listed = "; ".join(signs)
    en = f"Get urgent help right away if you notice: {listed}. Otherwise, tell your doctor if things get worse instead of better."
    extras = registries.urgent_extras(types)
    if extras:
        en = f"{en} {' '.join(extras)}"
    return {"en": en, "simple": en, "hi": en, "hinglish": en}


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
            "doc_label": plain_name(doc) if doc else None,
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


def _cards(case: CaseModel, adv: Advice) -> list[dict[str, Any]]:
    """The top row of the dashboard: main problem, status, items to discuss, tests pending."""
    real = [d for d in case.discrepancies if d.rule_id != "R11"]
    issues = [d for d in real if d.severity in ("high", "medium")]
    discuss_ids = [e for d in real for e in (d.id, *d.related)] + [
        e for g in case.gaps for e in (g.id, *g.related)
    ]
    pending = [g for g in case.gaps if g.rule_id == "R05"]
    tests_raised = [x for x in adv.suggestions if x.kind == "test"]
    problem = case.conditions[0] if case.conditions else None
    issue_names = list(dict.fromkeys(_RULE_LABEL.get(d.rule_id, "Point to check") for d in issues))
    discuss_names = list(
        dict.fromkeys(
            [_RULE_LABEL.get(d.rule_id, "Point to check") for d in real]
            + [_RULE_LABEL.get(g.rule_id, "Missing item") for g in case.gaps]
        )
    )
    # "Tests pending" are only tests a document says were ordered; a suggestion is a thing to ask about instead
    pending_names = list(dict.fromkeys(_RULE_LABEL.get(g.rule_id, "Test") for g in pending))
    discuss_names = list(
        dict.fromkeys(
            discuss_names
            + [x.name for x in adv.suggestions if x.next_step and x.name]
            + [x.name for x in tests_raised if x.name]
            + [_RULE_LABEL.get(g.rule_id, "Follow-up") for g in case.gaps if g.rule_id == "R10"]
        )
    )
    return [
        {
            "id": "problem",
            "label": t4(CARDS["problem"]["en"], CARDS["problem"]),
            "value": problem.name if problem else None,
            "hint": None,
            "tone": "neutral",
            "entity_ids": [problem.id] if problem else [c.id for c in case.symptoms[:3]],
            "items": [],
        },
        {
            "id": "status",
            "label": t4(CARDS["status"]["en"], CARDS["status"]),
            "value": t4(CARDS["status_check"]["en"], CARDS["status_check"])
            if issues or tests_raised
            else t4(CARDS["status_ok"]["en"], CARDS["status_ok"]),
            "hint": t4(*_pair(short("hint_status", x=str(len(issues) + len(tests_raised)))))
            if issues or tests_raised
            else None,
            "tone": "attention" if issues or tests_raised else "good",
            "entity_ids": [e for d in issues for e in (d.id, *d.related)]
            + [e for x in tests_raised for e in x.evidence],
            "items": issue_names,
        },
        {
            "id": "discuss",
            "label": t4(CARDS["discuss"]["en"], CARDS["discuss"]),
            "value": str(len(discuss_names)),
            "hint": t4(*_pair(CARDS["hint_discuss"])),
            "tone": "attention" if discuss_names else "good",
            "entity_ids": discuss_ids + [e for x in adv.suggestions if x.next_step for e in x.evidence],
            "items": discuss_names,
        },
        {
            "id": "tests",
            "label": t4(CARDS["tests"]["en"], CARDS["tests"]),
            "value": str(len(pending_names)),
            "hint": t4(*_pair(CARDS["hint_tests"])),
            "tone": "attention" if pending_names else "good",
            "entity_ids": [e for g in pending for e in (g.id, *g.related)],
            "items": pending_names,
        },
    ]


def _pair(say: Say) -> tuple[str, Say]:
    return say["en"], say


_BULLET_ORDER = (
    "R01",
    "R02",
    "R03",
    "R06",
    "FOLLOWUP",
    "LABS_OK",
    "LABS_UNCLEAR",
    "R04",
    "R05",
    "R07",
    "R08",
    "R09",
    "R12",
)


def _words(text: str, n: int = 5) -> str:
    parts = text.split()
    return " ".join(parts[:n]) + ("..." if len(parts) > n else "")


_DURATION_TAIL = re.compile(r"\s*\b(?:for|since|from|about|around)\b.*$", re.I)
_RULE_LABEL = {
    "R01": "Date order",
    "R02": "Names on documents",
    "R03": "Number of views",
    "R04": "Report and picture dates",
    "R05": "A test result that is not in the records",
    "R06": "Prescription",
    "R07": "Picture and report",
    "R08": "Left or right side",
    "R09": "A value to repeat",
    "R10": "Follow-up",
    "R12": "Two different values",
}


def _symptom_names(case: CaseModel, limit: int = 6) -> list[str]:
    """The person's main symptoms, each named once ("fever on and off", not "fever on and off for about 2 weeks")."""
    out: list[str] = []
    seen: list[set[str]] = []
    for s in sorted(case.symptoms, key=lambda s: -len(s.name)):
        name = _DURATION_TAIL.sub("", s.name).strip(" .,;")
        key = quality.stems(name)
        if name and not any(key <= k or k <= key for k in seen):
            seen.append(key)
            out.append(name[0].lower() + name[1:] if not name[:2].isupper() else name)
    return out[:limit]


def _bullets(
    case: CaseModel, adv: Advice, dangers: list[dangersigns.Danger] | None = None
) -> list[dict[str, Any]]:
    """At most seven one-line points in simple words, most important first, each with the entities it rests on and
    the items it counts (a count always names what it counts)."""
    cand: dict[str, tuple[Say, list[str], list[str]]] = {}
    for d in sorted(case.discrepancies, key=lambda d: (d.severity, "different names" not in d.text)):
        if d.rule_id == "R11" or d.rule_id not in SHORT or d.rule_id in cand:
            continue
        params: dict[str, str] = {}
        if d.rule_id == "R03":
            nums = [re.search(r"\d+", v) for _, v in d.side_by_side[:2]]
            if len(nums) < 2 or not all(nums):
                continue
            first, second = nums[0], nums[1]
            assert first is not None and second is not None  # `all(nums)` above
            params = {"a": first.group(0), "b": second.group(0)}
        key = (
            "R01_onset"
            if d.rule_id == "R01" and "before the problem began" in d.text
            else "R02_other"
            if d.rule_id == "R02" and "different names" in d.text
            else d.rule_id
        )
        cand[d.rule_id] = (short(key, **params), [d.id, *d.related], [])
    for g in case.gaps:
        if g.rule_id in ("R05", "R06") and g.rule_id not in cand:
            cand[g.rule_id] = (short(g.rule_id), [g.id, *g.related], [])
    follow = [g for g in case.gaps if g.rule_id == "R10"]
    if follow:
        g = follow[0]
        if re.search(r"second|follow-?up (?:x-?ray|scan)", g.text, re.I):
            say = short("no_followup")
        elif len(g.text.split()) <= 18:
            say = cast(
                Say, {**{k: g.texts.get(k, g.text) for k in ("simple", "hi", "hinglish")}, "en": g.text}
            )
        else:
            say = None
        if say is not None:
            cand["FOLLOWUP"] = (say, [g.id, *g.related[:3]], [])
    labs = cards.latest_labs(case)  # the one list the summary, the details and the cards all count
    classified = [o for o in labs if cards.test_status(o) != "not_judged" and o.status != "not_classifiable"]
    if len(classified) >= 3:
        normal = [o for o in classified if cards.test_status(o) in ("normal", "negative")]
        cand["LABS_OK"] = (
            short("labs_ok", a=str(len(normal)), b=str(len(classified))),
            [o.id for o in classified],
            [explain._short(o.name) for o in normal],
        )
    unclear = [o for o in labs if o.status == "not_classifiable"]
    if unclear:
        cand["LABS_UNCLEAR"] = (short("labs_unclear", x=unclear[0].name), [unclear[0].id], [unclear[0].name])
    for o in [
        o for o in classified if cards.test_status(o) not in ("normal", "negative") and not o.owner_unclear
    ][:2]:
        word = "raised" if o.status == "high" or cards.test_status(o) == "positive" else "low"
        nm = explain._short(o.name)
        line = f"{nm} is {word}: {o.value} {o.unit or ''}".strip()
        cand[f"ODD_{o.id}"] = (
            {"en": line + ".", "simple": line + ".", "hi": line + ".", "hinglish": line + "."},
            [o.id],
            [nm],
        )
    if adv.day_of_illness and adv.onset:
        line = (
            f"Today is day {adv.day_of_illness} of your illness (it started around {day_month(adv.onset)})."
            if adv.anchor_is_today or adv.day_anchor is None
            else f"Your latest record ({day_month(adv.day_anchor)}) was day {adv.day_of_illness} of the illness,"
            f" which began around {day_month(adv.onset)}."
        )
        cand["DAY"] = ({"en": line, "simple": line, "hi": line, "hinglish": line}, adv.onset_evidence, [])
    meds = [m for m in case.medications if m.name != "UNREADABLE" and m.has_prescription]
    if meds:
        names_m = [m.name for m in meds]
        line = f"The prescription lists {len(meds)} medicine{'s' if len(meds) != 1 else ''}: {', '.join(names_m)}."
        cand["RX"] = (
            {"en": line, "simple": line, "hi": line, "hinglish": line},
            [m.id for m in meds],
            names_m,
        )
    # The main findings lead: what the scan report found, a test moving the same way every time, a note the report
    # contradicts. A test with a trend line is not repeated as a single "raised" value.
    trends = mainfindings.trend_findings(case)
    for dg in dangers or []:
        cand[dg.key] = (
            {"en": dg.bullet, "simple": dg.bullet, "hi": dg.bullet_hi, "hinglish": dg.bullet},
            dg.evidence,
            [],
        )
    conflict = mainfindings.history_vs_report(case)
    scan = mainfindings.scan_finding(case)
    if conflict is not None and scan is not None and set(scan.evidence) <= set(conflict.evidence):
        scan = None  # the disagreement already quotes that report
    for f in [*trends, conflict, scan]:
        if f is not None and f.key not in cand:
            cand[f.key] = (cast(Say, f.say()), f.evidence, f.items)
    trended = {f.test for f in trends if f.test}
    for k in [k for k in cand if k.startswith("ODD_")]:
        if cand[k][2] and cand[k][2][0].lower() in trended:
            del cand[k]
    order = (
        *(dg.key for dg in dangers or []),
        "CONFLICT",
        "SCAN",
        "TREND",
        *_BULLET_ORDER,
        "RX",
        "DAY",
        *[k for k in cand if k.startswith("ODD_")],
    )
    out = [
        _item(ids, t4(*_pair(say)), items=items)
        for key in order
        if key in cand
        for say, ids, items in [cand[key]]
    ]
    names = _symptom_names(case)
    if len(out) < 7 and names:
        out.append(
            _item(
                [s.id for s in case.symptoms[:6]],
                t4(*_pair(short("symptoms", x=", ".join(names)))),
                items=names,
            )
        )
    return out[:7]


def _texts_of(item: dict[str, Any]) -> str:
    t = item.get("text")
    return str(t.get("en", "")) if isinstance(t, dict) else str(t or "")


def _quality(
    report: dict[str, Any], case: CaseModel, adv: Advice, interim_notes: dict[str, Any]
) -> tuple[dict[str, Any], list[quality.Fix]]:
    """The final quality check (see quality.py): what it can correct it corrects, and it says what it did."""
    docs = case.documents
    # A name alert is false only when every named paper can be the same person. Two papers of "Meera K" and two of
    # "Sunita D" are a real conflict: each name matching its own twin must not hide it.
    named_docs = [d for d in docs if d.patient_name]
    all_same = all(same_person(a.patient_name, b.patient_name) for a in named_docs for b in named_docs)
    same_name = {d.id for d in named_docs} if all_same and len(named_docs) > 1 else set()
    present = {n for o in case.observations for n in {o.name.lower(), explain._short(o.name).lower()}}
    report, fixes = quality.check_report(
        report,
        red_flags_neuro=adv.red_flags_neuro,
        has_imaging_study=bool(case.imaging),
        prescription_present=any(d.doc_type in ("prescription", "discharge") for d in docs)
        or any(m.has_prescription for m in case.medications),
        present_tests=present,
        normal_obs_ids={o.id for o in case.observations if o.status == "normal"},
        same_name_obs_ids=same_name,
    )
    for audience in ("current", "second"):
        keep = []
        for q in report["questions"][audience]:
            bad = quality.question_problems(q["text"])
            if bad:
                fixes.append(quality.Fix(bad[0], "questions", f"a {audience} question broke a rule"))
            else:
                keep.append(q)
        report["questions"][audience] = keep
    not_relevant = interim_notes.get("not_relevant") or []
    if not_relevant:
        for section in ("gaps", "tests"):
            kept = [
                x
                for x in report.get(section, [])
                if not any(t and t in _texts_of(x).lower() for t in not_relevant)
            ]
            if len(kept) != len(report.get(section, [])):
                fixes.append(
                    quality.Fix(
                        "not_relevant_to_case", section, "the Interim Doctor judged an item not relevant"
                    )
                )
            report[section] = kept
    return report, fixes


def _interim_hints(
    interim: dict[str, Any] | None, adv: Advice, case: CaseModel | None = None
) -> dict[str, Any]:
    """What the Interim Doctor (the independent assessment) added, kept only when the whole case supports it:
    who to see first (neurology only with a red-flag sign) and the topics it judged not relevant to this case."""
    out: dict[str, Any] = {
        "see_first": None,
        "not_relevant": [],
        "questions": set(),
        "conditions": None,
        "case_types": None,
    }
    if not interim:
        return out
    out["conditions"] = [c for c in interim.get("conditions", []) if isinstance(c, dict)][:8] or None
    out["case_types"] = [str(t) for t in interim.get("case_types", []) if isinstance(t, str)][:3] or None
    who = str(interim.get("see_first") or "").strip()
    if who and (not quality.NEURO.search(who) or adv.red_flags_neuro):
        out["see_first"] = who[:80]
    out["not_relevant"] = [str(t).lower() for t in interim.get("not_relevant", []) if isinstance(t, str)][:12]
    # Tests the Interim Doctor raised: kept only when the case supports them (neurology or brain imaging needs a
    # red-flag sign; any other test has to name something this case has) and never one already raised.
    have = {s.id for s in adv.suggestions} | {s.name.lower() for s in adv.suggestions}
    words = (
        quality.stems(
            " ".join(o.name for o in case.observations)
            + " "
            + " ".join(s.name for s in case.symptoms)
            + " "
            + " ".join(c.name for c in case.conditions)
        )
        if case
        else set()
    )
    for t in interim.get("tests", []):
        name = str(t.get("name", "")).strip()[:60]
        if not name or name.lower() in have or (quality.NEURO.search(name) and not adv.red_flags_neuro):
            continue
        if case is not None and not (quality.stems(name + " " + str(t.get("reason", ""))) & words):
            continue
        sid = "interim_" + re.sub(r"\W+", "_", name.lower())[:30]
        adv.suggestions.append(
            Suggestion(
                sid,
                "test",
                f"Ask about {name[0].lower() + name[1:]}.",
                f"Should I have {('an' if name[0].lower() in 'aeiou' else 'a')} {name[0].lower() + name[1:]}?",
                None,
                [x.id for x in (case.symptoms[:2] if case else [])],
                ["named by the Interim Doctor", "supported by the case"],
                name,
            )
        )
        have.add(name.lower())
    return out


def _own_records(case: CaseModel) -> CaseModel:
    """The case as the report speaks of it: results on papers that carry another person's name (rule R02) are left
    out of every "your result" line, count, chart and question. The name alert itself stays, so the person sees why."""
    other = {o.id for o in case.observations if o.other_person}
    if not other:
        return case
    return case.model_copy(
        update={
            "observations": [o for o in case.observations if o.id not in other],
            "discrepancies": [
                d for d in case.discrepancies if d.rule_id == "R02" or not any(r in other for r in d.related)
            ],
            "gaps": [g for g in case.gaps if not any(r in other for r in g.related)],
        }
    )


def build_report(
    case: CaseModel,
    packs: list[RulePack] | None = None,
    source_text: str = "",
    lang: str = "en",
    today: date | None = None,
    interim: dict[str, Any] | None = None,
    relation: str | None = None,
) -> dict[str, Any]:
    """The checked report for one case. `case` must already have been through `run_rules`.
    `lang` is the language the person chose for this case (en, hi, hinglish); the report carries it."""
    today = today or date.today()
    case = _own_records(case)
    so = build_second_opinion(case, packs)
    adv = build_advice(case, today)
    interim_notes = _interim_hints(interim, adv, case)
    kinds = profiles.detect(case, interim_notes.get("case_types"), source_text)
    # no gap that does not belong to this kind of case (an ECG is not a gap in a fever case)
    case.gaps = [g for g in case.gaps if g.rule_id != "R10" or registries.gap_is_relevant(kinds, g.text)]
    questions = build_questions(
        case,
        packs,
        adv,
        today,
        interim_notes["questions"],
        urgent=[(dg.question, dg.evidence) for dg in dangersigns.find(case, source_text)],
    )
    if (
        voice.subject_for(relation) is not None
    ):  # a case about a family member: the questions speak about them
        questions = [
            q.model_copy(update={"text": voice.to_patient_voice(q.text, relation)}) for q in questions
        ]
    visuals = select_visuals(case)
    flags = find_red_flags(case)
    dangers = dangersigns.find(case, source_text)
    alerts_first = [_item(dg.evidence, t4(dg.alert), severity="high", rule=dg.key) for dg in dangers]
    synthetic = any(a.flag == "synthetic_label" for a in case.authenticity)

    summary: list[dict[str, Any]] = []
    for c in case.conditions[:3]:
        summary.append(_item([c.id], t4(f"Records mention: {c.name}.")))
    for s in case.symptoms[:6]:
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
            t4(
                (img.modality if img.modality == "photo" else f"{img.modality} image")
                + (f" ({img.body_part})" if img.body_part else "")
            ),
            modality=img.modality,
            checklist=[c.model_dump() for c in img.checklist],
            observations=short_points(img.findings),
            views=img.views,
        )
        for img in case.imaging
        if img.is_image
    ]
    reports = [
        _item(
            [s.id],
            t4(join_points(s.findings[:3]) or f"{s.modality} report"),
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
                "i18n": {},
            }
            for q in questions
            if q.audience == audience
        ]

    under = [
        _item(b["evidence"], t4(str(b["text"])), title=b["title"], items=b["items"], block=b["id"])  # type: ignore[arg-type]
        for b in explain.understanding(case, adv, today)
    ]
    anchor_id = (
        [c.id for c in case.conditions[:1]]
        or [x.id for x in case.symptoms[:1]]
        or [d.id for d in case.documents[:1]]
    )
    see_first = interim_notes["see_first"] or adv.see_first
    next_steps: list[dict[str, Any]] = []
    if see_first:
        why = adv.see_first_why if see_first == adv.see_first else ""
        next_steps.append(
            _item(
                adv.see_first_evidence or anchor_id,
                t4(f"Start with your {see_first}. {why}".strip()),
                kind="see_first",
            )
        )
    for sg in adv.suggestions:
        if sg.next_step:
            next_steps.append(_item(sg.evidence or anchor_id, t4(sg.next_step), kind=sg.kind, step=sg.id))
    for sp in so.specialists:
        if sp.pack_id != "generic" and not any(sp.who.lower() in _texts_of(x).lower() for x in next_steps):
            next_steps.append(
                _item(
                    anchor_id,
                    t4(
                        f"{'An' if sp.who[:1].lower() in 'aeiou' else 'A'} {sp.who[:1].lower() + sp.who[1:]} can help: {sp.why}"
                    ),
                    kind="specialist",
                )
            )
    user_notes = [_item(n["evidence"], t4(str(n["text"])), note=n["id"]) for n in explain.notes(case)]  # type: ignore[arg-type]
    day = (
        {
            "day": adv.day_of_illness,
            "onset": adv.onset.isoformat() if adv.onset else None,
            "today": today.isoformat(),
            "as_of": (
                adv.day_anchor or today
            ).isoformat(),  # the day counted on: today or the newest record's date
            "evidence": adv.onset_evidence,
        }
        if adv.day_of_illness
        else None
    )

    see_first_name = interim_notes["see_first"] or adv.see_first
    simple = sections.build(case, adv, today, interim_notes, see_first_name, next_steps, source_text)
    report: dict[str, Any] = {
        **simple,
        "schema_version": SCHEMA,
        "lang": lang if lang in ("en", "hi", "hinglish") else "en",
        "cards": _cards(case, adv),
        "bullets": _bullets(case, adv, dangers),
        "case_id": case.case_id,
        "synthetic": synthetic,
        "banner": "Prepared with Rohini AI. It helps you prepare for a doctor visit and is not medical advice.",
        "urgent": {
            "show": bool(flags or dangers),
            "text": dict(dangers[0].urgent_text) if dangers else dict(EMERGENCY) if flags else None,
            "evidence": [*(e for dg in dangers for e in dg.evidence), *flags],
        },
        "authenticity": authenticity,
        "understanding": under,
        "next_steps": next_steps,
        "notes": user_notes,
        "day_of_illness": day,
        "summary": summary,
        "alerts": [*alerts_first, *alerts],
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
            "who": ([{"who": see_first, "why": adv.see_first_why, "reviewed": False}] if see_first else [])
            + [
                {"who": s.who, "why": s.why, "reviewed": s.reviewed}
                for s in so.specialists
                if not (see_first and s.pack_id == "generic")
            ],
            "bring": so.bring,
        },
        "gaps": gaps,
        "record_requests": record_requests(case),
        "questions": {
            "current": qlist("current_doctor"),
            "second": qlist("second_opinion_doctor"),
            "second_opener": voice.to_patient_voice(SECOND_OPINION_OPENER, relation),
            "second_opener_i18n": {},
        },
        "seek_help": t4(seek_help_for(simple["profile"]["types"])["en"]),
        "disclaimer": t4(DISCLAIMER["en"], DISCLAIMER),
        "visuals": [v.model_dump(mode="json") for v in visuals],
        "doctor_view": doctor_view(case, so),
        "pack_note": so.pack_note,
        "labels": LABELS,
        "section_order": [
            "understanding",
            "next_steps",
            "notes",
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
    report, fixes = _quality(report, case, adv, interim_notes)
    report = enforce(report, case, source_text)
    fixes += brief.enforce(report, case, source_text)  # the short-report rules, for every case
    fixes += grounding.verify(report, case, source_text)  # every shown fact checked against the data
    fixes += _verify_whole(
        report, case, source_text
    )  # ledger, consistency and completeness (never fails the report)
    if voice.subject_for(relation) is not None:  # a family member's case: the short lines speak about them
        for key in ("in_short", "next_steps_short"):
            for item in report.get(key) or []:
                text = item.get("text")
                if not isinstance(text, dict):
                    continue
                for reg in ("en", "simple"):
                    if isinstance(text.get(reg), str):
                        text[reg] = voice.second_to_third(text[reg], relation)
                for reg in ("hi", "hinglish"):
                    if isinstance(text.get(reg), str):
                        text[reg] = voice.second_to_third_hi(text[reg], relation, reg)
    report["title_suggestion"] = brief.title_for(report, today)
    lead = (report["profile"]["types"] or ["general"])[0]
    if lead in ("infection", "general", "child", "skin", "mental_health") and not report[
        "title_suggestion"
    ].startswith("Health review"):  # the main problem is the current situation, not an older diagnosis
        report["cards"][0]["value"] = re.sub(r"\s*\([^)]*\)\s*$", "", report["title_suggestion"])
    report["default_words"] = brief.length_words(brief.default_view(report))
    report["quality_log"] = [
        f.as_dict() for f in fixes
    ]  # for the administrator only: the stage stores it apart
    report["evidence_map"] = _evidence_map(report, case)
    return scrub_tree(report)  # type: ignore[return-value]


_ = re  # re is kept for report text helpers added with new sections
