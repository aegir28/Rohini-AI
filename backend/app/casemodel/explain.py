"""The summary a person reads FIRST: what Rohini AI found, in simple words, before any question.

Four blocks, each one naming its items (every count says what it counts): what the tests show (normal and not), what
the prescription contains, the timeline (onset, today's day of illness, how long the medicines ran), and what is still
unknown. Plain code over the case model; every block carries the entity ids it rests on."""

from datetime import date

from app.casemodel import cards
from app.casemodel.advice import Advice
from app.casemodel.dates import day_month_year
from app.casemodel.entities import UNREADABLE, CaseModel, Observation
from app.casemodel.labs import display_name


def _d(iso: str | None) -> str:
    try:
        return day_month_year(date.fromisoformat(iso)) if iso else ""
    except ValueError:
        return iso or ""


def _join(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _short(name: str) -> str:
    return display_name(name)


def _value(o: Observation) -> str:
    return f"{o.value or ''} {o.unit or ''}".strip()


def tests_block(case: CaseModel) -> dict[str, object] | None:
    obs = cards.latest_labs(case)  # the same list the summary and the cards count
    if not obs:
        return None
    normal = [o for o in obs if cards.test_status(o) in ("normal", "negative")]
    odd = [o for o in obs if cards.test_status(o) not in ("normal", "negative", "not_judged")]
    unjudged = [o for o in obs if cards.test_status(o) == "not_judged"]
    judged = len(normal) + len(odd)
    dates = sorted({o.date for o in obs if o.date})
    when = f" ({_d(dates[-1])})" if dates else ""
    parts: list[str] = []
    if normal:
        parts.append(
            f"{len(normal)} of {judged} results are in the normal range"
            + (
                " (compared with usual ranges for some)"
                if any(o.range_source == "usual" for o in normal)
                else ""
            )
            + f": {_join([_short(o.name) for o in normal])}."
        )
    for o in odd:
        word = "raised" if "high" in cards.test_status(o) or cards.test_status(o) == "positive" else "low"
        whose = "the usual range" if o.range_source == "usual" else "the lab's range"
        rng = f" ({whose} is {o.reference_range})" if o.reference_range else ""
        if (
            o.owner_unclear
        ):  # on a paper whose name may not be the person's (rule R02): listed, never "your ... is raised"
            parts.append(f"{_short(o.name)} on a paper with a different name: {_value(o)}{rng}.")
        else:
            parts.append(f"{_short(o.name)} is {word}: {_value(o)}{rng}.")
    for o in unjudged:
        if o.status == "not_classifiable":
            parts.append(
                f"{_short(o.name)} ({_value(o)}) cannot be judged because the records do not say if it was fasting or after a meal."
            )
        else:
            parts.append(f"{_short(o.name)}: {_value(o)}.")
    return {
        "id": "u_tests",
        "title": f"What your tests show{when}",
        "text": " ".join(parts),
        "items": [_short(o.name) for o in obs],
        "evidence": [o.id for o in obs],
    }


def prescription_block(case: CaseModel) -> dict[str, object] | None:
    meds = [m for m in case.medications if m.has_prescription or m.source == "explicit"]
    if not meds:
        return None
    rx_doc = next((d for d in case.documents if d.doc_type == "prescription"), None)
    when = f" dated {_d(rx_doc.doc_date)}" if rx_doc and rx_doc.doc_date else ""
    lines = []
    for m in meds:
        if m.name == UNREADABLE:
            lines.append("one medicine could not be read")
            continue
        extra = ", ".join(b for b in (m.frequency, m.duration) if b)
        lines.append(f"{m.name} {m.dose}".strip() + (f" ({extra})" if extra else ""))
    diag = next((c.name for c in case.conditions if c.doc_id == (rx_doc.id if rx_doc else None)), None)
    text = f"The prescription{when}{' for ' + diag.lower() if diag else ''} lists {len(meds)} medicine{'s' if len(meds) != 1 else ''}: {'; '.join(lines)}."
    vitals = [o for o in case.observations if o.category == "vital" and (not rx_doc or o.doc_id == rx_doc.id)]
    if vitals:
        text += " Noted at the visit: " + _join([f"{o.name.lower()} {_value(o)}" for o in vitals]) + "."
    advice = [
        e.label for e in case.events if e.event_type == "treatment" and rx_doc and e.doc_id == rx_doc.id
    ]
    if advice:
        text += " Advice: " + _join([a[0].lower() + a[1:] if not a.isupper() else a for a in advice]) + "."
    return {
        "id": "u_prescription",
        "title": "What your prescription contains",
        "text": text,
        "items": [m.name for m in meds if m.name != UNREADABLE],
        "evidence": [m.id for m in meds],
    }


def imaging_block(case: CaseModel) -> dict[str, object] | None:
    if not case.imaging:
        return None
    lines = []
    for s in case.imaging:
        what = "photo" if s.modality == "photo" else f"{s.modality} {'picture' if s.is_image else 'report'}"
        date_ = f" ({_d(s.study_date)})" if s.study_date else ""
        first = s.findings[0].rstrip(".;, ") if s.findings else ""
        lines.append(f"Your {what}{date_}" + (f": {first}." if first else " is in your records."))
    return {
        "id": "u_imaging",
        "title": "What your scans show",
        "text": " ".join(lines),
        "items": [
            ("photo" if s.modality == "photo" else f"{s.modality} {'picture' if s.is_image else 'report'}")
            for s in case.imaging
        ],
        "evidence": [s.id for s in case.imaging],
    }


def timeline_block(case: CaseModel, adv: Advice, today: date) -> dict[str, object] | None:
    parts: list[str] = []
    ev: list[str] = []
    if adv.onset and adv.day_of_illness:
        label = (adv.onset_label or "Illness started").replace(" started", "").lower()
        parts.append(
            f"Your {label} started around {_d(adv.onset.isoformat())}. Today, {_d(today.isoformat())}, is day {adv.day_of_illness} of your illness."
            if adv.anchor_is_today or adv.day_anchor is None
            else f"Your {label} started around {_d(adv.onset.isoformat())}. On {_d(adv.day_anchor.isoformat())}, the date of your"
            f" latest record, it was day {adv.day_of_illness} of the illness. The records do not show how you are today."
        )
        ev += adv.onset_evidence
    else:
        inj = next((e for e in case.events if e.event_type == "injury" and e.date), None)
        if inj and inj.date:
            try:
                n = (today - date.fromisoformat(inj.date)).days
                parts.append(f"Your {inj.label.lower()} was around {_d(inj.date)}, about {n} days ago.")
                ev.append(inj.id)
            except ValueError:
                pass
    ended = [m for m in case.medications if m.end_date and m.name != UNREADABLE]
    if ended:
        last = max(ended, key=lambda m: m.end_date or "")
        parts.append(
            f"The medicines were prescribed for up to {max((m.duration or '' for m in ended), key=len) or 'a few days'}; the last course ended around {_d(last.end_date)}."
        )
        ev += [m.id for m in ended]
    if not parts:
        return None
    return {
        "id": "u_timeline",
        "title": "Your timeline",
        "text": " ".join(parts),
        "items": [],
        "evidence": ev,
    }


def unknown_block(case: CaseModel) -> dict[str, object] | None:
    texts: list[str] = []
    ev: list[str] = []
    for g in case.gaps:
        t = g.text.rstrip(".")
        if t and t not in texts:
            texts.append(t)
            ev.append(g.id)
    if not texts:
        return None
    return {
        "id": "u_unknown",
        "title": "What is still unknown",
        "text": " ".join(t + "." for t in texts[:4]),
        "items": [],
        "evidence": ev[:4],
    }


def understanding(case: CaseModel, adv: Advice, today: date) -> list[dict[str, object]]:
    blocks = [
        tests_block(case),
        prescription_block(case),
        imaging_block(case),
        timeline_block(case, adv, today),
        unknown_block(case),
    ]
    return [b for b in blocks if b]


def notes(case: CaseModel) -> list[dict[str, object]]:
    """Short notes to the person (never a question for a doctor). A part that could not be read is said once."""
    out: list[dict[str, object]] = []
    unreadable = [m for m in case.medications if m.name == UNREADABLE]
    if unreadable:
        out.append(
            {
                "id": "n_unreadable_rx",
                "text": f"{len(unreadable)} medicine{'s' if len(unreadable) != 1 else ''} could not be read clearly. "
                "Please upload a clearer photo.",
                "evidence": [m.id for m in unreadable],
            }
        )
    bad_labs = [o for o in case.observations if o.unreadable]
    if bad_labs:
        out.append(
            {
                "id": "n_unreadable_lab",
                "text": f"{len(bad_labs)} test result{'s' if len(bad_labs) != 1 else ''} could not be read clearly. "
                "Please upload a clearer photo.",
                "evidence": [o.id for o in bad_labs],
            }
        )
    return out
