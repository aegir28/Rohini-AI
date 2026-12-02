"""The questions a person takes to their doctors: a very small, informed, case-specific set built ONCE per analysis.

This module is the single source of the patient-facing question list. The Report, the Questions screen and the chat
all read what it produces (the `questions` artifact), so they cannot disagree.

How a question is written. Each one is a short passage in the patient's own voice that connects, where the records
support it: (1) what happened and when, (2) the symptoms the person still has, (3) the specific finding in the uploaded
evidence, and (4) the decision or explanation the person wants from the clinician. Every part is filled from the
verified case; a part the records do not support is left out, never invented. Wording is a question or "could you":
it never tells the person to start, stop or change anything (checked by the output lint and again at assembly).

How many. 3 to 5 questions in all, both audiences together (`MAX_TOTAL`). A medication-record conflict or a material
disagreement between reviews is a SAFETY exception: it is never cut to make room, and may take the list to
`MAX_TOTAL_HARD`. Everything else competes by value and is de-duplicated by meaning, not by wording.

The second-opinion view also gets one neutral case summary for the clinician (`second_opinion_brief`), so the
questions do not have to carry the whole story.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from app.orchestration import clinical_context as cc
from app.orchestration.concepts import (
    FRACTURE as _FRACTURE,
)
from app.orchestration.concepts import (
    concept,
    group_by_meaning,
    imaging_kind,
    is_key_finding,
    same_meaning,
)
from app.orchestration.journey import MedCard, is_sentence_like
from app.orchestration.journey_models import (
    S_MISSING,
    S_Q_SECOND,
    S_RECORDS,
    S_SPECIALISTS,
    S_TESTS,
    JourneyNode,
    JourneyQuestion,
)
from app.schemas.common import Rank

MIN_TOTAL = 3
MAX_TOTAL = 5  # across the whole patient-facing report, both audiences together
MAX_TOTAL_HARD = 6  # only for a safety exception: a medication-record conflict or a material disagreement
MUST_KEEP = frozenset({"specialist", "differing_records"})
MAX_IMAGE_QUESTIONS = 1
_IMAGE_ASK = {
    "wound": "Could you examine this in person and tell me whether it is normal healing or whether it needs treatment?",
    "skin": "Could you examine this in person and tell me whether it is expected or needs treatment?",
    "xray": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "ct": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "mri": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "ultrasound": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "unknown": "Could you review this image with me and tell me whether it matters for my care?",
}

_SITE = re.compile(
    r"\b((?:right|left)\s+)?((?:index|middle|ring|little)\s+)?"
    r"(finger|thumb|wrist|hand|elbow|knee|ankle|shoulder|hip|thigh|leg|arm|foot|toe|rib|ribs|back|neck|head|chest|jaw|"
    r"collarbone|clavicle)\b",
    re.I,
)
_EVENT = re.compile(r"accident|injur|fall|crash|collision|surgery|operation|trauma|attack|burn|bite", re.I)
_COMPARE_GAP = re.compile(r"\b(original|earlier|prior|previous|first|initial|baseline)\b", re.I)
_IMAGING_WORD = re.compile(r"x-?ray|radiograph|scan|image|imaging|film|study|mri|ct\b|ultrasound", re.I)
_PLAN_GAP = re.compile(r"\b(treatment|management|follow-?up|plan)\b", re.I)


def _join(items: Sequence[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _join_or(items: Sequence[str]) -> str:
    """ "A, B, and C" for the asks of one question (the Oxford comma keeps three asks readable)."""
    items = [i for i in items if i]
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def _low(text: str) -> str:
    first = text.split(" ", 1)[0]
    return text if any(c.isupper() for c in first[1:]) else text[:1].lower() + text[1:]


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _a(phrase: str) -> str:
    return "an" if phrase[:1].lower() in "aeiou" else "a"


def _anchors(words: set[str]) -> set[str]:
    """The words that name WHAT a question is about: numbers ("500", "1000") and a parenthesised subject."""
    return {w.strip(".,;:?") for w in words if any(c.isdigit() for c in w) or w.startswith("(")}


def _same(a: str, b: str) -> bool:
    x, y = set(a.lower().split()), set(b.lower().split())
    if not (x and y) or len(x & y) / min(len(x), len(y)) < 0.8:
        return False
    # Two questions that differ in a number or in the named subject ask about different things (the dose of one
    # medicine versus the dose of another), however much of their wording is shared.
    ax, ay = _anchors(x), _anchors(y)
    return not (ax and ay and ax != ay)


_RELATIVE = re.compile(
    r"\s*\b(?:about|around|roughly|nearly|over|almost)?\s*(?:\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"several|few)\s+(?:day|week|month|year)s?\s+(?:ago|earlier|before)\b",
    re.I,
)


def _clean_event(noun: str, date_text: str | None) -> str | None:
    """The event on its own ("motorcycle accident"): the date is stated separately, never twice."""
    if date_text:
        noun = re.sub(re.escape(date_text), "", noun, flags=re.I)
    noun = _RELATIVE.sub("", noun).strip(" ,.;")
    return noun or None


def _site_of(text: str) -> str | None:
    m = _SITE.search(text.replace("-", " "))
    return " ".join(p.strip() for p in m.groups() if p).lower() if m else None


def _end(text: str) -> str:
    return text.rstrip(" .") + "."


@dataclass
class Brief:
    """Everything the questions and the second-opinion summary are written from. Every field comes from the verified
    case (nodes and facts); an unknown part stays empty and is simply not mentioned."""

    event: str | None = None  # "motorcycle accident"
    when: str | None = None  # "about two weeks ago" or "27 Sep 2026"
    site: str | None = None  # "right index finger"
    symptoms: list[str] = field(default_factory=list)  # labels, one per meaning
    finding: str | None = (
        None  # "displaced, angulated fracture of the middle phalanx of the right index finger"
    )
    finding_kind: str = "imaging"  # X-ray | MRI | CT | ultrasound | imaging
    finding_is_fracture: bool = False
    comparison_missing: bool = False
    plan_missing: bool = True
    cards: list[MedCard] = field(default_factory=list)
    prescribed_unlisted: bool = False
    rx_unread: bool = False
    conditions: list[str] = field(default_factory=list)
    marked: list[tuple[str, str, str, str]] = field(default_factory=list)  # test, result, flag, node id
    has_image: bool = False
    symptom_when: str | None = None  # "for the past 3 months" when a symptom states how long
    links: dict[str, list[str]] = field(default_factory=dict)  # part -> node ids it rests on
    limitation: str | None = None  # the report's own statement of what cannot be judged
    proposed: list[str] = field(default_factory=list)  # what the clinician advised or proposed, as written
    not_improving: bool = False  # the person's OWN words say it is not getting better


def _kind_of(inp: object) -> str:
    ctx = getattr(inp, "context", None)
    return imaging_kind(" ".join(f"{f.label} {f.snippet}" for f in getattr(ctx, "facts", ())))


def make_brief(nodes: Sequence[JourneyNode], cards: Sequence[MedCard], inp: object) -> Brief:
    by_id = {n.id: n for n in nodes}
    b = Brief(cards=list(cards))
    ctx = getattr(inp, "context", None)
    facts = [f for f in getattr(ctx, "facts", ()) if f.verified]
    # ── what happened, and when: the person's own words first, else the record's date ──
    events = [f for f in facts if f.category == "history" and _EVENT.search(f"{f.label} {f.value or ''}")]
    events.sort(key=lambda f: (not f.doc_id.startswith("own"), f.fact_id))
    if events:
        e = events[0]
        noun = (e.value or "").strip() if e.value and len(e.value.split()) <= 5 else ""
        noun = (
            noun
            if noun and _EVENT.search(noun)
            else (
                _EVENT.search(e.label)
                and re.sub(r"^(i )?(had|have|was in)( an?)? ", "", e.label.rstrip("."), flags=re.I)
            )
            or ""
        )
        b.event = _clean_event(noun, e.date.text)
        b.when = e.date.text or None
        b.links["event"] = [f"ev_{e.fact_id}"]
    # ── conditions and symptoms, once per meaning ──
    cond_nodes = [n for n in nodes if n.meta.get("role") == "condition"]
    b.conditions = [n.meta["label"] for n in cond_nodes if n.meta.get("label")]
    sym_nodes = [n for n in nodes if n.meta.get("role") == "symptom" and n.meta.get("label")]
    b.symptoms = [g[0].meta["label"] for g in group_by_meaning(sym_nodes, lambda n: n.meta["label"])]
    b.links["symptoms"] = [n.id for n in sym_nodes]
    timed = [f for f in facts if f.category == "symptom" and f.date.text]
    if timed:
        b.symptom_when = timed[0].date.text
    for text in [*b.conditions, *(n.text for n in nodes if n.meta.get("role") == "imaging_report")]:
        if site := _site_of(text):
            b.site = site
            break
    # ── the key finding of an imaging report, and what it says it cannot judge ──
    reports = [n for n in nodes if n.meta.get("role") in ("imaging_report", "key_finding")]
    for n in reports:
        if n.meta.get("role") == "key_finding":
            label = re.sub(r"^The .*? report describes an? ", "", n.text).strip().rstrip(".")
        else:
            label = n.text.split(":", 1)[-1].strip().rstrip(".")
        if is_key_finding(label):
            b.finding = _low(label)
            b.finding_is_fracture = bool(_FRACTURE.search(label))
            b.links["finding"] = [n.id]
            break
    b.finding_kind = _kind_of(inp)
    for n in reports:
        if re.search(r"comparison|original|earlier|prior", n.text, re.I) and not is_key_finding(n.text):
            b.comparison_missing = True
            b.limitation = _low(n.text.split(":", 1)[-1].strip().rstrip("."))
            b.links.setdefault("limitation", []).append(n.id)
    gaps = [n for n in nodes if n.section == S_MISSING]
    for g in gaps:
        item = g.meta.get("item", g.text)
        if _COMPARE_GAP.search(item) and _IMAGING_WORD.search(item):
            b.comparison_missing = True
            b.links.setdefault("limitation", []).append(g.id)
    plan_gaps = [g for g in gaps if _PLAN_GAP.search(g.meta.get("item", ""))]
    has_plan = any(n.id.startswith("rel_plan_") and "plan in your records" in n.text for n in nodes)
    b.plan_missing = bool(plan_gaps) or not has_plan
    b.links["plan"] = [g.id for g in plan_gaps]
    # ── medicines ──
    b.prescribed_unlisted = by_id.get("med_unlisted") is not None
    b.rx_unread = by_id.get("med_unread") is not None
    # ── results the document itself marks ──
    for n in nodes:
        if n.section == S_TESTS and n.meta.get("marked"):
            flag = n.meta["marked"].removeprefix("The document marks this result as ").rstrip(".")
            b.marked.append((n.meta.get("test", "result"), n.meta.get("result", ""), flag, n.id))
    b.has_image = any(n.meta.get("role") == "image_observation" for n in nodes)
    rec_nodes = [n for n in nodes if n.meta.get("role") == "recommendation" and n.meta.get("label")]
    b.proposed = [n.meta["label"] for n in rec_nodes]
    b.links["proposed"] = [n.id for n in rec_nodes]
    own = " ".join(f"{f.label} {f.value or ''} {f.snippet}" for f in facts if f.doc_id.startswith("own"))
    b.not_improving = bool(_NOT_IMPROVING.search(own))
    for n in nodes:  # results outside the range printed on the report read like marked ones
        if n.meta.get("role") == "outside_range" and not any(m[0] == n.meta["test"] for m in b.marked):
            b.marked.append(
                (
                    n.meta["test"],
                    n.meta["result"],
                    f"{n.meta['direction']} the range printed on the report",
                    n.id,
                )
            )
    return b


# ─── sentences ─────────────────────────────────────────────────────────────────────────────────────────────
def _chronology(b: Brief) -> str:
    if not b.event:
        return ""
    event = b.event.strip()
    if b.when and re.match(r"(?i)(about|around|roughly|nearly|over|almost)\b", b.when):
        gap = re.sub(r"(?i)\s+ago$", "", b.when)
        return f"It has been {gap} since my {event}"
    if b.when:
        return f"On {b.when}, I had {_a(event)} {event}"
    return f"I had {_a(event)} {event}"


def _symptom_sentence(b: Brief, *, lead_in: bool) -> str:
    """The symptoms the person still has, each named once ("painful", "swollen", "cannot fully bend")."""
    if not b.symptoms:
        return ""
    adjectives: list[str] = []
    movement = ""
    other: list[str] = []
    for label in b.symptoms:
        c = concept(label)
        if c == "pain":
            adjectives.append("painful")
        elif c == "swelling":
            adjectives.append("swollen")
        elif c == "bruising":
            adjectives.append("bruised")
        elif c == "movement":
            movement = (
                "I cannot fully bend or straighten it"
                if re.search(r"bend|straighten", label, re.I)
                else "it does not move normally"
            )
        else:
            other.append(label)
    clauses: list[str] = []
    if b.site and (adjectives or movement):
        if adjectives:
            base = f"my {b.site} is still {_join(adjectives)}"
            clauses.append(f"{base}, and {movement}" if movement else base)
        else:
            clauses.append(f"my {b.site} still has a problem: {movement}")
    elif adjectives or movement:
        clauses.append("I still have " + _join([*adjectives, movement] if movement else adjectives))
    if other:
        if clauses:
            clauses.append(f"I also have {_join(other)}")
        elif b.symptom_when and not lead_in:
            clauses.append(f"{_cap(b.symptom_when)}, I have had {_join(other)}")
        else:
            clauses.append(f"I have {_join(other)}")
    text = "; ".join(clauses)
    return ("but " if lead_in and text.startswith(("my ", "I ")) else "") + text


def _finding_np(b: Brief) -> str:
    return f"{_a(b.finding or '')} {b.finding}" if b.finding else ""


def _what_it_means_for(b: Brief) -> str:
    if b.finding_is_fracture and b.site:
        return f"how my {b.site} will heal and move"
    if b.finding_is_fracture:
        return "how it will heal and what it means for my movement"
    return "my recovery and my symptoms"


# ─── the questions ─────────────────────────────────────────────────────────────────────────────────────────
def _status_question(b: Brief) -> tuple[str, list[str]] | None:
    """Treating doctor: what happened, how I am now, what the evidence shows, what I need explained."""
    chron = _chronology(b)
    sym = _symptom_sentence(b, lead_in=bool(chron))
    if not (b.finding or b.marked or (b.symptoms and (b.event or b.conditions))):
        return None
    opening = ""
    if chron and sym:
        opening = f"{chron}, {sym}."
    elif chron:
        opening = _end(chron)
    elif sym:
        opening = _end(_cap(sym.removeprefix("but ")))
    links = list(b.links.get("event", []) + b.links.get("symptoms", []))
    asks: list[str] = []
    if b.finding:
        evidence = f"The latest {b.finding_kind} report describes {_finding_np(b)}."
        links += b.links.get("finding", [])
        if b.comparison_missing:
            asks.append(f"compare it with the original {b.finding_kind}")
            links += b.links.get("limitation", [])
        asks.append(f"explain what it means for {_what_it_means_for(b)}")
    elif b.marked:
        shown = b.marked[:2]
        evidence = (
            f"My {_low(shown[0][0])} is marked {shown[0][2]} ({shown[0][1]})."
            if len(shown) == 1
            else "Two of my results are marked outside the usual range: "
            + _join([f"{_low(t)} ({r}), marked {f}" for t, r, f, _ in shown])
            + "."
        )
        links += [m[3] for m in shown]
        asks.append(
            "explain what this means and whether it could explain how I feel"
            if b.symptoms
            else "explain what this means for my treatment"
        )
    else:
        evidence = ""
        asks.append("tell me what could explain this and what should be checked first")
    if b.plan_missing and (b.finding or b.event):
        asks.append("clarify whether my current treatment and follow-up plan are appropriate")
        links += b.links.get("plan", [])
    text = " ".join(p for p in (opening, evidence, f"Could you {_join_or(asks)}?") if p)
    return text, links


_NOT_IMPROVING = re.compile(
    r"\b(not\s+(?:getting\s+|been\s+)?(?:any\s+)?(?:better|improv\w*|helping|working|respond\w*)|no\s+(?:better|improvement)|"
    r"(?:hasn't|has\s+not|haven't|have\s+not|doesn't|does\s+not|didn't|did\s+not)\s+(?:improved?|helped?|worked?|gone)|"
    r"getting\s+worse|worse\s+(?:and|than)|still\s+(?:the\s+same|there|hurts))",
    re.I,
)
_STATED_DURATION = re.compile(r"^(for|since)\b", re.I)


def _response_question(b: Brief) -> tuple[str, str, list[str]] | None:
    """The question a person asks when the treatment so far has not helped: after these medicines, why is it still
    there? Only when the case names the medicines AND the person's symptom states how long it has lasted ("since
    January", "for the past 3 months"). Returns (treating doctor's wording, second-opinion doctor's wording, links)."""
    if not (
        b.not_improving
        and b.cards
        and b.symptoms
        and b.symptom_when
        and _STATED_DURATION.match(b.symptom_when.strip())
    ):
        return None  # "still not improving" is asked only when the person themselves said so
    names = _join([c.phrase for c in b.cards][:3])
    sym = _join(b.symptoms[:2])
    when = _cap(b.symptom_when.strip())
    links = list(b.links.get("symptoms", [])) + [c.id for c in b.cards]
    return (
        f"{when}, I have had {sym}, and I have taken {names}. Why is it still not improving, and what should change?",
        f"{when}, the patient has had {sym} despite {names}. What could explain this, and what would you change?",
        links,
    )


def _medicine_question(b: Brief) -> tuple[str, list[str], str] | None:
    """Treating doctor: the medicines. With a readable prescription, a real safety and effect question; without one,
    a request to confirm what was prescribed (never a guess, never "none were prescribed")."""
    unread = [c for c in b.cards if c.unread]
    if unread and len(unread) == len(b.cards):
        return (
            "The name of one or more medicines on my prescription could not be read. Could you or my pharmacist "
            "confirm which medicines I was prescribed, and the dose and timing of each?",
            [c.id for c in unread],
            "medicine",
        )
    if b.cards:
        readable = [c for c in b.cards if not c.unread]
        names = _join([c.phrase for c in readable])
        intro = f"I am taking {names}."
        if unread:
            intro += (
                " The name of another medicine on my prescription could not be read, so please confirm it with my "
                "pharmacist."
            )
        if b.conditions:
            intro += f" My conditions include {_join(b.conditions[:2])}."
        asks = [
            "check them for interactions or cautions that apply to me",
            "tell me which side effects to watch for",
        ]
        absent = [cc.load().tests[t].short for c in b.cards for t in c.absent_tests][:2]
        if absent:
            asks.append(
                f"tell me which recent results ({_join(list(dict.fromkeys(absent)))}) support continuing them"
            )
        purpose = f" for my {b.conditions[0]}" if b.conditions else ""
        asks.append(
            f"explain how we will know they are working{purpose} and not only easing my symptoms"
            if b.symptoms
            else f"explain how we will know they are working{purpose}"
        )
        links = [c.id for c in b.cards]
        return f"{intro} Could you {_join_or(asks)}?", links, "medicine"
    if b.rx_unread:
        return (
            "My prescription was not clear enough to read. Could you confirm which medicines, doses and timings I "
            "was prescribed, what each is for, and which side effects or interactions I should watch for?",
            ["med_unread"],
            "medicine",
        )
    if b.prescribed_unlisted:
        after = f" after my {b.event}" if b.event else ""
        return (
            f"I was prescribed medicines{after}, but their names and doses are not in my records. Could you confirm "
            "what I was prescribed, what each medicine is for and for how long, and which side effects or "
            "interactions I should watch for?",
            ["med_unlisted"],
            "medicine",
        )
    return None


def _second_opinion_question(b: Brief) -> tuple[str, list[str]] | None:
    if not (b.finding or b.marked or b.cards or b.symptoms):
        return None
    links: list[str] = []
    if b.finding:
        sym_tail = ""
        concepts = [concept(s) for s in b.symptoms]
        names = [
            {"pain": "pain", "swelling": "swelling", "movement": "restricted movement"}.get(c, "")
            for c in concepts
        ]
        names = [n for n in dict.fromkeys(names) if n]
        if names:
            sym_tail = f", ongoing {_join(names)}"
        place = f" of my {b.site}" if b.site and b.site not in b.finding else ""
        first = f"My records describe {_finding_np(b)}{place}{sym_tail}."
        links += b.links.get("finding", []) + b.links.get("symptoms", [])
    elif b.marked:
        t, r, f, nid = b.marked[0]
        first = f"My records show a {_low(t)} of {r}, marked {f}."
        links.append(nid)
    elif b.cards:
        cond = f"My conditions include {_join(b.conditions[:2])}. " if b.conditions else ""
        feel = f" I also have {_join(b.symptoms)}." if b.symptoms else ""
        first = f"{cond}I take {_join([c.phrase for c in b.cards])}.{feel}"
        links += [c.id for c in b.cards] + b.links.get("symptoms", [])
    else:
        first = f"My records describe {_join(b.symptoms)}."
        links += b.links.get("symptoms", [])
    second = ""
    if b.limitation:
        second = f" The available {b.finding_kind} report notes that {b.limitation}."
        links += b.links.get("limitation", [])
    third = (
        " The records I have do not show what treatment was given or planned."
        if b.plan_missing and (b.finding or b.event) and not b.proposed
        else ""
    )
    if b.proposed:
        third += f" The advice in my records is: {_join(b.proposed[:2])}."
        links += b.links.get("proposed", [])
    if b.finding_is_fracture:
        what = (
            f"the fracture alignment, stability and likely effect on my {'hand' if (b.site or '').endswith(('finger', 'thumb')) else (b.site or 'movement')} function"
            if b.site
            else "the fracture alignment, stability and likely effect on my function"
        )
    elif b.finding:
        what = "what the findings mean and how they affect my recovery"
    elif b.cards:
        what = "whether my current treatment fits my condition and my symptoms"
    else:
        what = "whether the findings support the current assessment"
    review = (
        "review the treatment actually documented so far"
        if not b.plan_missing
        else "advise what assessment should come next"
    )
    ask = (
        f" Could you independently assess {what}, {review}, and explain whether the current management or any "
        "reasonable alternative should be discussed?"
    )
    return first + second + third + ask, links


def _brief_text(b: Brief) -> tuple[str, list[str]]:
    """The neutral summary for a second-opinion clinician: only what the records establish."""
    parts: list[str] = []
    links: list[str] = []
    if b.event or b.symptoms or b.conditions:
        when = f" ({b.when})" if b.when else ""
        story = ""
        if b.event and b.conditions:
            story = f"Presenting problem: {b.conditions[0]} after {_a(b.event)} {b.event}{when}"
        elif b.event:
            story = f"Presenting problem: {b.event}{when}"
        elif b.symptoms:
            story = f"Presenting problem: {_join(b.symptoms[:2])}"
            links += b.links.get("symptoms", [])
        elif b.conditions:
            story = f"Presenting problem: {b.conditions[0]}"
        if story:
            parts.append(_end(story))
            links += b.links.get("event", [])
        if b.conditions and b.symptoms and not b.event:
            parts.append(_end("Background conditions in the records: " + _join(b.conditions[:3])))
    if b.proposed:
        parts.append(_end("Advice or proposed treatment in the records: " + _join(b.proposed[:2])))
        links += b.links.get("proposed", [])
    if b.symptoms:
        parts.append(_end("Recorded symptoms: " + _join(b.symptoms)))
        links += b.links.get("symptoms", [])
    if b.finding:
        parts.append(_end(f"Documented finding ({b.finding_kind} report): {b.finding}"))
        links += b.links.get("finding", [])
    if b.limitation:
        parts.append(_end(f"The report notes that {b.limitation}"))
        links += b.links.get("limitation", [])
    for t, r, f, nid in b.marked[:3]:
        parts.append(_end(f"Result marked {f}: {t} {r}"))
        links.append(nid)
    if b.cards:
        parts.append(_end("Medicines identified in the records: " + _join([c.phrase for c in b.cards])))
        links += [x for c in b.cards for x in c.evidence]
    elif b.prescribed_unlisted or b.rx_unread:
        parts.append(
            "Medicines were prescribed according to the patient, but no readable prescription is available, so the "
            "medicines and doses are not identified."
        )
        links += ["med_unlisted"] if b.prescribed_unlisted else ["med_unread"]
    if b.plan_missing and (b.finding or b.event):
        parts.append(
            "The supplied records do not establish what treatment was given or what follow-up is planned; it should "
            "not be assumed."
        )
        links += b.links.get("plan", [])
    return " ".join(parts), links


# ─── the whole set ─────────────────────────────────────────────────────────────────────────────────────────
def build_consult(
    nodes: Sequence[JourneyNode], cards: Sequence[MedCard], inp: object
) -> tuple[list[JourneyQuestion], list[JourneyNode]]:
    """The final question set and the second-opinion summary node (if the case supports one)."""
    by_id = {n.id: n for n in nodes}
    b = make_brief(nodes, cards, inp)
    current: list[JourneyQuestion] = []
    second: list[JourneyQuestion] = []

    def add(bucket: list[JourneyQuestion], rank: int, category: str, text: str, links: Sequence[str]) -> None:
        links = [x for x in dict.fromkeys(links) if x in by_id]
        if not links or any(_same(text, q.text) for q in [*current, *second]):
            return
        bucket.append(
            JourneyQuestion(
                audience="current_doctor" if bucket is current else "second_opinion_doctor",
                priority=rank,  # type: ignore[arg-type]
                category=category,  # type: ignore[arg-type]
                text=text,
                linked_item_ids=links,
            )
        )

    # ── safety exceptions first: a medication-record conflict, a material disagreement between reviews ──
    if by_id.get("disc_medicines") is not None:
        add(
            current,
            1,
            "differing_records",
            "My own list of medicines and my records do not match. Which medicines am I meant to be taking, "
            "and what is each one for?",
            ["disc_medicines"],
        )
    for n in nodes:
        if n.section == S_RECORDS and n.id.startswith("conf_"):
            add(
                current,
                1,
                "differing_records",
                f"{n.text.replace(' Both are kept; neither has been chosen.', '').rstrip('.')}. Which one is correct for me?",
                [n.id],
            )
    for n in nodes:
        if n.section == S_SPECIALISTS and n.meta.get("outcome") == "disagreement":
            add(
                second,
                2,
                "specialist",
                f"Different reviews of my records differ: {_low(n.meta.get('topic', n.text).rstrip('.'))}. How would you weigh this for me?",
                [n.id],
            )
    # ── the treating doctor ──
    if (q := _status_question(b)) is not None:
        add(current, 1, "symptoms_and_treatment", q[0], q[1])
    if (m := _medicine_question(b)) is not None:
        add(current, 1, m[2], m[0], m[1])
    if (r := _response_question(b)) is not None:
        add(current, 1, "symptoms_and_treatment", r[0], r[2])
        add(second, 1, "general", r[1], r[2])
    # ── the second-opinion clinician ──
    if (s := _second_opinion_question(b)) is not None:
        add(second, 1, "general", s[0], s[1])
    # Only gaps nobody has been asked about yet: the comparison study and the plan are inside the questions above.
    other_gaps = [
        g
        for g in nodes
        if g.section == S_MISSING
        and not g.id.startswith(("cmiss_", "gap_image_"))
        and not is_sentence_like(g.meta.get("short") or g.meta.get("item") or g.text)
        and not (_COMPARE_GAP.search(g.meta.get("item", "")) and _IMAGING_WORD.search(g.meta.get("item", "")))
        and not _PLAN_GAP.search(g.meta.get("item", ""))
        and g.priority in ("medium", "high")
    ]
    if other_gaps:
        shown = [_low(g.meta.get("short") or g.meta.get("item") or g.text.rstrip(".")) for g in other_gaps][
            :3
        ]
        add(
            second,
            2,
            "records_needed",
            f"I could not find {_join(shown)} in my records. Which of these would you need to see to give a reliable "
            "second opinion?",
            [g.id for g in other_gaps],
        )
    # ── images: a disagreement between the picture and my own words matters; a generic "please look" does not ──
    crosses = [n for n in nodes if n.meta.get("role") == "image_crosscheck"]
    for image in dict.fromkeys(n.meta.get("image_id", "my image") for n in crosses):
        mine = [n for n in crosses if n.meta.get("image_id", "my image") == image]
        differ = [n for n in mine if n.meta.get("kind") == "contradiction"]
        if differ:
            named = [n.meta.get("sign", "this") for n in differ]
            add(
                current,
                1,
                "image",
                f"I wrote that there is no {' or no '.join(named)}, while {image} appears to show "
                f"{'it' if len(named) == 1 else 'them'}. Could you examine this in person and tell me what "
                f"{'it is' if len(named) == 1 else 'they are'}?",
                [n.id for n in differ],
            )
        soft = [n for n in mine if n.meta.get("kind") == "appearance"]
        if soft:
            add(
                current,
                1,
                "image",
                f"I wrote that {soft[0].meta.get('says', 'there is no discharge')}, while {image} appears to show "
                f"{soft[0].meta.get('appearance_phrase', 'an area that looks different')}. Could you look at it "
                "in person and tell me what it is?",
                [n.id for n in soft],
            )
        same = [n for n in mine if n.meta.get("kind") == "reinforcement"]
        if same:
            add(
                current,
                1,
                "image",
                f"I described that it is getting worse, and {image} appears to show "
                f"{_join([n.meta.get('sign', 'this') for n in same])}. Could you examine whether this is normal "
                "healing or whether there are signs that need treatment?",
                [n.id for n in same],
            )
    if b.has_image and not b.finding:
        first = next((n for n in nodes if n.meta.get("role") == "image_observation"), None)
        if first is not None:
            kind = first.meta.get("image_type", "unknown")
            add(
                current,
                2,
                "image",
                f"{first.meta.get('label', first.text).rstrip('.')}. {_IMAGE_ASK.get(kind, _IMAGE_ASK['unknown'])}",
                [first.id],
            )
    # ── results marked abnormal and not already the subject of the first question ──
    if b.finding and b.marked:
        flagged = b.marked[:2]
        add(
            current,
            2,
            "test",
            "My "
            + _join([f"{_low(t)} ({r})" for t, r, _f, _ in flagged])
            + (" is" if len(flagged) == 1 else " are")
            + " marked outside the usual range. What does this mean for my treatment?",
            [m[3] for m in flagged],
        )
    # A case with little in it still gets its questions: the gaps that matter most, only until the minimum is met.
    if not current or len(current) + len(second) < MIN_TOTAL:
        for g in sorted(
            (n for n in nodes if n.section == S_MISSING and n.meta.get("question")),
            key=lambda n: {"high": 0, "medium": 1, "low": 2}.get(n.priority or "low", 2),
        ):
            if current and len(current) + len(second) >= MIN_TOTAL:
                break
            add(current, rank(g.priority, 3), "missing_information", g.meta["question"], [g.id])
    questions = _select(current, second)
    extra: list[JourneyNode] = []
    text, links = _brief_text(b)
    live = [x for x in dict.fromkeys(links) if x in by_id or x.startswith("ev_")]
    if text and live and any(q.audience == "second_opinion_doctor" for q in questions):
        extra.append(
            JourneyNode(
                id="second_opinion_brief",
                section=S_Q_SECOND,
                text=text,
                kind="interpretation",
                derived_from=live,
                meta={"role": "second_opinion_brief"},
            )
        )
    return questions, extra


def build_questions(
    nodes: Sequence[JourneyNode], cards: Sequence[MedCard], inp: object
) -> list[JourneyQuestion]:
    return build_consult(nodes, cards, inp)[0]


def _select(current: list[JourneyQuestion], second: list[JourneyQuestion]) -> list[JourneyQuestion]:
    """3-5 genuinely useful questions for the WHOLE report, not per audience.

    One pool, de-duplicated by meaning across both audiences. A medication-record conflict or a material disagreement
    between reviews comes first and is never cut to meet the target (it may take the list to MAX_TOTAL_HARD); everything
    else competes by priority, the treating doctor's questions before the second-opinion ones at equal rank, and keeps
    at least one question for each audience that has any."""
    pool = sorted(
        [*current, *second],
        key=lambda q: (q.category not in MUST_KEEP, q.priority, q.audience != "current_doctor"),
    )
    picked: list[JourneyQuestion] = []
    for q in pool:
        if any(_same(q.text, k.text) or _echo(q.text, k.text) for k in picked):
            continue
        picked.append(q)
    must = [q for q in picked if q.category in MUST_KEEP][:MAX_TOTAL_HARD]
    rest = [q for q in picked if q.category not in MUST_KEEP]
    room = max(MAX_TOTAL - len(must), 0)
    kept = must + rest[:room]
    # Keep one second-opinion question when the case has one, even if the current-doctor ones filled the list.
    if second and not any(q.audience == "second_opinion_doctor" for q in kept):
        best = next((q for q in rest if q.audience == "second_opinion_doctor"), None)
        if best is not None and kept:
            drop = next((q for q in reversed(kept) if q.category not in MUST_KEEP), None)
            if drop is not None:
                kept[kept.index(drop)] = best
    order = {id(q): i for i, q in enumerate(kept)}
    return sorted(kept, key=lambda q: (q.audience != "current_doctor", order[id(q)]))


def _echo(a: str, b: str) -> bool:
    """Two questions that say the same clinical thing in different words: both lead with the same symptom/finding
    sentence, or share most of their meaningful words."""
    x = {w for w in re.findall(r"[a-z]+", a.lower()) if len(w) > 4}
    y = {w for w in re.findall(r"[a-z]+", b.lower()) if len(w) > 4}
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= 0.85 and same_meaning(a[:60], b[:60])


def rank(priority: str | None, default: int = 2) -> Rank:
    return {"high": 1, "medium": 2, "low": 3}.get(priority or "", default)  # type: ignore[return-value]
