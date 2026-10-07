"""The interim clinical review: from verified specialist claims to a structured synthesis.

The reviewer is an AI and says so. It is not a doctor, issues no diagnosis and no instruction. What this module
guarantees, whatever a reviewer model returns:

1. Only claims that survived verification can be used. An item that rests on a removed claim, or on an id that
   does not exist, is dropped (never repaired by guessing).
2. Every item is linted (`output_lint`): no stop/start/change, no "doctor is wrong", no winner, no unsupported
   certainty, no invented citation.
3. Disagreement and missing information are PRESERVED by construction: any cross-review row of those kinds
   that no reviewer item covers is added back as a fixed-text item. A model cannot smooth a conflict away.
4. Every item is RE-VERIFIED against what it cites (`verify_items`), with the same deterministic floor evidence
   verification uses: a valid citation is not enough. The numbers an item states must appear in the cited
   record, the item must share its content with the cited claims, the record's own facts and the cross-review
   rows it rests on, and it may not turn an affirmative record into a negative statement. An item that fails
   is removed (counted by reason, text never kept); it is never "repaired".
5. If the reviewer is unavailable or unusable, a fallback synthesis is assembled from the verified claims
   themselves (`produced_by: "fallback"`): nothing is invented and the pipeline continues.
"""

import json
from collections.abc import Iterable, Mapping

from app.evidence.contracts import EvidenceItem
from app.orchestration.contracts import ReviewItem, ReviewModelOutput, SynthesisArtifact
from app.orchestration.verification import PARTIAL, negates, overlap_ratio, unsupported_numbers
from app.orchestration.wire import make
from app.safety.output_lint import TextKind, lint_text
from app.schemas.cross_review import CrossReviewData, MatrixRow
from app.schemas.evidence import Claim
from app.schemas.specialist_report import SpecialistReport
from app.schemas.synthesis import RubricRow, Synthesis, SynthesisGroup, SynthesisItem, SynthesisReviewer

RUBRIC = [
    RubricRow(factor="Evidence from your own documents comes first", weight="highest"),
    RubricRow(factor="How well each statement was checked against the record", weight="high"),
    RubricRow(factor="Disagreements are kept visible, never voted away", weight="fixed"),
    RubricRow(factor="Missing information and uncertainty are stated, not filled in", weight="fixed"),
]
# Which report sections a synthesis group may be placed in (a reviewer's hint must be one of these).
SECTIONS_FOR_GROUP: dict[str, tuple[int, ...]] = {
    "fact": (1, 2, 4, 6, 7),
    "interpretation": (8, 9, 11),
    "agreement": (13,),
    "disagreement": (14,),
    "missing": (10,),
    "uncertainty": (9,),
    "clarification": (11, 17),
    "medication": (6, 11),
    "proposal": (7,),
}
# A reviewer rewrites a fact in the patient's voice ("Your records show you take ..."), so the record's own words
# are a smaller share of the sentence than in a specialist's claim: 0.4 here, against 0.6 for a specialist claim.
FACT_OVERLAP = 0.4
_STATUS_CONFIDENCE = {"supported": "high", "partially_supported": "moderate", "unclear": "low"}


# The reviewer is asked in bounded batches: one request never carries every perspective's claims. 30 claims is about
# what one answer of `max_output_tokens=3000` can synthesise (an item is roughly 100-150 tokens), and 12 batches cover
# 360 claims, far more than 51 perspectives produce; claims beyond that are not sent but are never dropped (see
# `fallback_items`: the deterministic synthesis carries them).
REVIEW_BATCH_CLAIMS = 30
MAX_REVIEW_BATCHES = 12


def partition_claims(claims: Iterable[Claim], agent_order: Iterable[str]) -> list[list[Claim]]:
    """Batches of at most REVIEW_BATCH_CLAIMS usable claims. A perspective's claims stay together (a perspective
    with more claims than one batch is split), and perspectives follow the registry's order, so related specialties
    (a family's neighbours in the registry) share a batch. Every usable claim is in exactly one batch."""
    by_agent: dict[str, list[Claim]] = {}
    for c in usable(claims):
        by_agent.setdefault(c.agent, []).append(c)
    order = [a for a in agent_order if a in by_agent] + sorted(set(by_agent) - set(agent_order))
    batches: list[list[Claim]] = []
    current: list[Claim] = []
    for agent in order:
        group = by_agent[agent]
        while len(group) > REVIEW_BATCH_CLAIMS:
            if current:
                batches.append(current)
                current = []
            batches.append(group[:REVIEW_BATCH_CLAIMS])
            group = group[REVIEW_BATCH_CLAIMS:]
        if len(current) + len(group) > REVIEW_BATCH_CLAIMS:
            batches.append(current)
            current = []
        current.extend(group)
    if current:
        batches.append(current)
    return batches


def assign_rows(batches: list[list[Claim]], rows: Iterable[MatrixRow]) -> list[list[MatrixRow]]:
    """Each cross-review row goes to every batch whose claims (or the record items they cite) it relates to; a row
    that relates to none (a missing-information row, say) goes to the first batch. No row is left out."""
    out: list[list[MatrixRow]] = [[] for _ in batches]
    if (
        not batches
    ):  # no usable claim at all: nothing to ask the reviewer, and the rows stay in the cross-review
        return out
    cited = [{c.id for c in b} | {f for c in b for f in c.patient_fact_ids} for b in batches]
    for row in rows:
        linked = {row.id, *row.item_ids}
        hits = [i for i, ids in enumerate(cited) if linked & ids] or [0]
        for i in hits:
            out[i].append(row)
    return out


def batch_body(batch: list[Claim], rows: Iterable[MatrixRow]) -> str:
    """The reviewer's input for one batch: its claims and the cross-review rows that relate to them."""
    return json.dumps(
        {
            "claims": [{"id": c.id, "text": c.text, "kind": c.kind, "status": c.status} for c in batch],
            "cross_review": [
                {"id": r.id, "topic": r.topic, "relationship": r.relationship, "summary": r.summary}
                for r in rows
            ],
        },
        ensure_ascii=False,
    )


def usable(claims: Iterable[Claim]) -> list[Claim]:
    return [c for c in claims if not c.removed]


def known_ids(
    claims: Iterable[Claim], cross: CrossReviewData, reports: Iterable[SpecialistReport]
) -> tuple[set[str], set[str]]:
    """(ids a reviewer item may cite, ids of removed claims it may not)."""
    claims = list(claims)
    ok: set[str] = {c.id for c in claims if not c.removed}
    for c in claims:
        if not c.removed:
            ok.update(c.patient_fact_ids)
            ok.update(c.external_source_ids)
    for row in cross.rows:
        ok.add(row.id)
        ok.update(row.item_ids)
    for r in reports:
        for u in r.uncertainties:
            ok.add(f"unc_{r.specialist}_{u.id}")
        for m in r.missing_info:
            ok.add(f"miss_{r.specialist}_{m.id}")
    removed = {c.id for c in claims if c.removed}
    return ok - removed, removed


def validate_items(
    items: Iterable[ReviewItem], claims: list[Claim], ok_ids: set[str], removed_ids: set[str]
) -> tuple[list[ReviewItem], dict[str, int]]:
    claim_by_id = {c.id: c for c in claims}
    kept: list[ReviewItem] = []
    dropped: dict[str, int] = {}
    seen: set[str] = set()

    def drop(code: str) -> None:
        dropped[code] = dropped.get(code, 0) + 1

    for item in items:
        if any(d in removed_ids for d in item.derived_from):
            drop("uses_removed_claim")
            continue
        if not all(d in ok_ids for d in item.derived_from):
            drop("unknown_source_id")
            continue
        kind: TextKind = item.kind
        if lint_text(item.text, kind):
            drop("unsafe_text")
            continue
        norm = " ".join(item.text.casefold().split())
        if norm in seen:
            drop("duplicate")
            continue
        seen.add(norm)
        cited_claims = [claim_by_id[d] for d in item.derived_from if d in claim_by_id]
        if item.kind == "external_evidence" and not any(c.external_source_ids for c in cited_claims):
            drop("external_without_source")
            continue
        if item.kind == "patient_fact" and not (
            any(c.patient_fact_ids for c in cited_claims)
            or any(d.startswith("f_") or d in ok_ids for d in item.derived_from)
        ):
            item = item.model_copy(update={"kind": "interpretation"})
        kept.append(item)
    return kept, dropped


def _source_pool(
    item: ReviewItem,
    claim_by_id: Mapping[str, Claim],
    cross: CrossReviewData,
    reports: Iterable[SpecialistReport],
    evidence_by_fact: Mapping[str, EvidenceItem],
    record_text: Mapping[str, str],
) -> str:
    """Everything the item's citations actually say: the cited claims (already verified), the record items and
    structured facts under them, the cross-review rows, and the specialists' own uncertainties / gaps."""
    parts: list[str] = []
    reports = list(reports)
    rows = {r.id: r for r in cross.rows}
    row_by_item: dict[str, list[str]] = {}
    for r in cross.rows:
        for i in r.item_ids:
            row_by_item.setdefault(i, []).append(r.id)

    def add_fact(fact_id: str) -> None:
        ev = evidence_by_fact.get(fact_id.removeprefix("ev_"))
        if ev is not None:
            parts.append(ev.snippet)
        if fact_id in record_text:
            parts.append(record_text[fact_id])

    for d in item.derived_from:
        claim = claim_by_id.get(d)
        if claim is not None and not claim.removed:
            parts.append(claim.text)
            for fid in claim.patient_fact_ids:
                add_fact(fid)
        add_fact(d)
        row = rows.get(d)
        if row is not None:
            parts.append(row.topic)
            parts.append(row.summary)
            parts.extend(p.reasoning for p in row.perspectives)
        for rid in row_by_item.get(d, ()):
            parts.append(rows[rid].topic)
        for rep in reports:
            for u in rep.uncertainties:
                if d == f"unc_{rep.specialist}_{u.id}":
                    parts.append(u.text)
            for m in rep.missing_info:
                if d == f"miss_{rep.specialist}_{m.id}":
                    parts.extend([m.item, m.why_it_matters])
    return " ".join(p for p in parts if p)


def verify_items(
    items: Iterable[ReviewItem],
    claims: list[Claim],
    cross: CrossReviewData,
    reports: Iterable[SpecialistReport],
    evidence: Iterable[EvidenceItem],
    record_text: Mapping[str, str],
) -> tuple[list[ReviewItem], dict[str, int]]:
    """Re-verify reviewer items against what they cite. Returns (items that hold, dropped-by-reason)."""
    claim_by_id = {c.id: c for c in claims}
    reports = list(reports)
    by_fact = {e.id.removeprefix("ev_"): e for e in evidence}
    kept: list[ReviewItem] = []
    dropped: dict[str, int] = {}

    def drop(code: str) -> None:
        dropped[code] = dropped.get(code, 0) + 1

    for item in items:
        pool = _source_pool(item, claim_by_id, cross, reports, by_fact, record_text)
        if not pool.strip():
            drop("reviewer_no_checkable_source")
            continue
        if unsupported_numbers(item.text, pool):
            drop("reviewer_number_not_in_source")
            continue
        # A fact restates the record and must stay close to it; an interpretation may add connecting words.
        need = FACT_OVERLAP if item.kind == "patient_fact" else PARTIAL
        if overlap_ratio(item.text, pool) < need:
            drop("reviewer_not_supported_by_source")
            continue
        if negates(item.text) and not negates(pool):
            drop("reviewer_negation_not_in_source")
            continue
        kept.append(item)
    return kept, dropped


def fallback_items(claims: list[Claim]) -> list[ReviewItem]:
    out: list[ReviewItem] = []
    for c in usable(claims):
        group: SynthesisGroup = "fact" if c.kind == "patient_fact" else "interpretation"
        out.append(
            make(
                ReviewItem,
                text=c.text,
                kind=c.kind,
                group=group,
                confidence=_STATUS_CONFIDENCE.get(c.status, "low"),
                flag="uncertain" if c.status == "unclear" else None,
                derived_from=[c.id],
            )
        )
    return out


def _covered(row_ids: set[str], items: Iterable[ReviewItem], groups: set[str]) -> bool:
    return any(i.group in groups and row_ids & set(i.derived_from) for i in items)


def preserve(items: list[ReviewItem], cross: CrossReviewData) -> list[ReviewItem]:
    """Add back, as fixed-text items, every disagreement / medication conflict / missing item the reviewer left out."""
    out = list(items)
    for row in cross.rows:
        ids = {row.id, *row.item_ids}
        if row.relationship == "disagreement" and not _covered(ids, out, {"disagreement"}):
            out.append(
                make(
                    ReviewItem,
                    text=f"Records or perspectives differ here, and both views are kept: {row.topic}",
                    kind="interpretation",
                    group="disagreement",
                    confidence="moderate",
                    flag="disagreement",
                    derived_from=[row.id],
                )
            )
        elif row.relationship == "medication_conflict" and not _covered(ids, out, {"medication"}):
            out.append(
                make(
                    ReviewItem,
                    text=f"A medicine point to discuss with your prescriber: {row.topic}",
                    kind="interpretation",
                    group="medication",
                    confidence="moderate",
                    derived_from=[row.id],
                )
            )
        elif row.relationship == "missing_info" and not _covered(ids, out, {"missing"}):
            out.append(
                make(
                    ReviewItem,
                    text=row.topic.replace("Missing: ", "Not in your records: ", 1),
                    kind="interpretation",
                    group="missing",
                    confidence="high",
                    flag="missing",
                    derived_from=[row.id],
                )
            )
    return out


def assemble(
    run_id: str,
    items: list[ReviewItem],
    cross: CrossReviewData,
    *,
    produced_by: str,
    reviewer: SynthesisReviewer,
    dropped: dict[str, int],
) -> SynthesisArtifact:
    final = preserve(items, cross)
    syn_items: list[SynthesisItem] = []
    hints: dict[str, int] = {}
    for n, item in enumerate(final, start=1):
        sid = f"syn_{n}"
        syn_items.append(
            make(
                SynthesisItem,
                id=sid,
                text=item.text,
                kind=item.kind,
                group=item.group,
                confidence=item.confidence,
                flag=item.flag,
                derived_from=item.derived_from,
                impact=item.impact,
            )
        )
        if item.section is not None and item.section in SECTIONS_FOR_GROUP.get(item.group, ()):
            hints[sid] = item.section
    return SynthesisArtifact(
        schema_version="synthesis_artifact.v1",
        synthesis=Synthesis(id=f"synthesis_{run_id}", reviewer=reviewer, items=syn_items, rubric=RUBRIC),
        section_hints=hints,
        produced_by="model" if produced_by == "model" else "fallback",
        dropped=dropped,
    )


def model_output_items(output: ReviewModelOutput) -> list[ReviewItem]:
    return list(output.items)
