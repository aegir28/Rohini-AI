"""Questions for the person's doctors, built from the journey nodes (deterministic, case-derived, never an instruction).

Every question names something in THIS case: a medicine with its dose, a result, a gap, a symptom, a disagreement, a
point a perspective raised. A question is linked to the node(s) that caused it, so it can be traced to a page. Wording
is a question or "ask whether": it never tells the person to start, stop or change anything (checked by the output lint
in tests and again when the report is assembled).
"""

from collections.abc import Sequence

from app.orchestration import clinical_context as cc
from app.orchestration.journey import MedCard, is_sentence_like
from app.orchestration.journey_models import (
    S_MISSING,
    S_RECORDS,
    S_SPECIALISTS,
    S_SYMPTOMS,
    S_TESTS,
    JourneyNode,
    JourneyQuestion,
)
from app.schemas.common import Rank

# Short on purpose: a patient takes a few questions to the visit, not a long list.
MAX_QUOTE_WORDS = 12
MAX_TOTAL = 5  # across the whole patient-facing report, both audiences together
MAX_TOTAL_HARD = 6  # only for what is clinically necessary: a disagreement or differing records
MUST_KEEP = frozenset({"specialist", "differing_records"})
MAX_IMAGE_QUESTIONS = 3
MANY_MEDICINES = 3  # from this many medicines, a question that would repeat per medicine becomes one
_IMAGE_ASK = {
    "wound": "Could you examine this in person and tell me whether it is normal healing or whether it needs treatment?",
    "skin": "Could you examine this in person and tell me whether it is expected or needs treatment?",
    "xray": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "ct": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "mri": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "ultrasound": "Could this image be reviewed formally by a doctor who reads such images, and does the area described matter for my care?",
    "unknown": "Could you review this image with me and tell me whether it matters for my care?",
}
MAX_REVIEW_QUOTES = 2  # "One review raised this" questions: only the top few, never one per finding


def _join(items: Sequence[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _low(text: str) -> str:
    first = text.split(" ", 1)[0]
    return text if any(c.isupper() for c in first[1:]) else text[:1].lower() + text[1:]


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


def _slug(text: str) -> str:
    return "_".join(text.lower().replace("(", " ").replace(")", " ").replace(",", " ").split())


def _rank(priority: str | None, default: int = 2) -> Rank:
    return {"high": 1, "medium": 2, "low": 3}.get(priority or "", default)  # type: ignore[return-value]


def build_questions(
    nodes: Sequence[JourneyNode], cards: Sequence[MedCard], inp: object
) -> list[JourneyQuestion]:
    by_id = {n.id: n for n in nodes}
    current: list[JourneyQuestion] = []
    second: list[JourneyQuestion] = []

    def add(bucket: list[JourneyQuestion], rank: int, category: str, text: str, links: Sequence[str]) -> None:
        links = [x for x in dict.fromkeys(links) if x in by_id]
        if not links or any(_same(text, q.text) for q in bucket):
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

    tests = {n.meta["test"]: n for n in nodes if n.section == S_TESTS and "test" in n.meta}
    gaps = [n for n in nodes if n.section == S_MISSING]
    covered_gap_tests: set[str] = set()

    # ── medicines: the heart of the visit ──
    # The same question for many medicines is ONE question naming them (a long list of identical sentences hides
    # the questions that differ). With one or two medicines each keeps its own, with its dose.
    no_reason = [c for c in cards if not c.reason]
    many_no_reason = len(no_reason) >= MANY_MEDICINES
    if many_no_reason:
        add(
            current,
            1,
            "medicine",
            f"What is each of these medicines for, and where is it written in my records: "
            f"{_join([c.name for c in no_reason])}?",
            [c.id for c in no_reason],
        )
    taking = [c for c in cards if c.source != "description"]
    many_taking = len(taking) >= MANY_MEDICINES
    if many_taking:
        add(
            current,
            3,
            "medicine",
            f"How long have I been taking each of these medicines, and how long is each planned: "
            f"{_join([c.name for c in taking])}?",
            [c.id for c in taking],
        )
    for c in cards:
        cid, name, phrase = c.id, c.name, c.phrase
        absent = [cc.load().tests[t].short for t in c.absent_tests]
        if not c.reason and not many_no_reason:
            add(
                current,
                1,
                "medicine",
                f"What is the reason for {phrase}, and where is it written in my records?",
                [cid],
            )
        if absent:
            gap_links = [
                g.id
                for g in gaps
                if any(
                    g.id == f"gap_{_slug(a)}" or a.lower() in g.meta.get("item", "").lower() for a in absent
                )
            ]
            covered_gap_tests.update(a.lower() for a in absent)
            add(
                current,
                1,
                "medicine",
                f"Which recent results for {_join([_low(a) for a in absent])} support continuing {phrase}?",
                [cid, *gap_links],
            )
        present = [
            (n.meta["test"], n.meta["result"], n.id)
            for n in tests.values()
            if cc.match_test(n.meta["test"])
            and set(cc.medicine_groups_of(name))
            & set(cc.load().tests[cc.match_test(n.meta["test"]) or ""].reviewed_with)
        ]
        if present:
            test, result, nid = present[0]
            add(
                current,
                2,
                "medicine",
                f"Given my {test} of {result}, is {phrase} still appropriate for me? What evidence supports this dose?",
                [cid, nid],
            )
        elif not absent:
            add(
                current,
                2,
                "medicine",
                f"What evidence supports continuing {phrase}, and when will it be reviewed?",
                [cid],
            )
        if c.source != "description" and not many_taking:
            add(
                current,
                3,
                "medicine",
                f"How long have I been taking {name}, and how long is it planned?",
                [cid],
            )

    # ── results marked abnormal by the document ──
    for n in nodes:
        if n.section == S_TESTS and n.meta.get("marked"):
            flag = n.meta["marked"].removeprefix("The document marks this result as ").rstrip(".")
            add(
                current,
                1,
                "test",
                f"My {_low(n.meta['test'])} is marked {flag} ({n.meta['result']}). What does this mean for my treatment?",
                [n.id],
            )
    # ── a prescription that could not be read: ask for the real list, never guess ──
    if by_id.get("med_unread") is not None:
        add(
            current,
            1,
            "differing_records",
            "My prescription was not clear enough to read. Could you confirm which medicines, doses and timings "
            "I was prescribed?",
            ["med_unread"],
        )
    # ── records that differ ──
    disc = by_id.get("disc_medicines")
    if disc is not None:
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
                # The values the records give stay in the question, so each conflict is its own question.
                f"{n.text.replace(' Both are kept; neither has been chosen.', '').rstrip('.')}. Which one is correct for me?",
                [n.id],
            )
    # ── gaps ──
    for g in gaps:
        item = g.meta.get("item", "").lower()
        if any(a in item for a in covered_gap_tests) or item.startswith(
            ("the documented purpose", "the frequency", "the dose")
        ):
            continue
        if question := g.meta.get("question"):
            add(current, _rank(g.priority, 3), "missing_information", question, [g.id])
    # ── symptoms and treatment ──
    sym = [n for n in nodes if n.section == S_SYMPTOMS and n.id == "rel_symptoms"]
    cannot = by_id.get("rel_cannot")
    sym_text = ""
    if sym:
        sym_text = "; ".join(_low(n.text.split(": ", 1)[1].rstrip(".")) for n in sym if ": " in n.text)
    sym_names = [n.meta["label"] for n in nodes if n.meta.get("role") == "symptom" and n.meta.get("label")]
    if cannot is not None and sym_names:
        add(
            current,
            1,
            "symptoms_and_treatment",
            f"Symptoms I describe: {_join(sym_names)}. "
            "Do my symptoms fit my current treatment, or should another explanation be considered?",
            [cannot.id, "rel_symptoms"],
        )
    untreated = by_id.get("rel_notreatment")
    if untreated is not None and sym_names:
        add(
            current,
            1,
            "symptoms_and_treatment",
            f"What could explain the symptoms I describe ({_join(sym_names)}), and what should be checked first?",
            [untreated.id],
        )
        add(
            second,
            1,
            "symptoms_and_treatment",
            f"What could explain the symptoms I describe ({_join(sym_names)}), and which tests would you start with?",
            [untreated.id],
        )
    # ── what perspectives raised ──
    reports = getattr(inp, "reports", ())
    removed = getattr(inp, "removed_claims", ())
    n_spec = 0
    for r in reports:
        for q in sorted(r.questions, key=lambda x: x.priority):
            target = next(
                (
                    gid
                    for gid in (
                        *(f"persp_{r.specialist}_{x}" for x in q.linked_to),
                        *(f"miss_{r.specialist}_{x}" for x in q.linked_to),
                        *(f"unc_{r.specialist}_{x}" for x in q.linked_to),
                    )
                    if gid in by_id
                ),
                None,
            )
            if target is None or q.priority > 2 or n_spec >= 6:
                continue
            before = len(current)
            add(current, q.priority, "specialist", q.text, [target])
            n_spec += len(current) - before
    del removed

    # ── images: what a photograph or scan appears to show, asked about in the person's own case ──
    image_nodes = [n for n in nodes if n.meta.get("role") == "image_observation"]
    by_image: dict[str, list[JourneyNode]] = {}
    for n in image_nodes:
        by_image.setdefault(n.meta.get("image_id", ""), []).append(n)
    for obs in list(by_image.values())[:MAX_IMAGE_QUESTIONS]:
        first = obs[0]
        kind = first.meta.get("image_type", "unknown")
        ask = _IMAGE_ASK.get(kind, _IMAGE_ASK["unknown"])
        add(current, 2, "image", f"{first.meta.get('label', first.text).rstrip('.')}. {ask}", [first.id])
    crosses = [n for n in nodes if n.meta.get("role") == "image_crosscheck"]
    for image in dict.fromkeys(n.meta.get("image_id", "my image") for n in crosses):
        mine = [n for n in crosses if n.meta.get("image_id", "my image") == image]
        differ = [n for n in mine if n.meta.get("kind") == "contradiction"]
        if differ:
            named = [n.meta.get("sign", "this") for n in differ]
            none_of = " or no ".join(named)
            add(
                current,
                1,
                "image",
                f"I wrote that there is no {none_of}, while {image} appears to show "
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
            named_signs = _join([n.meta.get("sign", "this") for n in same])
            add(
                current,
                1,
                "image",
                f"I described that it is getting worse, and {image} appears to show {named_signs}. Could you examine "
                "whether this is normal healing or whether there are signs that need treatment?",
                [n.id for n in same],
            )

    # ── second-opinion doctor: the questions that matter most ──
    med_ids = [c.id for c in cards]
    names = [c.name for c in cards]
    conditions = [n.meta["label"] for n in nodes if n.meta.get("role") == "condition" and n.meta.get("label")]
    described = any(n.meta.get("role") == "condition" and n.meta.get("from") == "description" for n in nodes)
    if cards:
        scope = (
            f"I described {_join(conditions)}."
            if described
            else (
                f"My records document {_join(conditions)}."
                if conditions
                else "Please consider my latest results."
            )
        )
        add(
            second,
            1,
            "medicine",
            f"I take {_join(names)}. {scope} Is each of my medicines still appropriate for me?",
            med_ids,
        )
        add(
            second,
            1,
            "medicine",
            "What evidence supports continuing each of my medicines at its current dose?",
            med_ids,
        )

    def name_of(g: JourneyNode) -> str:
        return g.meta.get("short") or g.meta.get("item") or g.text.rstrip(".")

    # Only results and tests are named here; a gap about wording or dates is not "something I could not find".
    findable = [
        g for g in gaps if not g.id.startswith(("cmiss_", "gap_image_")) and not is_sentence_like(name_of(g))
    ]
    shown = [name_of(g) for g in findable if g.priority in ("medium", "high")][:4] or [
        name_of(g) for g in findable
    ][:4]
    if findable:
        add(
            second,
            1,
            "missing_information",
            f"I could not find {_join([_low(s) for s in shown])} in my records. "
            "Are any important results missing before my treatment is judged?",
            [g.id for g in findable],
        )
    if cannot is not None and sym_names:
        add(
            second,
            1,
            "symptoms_and_treatment",
            f"Symptoms I describe: {_join(sym_names)}. "
            "Do my symptoms fit my current treatment, or should another explanation be considered?",
            [cannot.id, "rel_symptoms"],
        )
    quoted = 0
    for n in nodes:
        if (
            n.section == S_SPECIALISTS
            and n.priority == "high"
            and n.id != "spec_counts"
            and not n.id.startswith("spec_")
            and quoted < MAX_REVIEW_QUOTES
            and len(n.text.split())
            <= MAX_QUOTE_WORDS  # a long clinical sentence reads too hard as a question
        ):
            quoted += 1
            add(
                second,
                1,
                "specialist",
                f"A review of my records noted: “{n.text.rstrip('.')}.” Does this matter for me?",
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
    if disc is not None:
        add(
            second,
            1,
            "differing_records",
            "My records and my own list of medicines differ. Which medicines should be on my list, and why?",
            ["disc_medicines"],
        )
    if by_image:
        images_named = _join(list(by_image)[:MAX_IMAGE_QUESTIONS])
        add(
            second,
            1,
            "image",
            f"I uploaded {images_named}. Could you look at {'it' if len(by_image) == 1 else 'them'} together with my "
            "records and my description, and tell me which parts matter for my care?",
            [n.id for n in image_nodes][:20],
        )
    del sym_text
    return _select(current, second)


def _select(current: list[JourneyQuestion], second: list[JourneyQuestion]) -> list[JourneyQuestion]:
    """A few genuinely useful questions for the WHOLE report, not per audience.

    One pool, deduplicated across both audiences (a second-opinion question that restates a current-doctor one is
    dropped). A disagreement between reviews or a difference between records comes first and is never cut to meet the
    target; everything else competes by priority. Normally at most MAX_TOTAL questions; MUST_KEEP items may take the
    list up to MAX_TOTAL_HARD."""
    pool = sorted(
        [*current, *second],
        key=lambda q: (q.category not in MUST_KEEP, q.priority, q.audience != "current_doctor"),
    )
    picked: list[JourneyQuestion] = []
    for q in pool:
        if any(_same(q.text, k.text) for k in picked):
            continue
        picked.append(q)
    must = [q for q in picked if q.category in MUST_KEEP][:MAX_TOTAL_HARD]
    rest = [q for q in picked if q.category not in MUST_KEEP]
    kept = must + rest[: max(MAX_TOTAL - len(must), 0)]
    order = {id(q): i for i, q in enumerate(kept)}
    # Present in the order the pool ranked them, current-doctor questions before second-opinion ones at equal rank.
    return sorted(kept, key=lambda q: (q.audience != "current_doctor", order[id(q)]))
