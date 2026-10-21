"""Journey sections 8-12: image limits, sources, uncertainty and the ranked issues."""

from collections import defaultdict
from collections.abc import Sequence

from app.docintel.normalize import NormalizedFact
from app.orchestration import image_crosscheck
from app.orchestration.journey_base import BuilderBase
from app.orchestration.journey_models import (
    S_ISSUES,
    S_MISSING,
    S_RECORDS,
    S_SAFETY,
    S_SOURCES,
    S_SUMMARY,
    Priority,
)
from app.orchestration.journey_support import (
    _PRIORITY_ORDER,
    _REVIEWER_RAISED,
    MAX_CITED_FACTS,
    MAX_GAP_PRIORITIES,
    MAX_ISSUES,
    _a,
    _node,
    _sentence,
    ev,
    join,
    similar,
)
from app.orchestration.own_description import is_own_description


class ClosingSections(BuilderBase):
    def images_section(self) -> None:
        by_image: dict[str, list[NormalizedFact]] = defaultdict(list)
        for f in self.img_facts:
            by_image[self.images[f.doc_id].image_id].append(f)
        ok = [e for e in self.images.values() if e.status == "ok"]
        for e in sorted(self.images.values(), key=lambda x: x.image_id):
            facts = by_image.get(e.image_id, [])
            if e.status == "ok":
                quality = {
                    "adequate": "Image quality is adequate.",
                    "limited": "Image quality is limited, so what can be seen is limited too.",
                    "insufficient": "The image quality is insufficient for reliable assessment.",
                }[e.quality.rating]
                self.add(
                    _node(
                        f"img_{e.image_id}",
                        S_RECORDS,
                        f"{e.image_id} is {_a(e.label)} {e.label}. {quality}",
                        "interpretation",
                        [ev(f.fact_id) for f in facts] or [],
                        flag=None if e.quality.rating == "adequate" else "uncertain",
                        meta={
                            "role": "image",
                            "source_type": "image_observation",
                            "image_id": e.image_id,
                            "image_type": e.image_type,
                            "quality": e.quality.rating,
                        },
                    )
                )
                if e.quality.rating != "adequate":
                    insufficient = e.quality.rating == "insufficient"
                    self.add(
                        _node(
                            f"gap_image_{e.image_id}",
                            S_MISSING,
                            f"A clearer photograph or an in-person look for {e.image_id}",
                            "interpretation",
                            [],
                            flag="missing",
                            priority="medium" if insufficient else "low",
                            meta={
                                "item": f"A clearer image for {e.image_id}",
                                "short": f"a clearer image for {e.image_id}",
                                "why": "The image quality "
                                + ("is insufficient" if insufficient else "is limited")
                                + ", so little or nothing can be said from it.",
                                "decision": "Whether the area can be judged from a photograph at all.",
                                "question": f"Could you look at the area shown in {e.image_id} in person, "
                                "or would a clearer image help?",
                                "raised_by": "A check of your images",
                            },
                        )
                    )
                for f in facts:
                    self.add(
                        _node(
                            f"imgobs_{f.fact_id}",
                            S_RECORDS,
                            _sentence(f.label),
                            "patient_fact",
                            [ev(f.fact_id)],
                            meta={
                                "role": "image_observation",
                                "source_type": "image_observation",
                                "image_id": e.image_id,
                                "image_type": e.image_type,
                                "label": f.label,
                            },
                        )
                    )
            else:
                self.add(
                    _node(
                        f"imgfail_{e.image_id}",
                        S_SAFETY,
                        f"Image analysis could not be completed for {e.image_id}. Specialist review continued "
                        "using the other available case information.",
                        "interpretation",
                        [],
                        flag="uncertain",
                        meta={"role": "image_failed", "image_id": e.image_id},
                    )
                )
                self.add(
                    _node(
                        f"gap_image_{e.image_id}",
                        S_MISSING,
                        f"{e.image_id} could not be analysed",
                        "interpretation",
                        [],
                        flag="missing",
                        priority="medium",
                        meta={
                            "item": f"Analysis of {e.image_id}",
                            "short": f"an analysis of {e.image_id}",
                            "why": "The image could not be read, so nothing in it is part of this report.",
                            "decision": "Whether what the image shows matters to your care.",
                            "question": f"Could the area shown in {e.image_id} be looked at in person?",
                            "raised_by": "A check of your images",
                        },
                    )
                )
        if ok:
            kinds = join([f"{e.image_id} ({e.label})" for e in ok])
            self.add(
                _node(
                    "sum_images",
                    S_SUMMARY,
                    _sentence(f"You uploaded {'an image' if len(ok) == 1 else 'images'}: {kinds}"),
                    "interpretation",
                    [ev(f.fact_id) for f in self.img_facts][:20] or [],
                    meta={"role": "images", "source_type": "image_observation"},
                )
            )
        # What was written against what an image appears to show.
        observed = [
            image_crosscheck.Observation(f.fact_id, self.images[f.doc_id].image_id, f.label)
            for f in self.img_facts
        ]
        for finding in image_crosscheck.crosscheck(self.inp.own_text, observed):
            ids = [ev(x) for x in finding.fact_ids]
            image = join(list(finding.image_ids))
            if finding.kind == "contradiction":
                text = _sentence(
                    f"Your description says there is no {finding.sign}, while {image} appears to show "
                    f"{finding.sign}. The image alone cannot establish what it is, so a clinician should look "
                    "at it in person"
                )
                why = "Two sources differ, and neither is assumed to be right."
                flag, priority = "disagreement", "high"
            elif finding.kind == "appearance":
                # The soft tier: two descriptions that may differ. It never says what the area is, and never
                # that the person is wrong; it only suggests showing it to a doctor.
                text = _sentence(
                    f"Your description says {finding.says}, while {image} appears to show "
                    f"{_a(finding.appearance)} {finding.appearance} area. The image alone cannot show what it "
                    "is, so it is worth showing to a doctor"
                )
                why = "Two descriptions may differ, and neither is assumed to be right."
                flag, priority = "uncertain", "medium"
            else:
                text = _sentence(
                    f"Your description says it is getting worse, and {image} appears to show {finding.sign}. "
                    "These two sources point the same way, which is worth showing to a doctor"
                )
                why = "Two separate sources point the same way; neither shows the cause."
                flag, priority = "uncertain", "medium"
            node_id = f"imgx_{finding.kind}_{finding.sign.replace(' ', '_')}"
            self.add(
                _node(
                    node_id,
                    S_RECORDS,
                    text,
                    "interpretation",
                    ids,
                    flag=flag,
                    priority=priority,
                    meta={
                        "role": "image_crosscheck",
                        "kind": finding.kind,
                        "sign": finding.sign,
                        "image_id": image,
                        "patient_says": finding.patient_sentence,
                        **(
                            {
                                "says": finding.says,
                                "appearance_phrase": f"{_a(finding.appearance)} {finding.appearance} area",
                            }
                            if finding.kind == "appearance"
                            else {}
                        ),
                        "source_type": "image_observation",
                    },
                )
            )
            self.issue(priority, text, why, [node_id])  # type: ignore[arg-type]

    # ═══ 11/12. sources and what cannot be determined ═══
    def sources(self) -> None:
        by_doc: dict[str, list[NormalizedFact]] = defaultdict(list)
        for f in [*self.facts.values(), *self.img_facts]:
            by_doc[f.doc_id].append(f)
        n = 0
        for doc_id, fs in sorted(by_doc.items(), key=lambda kv: (not is_own_description(kv[0]), kv[0])):
            pages = sorted({f.page for f in fs})
            shown = join([str(p) for p in pages])
            if is_own_description(doc_id):
                text = f"Your own description of your case (page {shown})."
            elif doc_id in self.images:
                text = f"Your uploaded image {self.images[doc_id].image_id} (page {shown})."
            else:
                n += 1
                text = f"Your uploaded document {n} ({'page' if len(pages) == 1 else 'pages'} {shown})."
            self.add(
                _node(
                    f"src_{doc_id}",
                    S_SOURCES,
                    text,
                    "patient_fact",
                    [ev(f.fact_id) for f in fs],
                    meta={"doc_id": doc_id, "pages": ", ".join(str(p) for p in pages), "facts": str(len(fs))},
                )
            )

    def uncertainty(self) -> None:
        listed = [c for c in self.med_cards if c.source != "description"] or self.med_cards
        cannot: list[str] = []
        if any(not c.reason for c in listed):
            cannot.append("why each medicine is used")
        if listed:
            cannot.append("whether each dose is right for you")
        if self.symptoms and listed:
            cannot.append("whether your symptoms fit your treatment")
        if cannot:
            self.add(
                _node(
                    "unc_cannot",
                    S_SAFETY,
                    _sentence(f"From your records alone, Agent Jenny cannot tell {join(cannot)}"),
                    "interpretation",
                    [x for c in listed for x in c.evidence] + [ev(f.fact_id) for f in self.symptoms],
                    flag="uncertain",
                )
            )
        read = [e for e in self.images.values() if e.status == "ok"]
        if read:
            self.add(
                _node(
                    "unc_images",
                    S_SAFETY,
                    "An image is described only as it appears. A photograph or a scan cannot show what causes "
                    "what is visible, and Agent Jenny cannot make a diagnosis from one.",
                    "interpretation",
                    [ev(f.fact_id) for f in self.img_facts][:20] or [],
                    flag="uncertain",
                    meta={"role": "image_limits"},
                )
            )
            for e in read:
                for i, text in enumerate(e.limitations[:3], start=1):
                    self.add(
                        _node(
                            f"imglim_{e.image_id}_{i}",
                            S_SAFETY,
                            f"{e.image_id}: {text}",
                            "interpretation",
                            [ev(f.fact_id) for f in self.img_facts if f.doc_id == e.doc_id][:MAX_CITED_FACTS]
                            or [],
                            flag="uncertain",
                            meta={"role": "image_limits", "image_id": e.image_id},
                        )
                    )
        if self.dropped_image_claims:
            self.add(
                _node(
                    "unc_image_claims",
                    S_SAFETY,
                    _sentence(
                        f"{self.dropped_image_claims} "
                        f"{'statement' if self.dropped_image_claims == 1 else 'statements'} about images "
                        "left out, because an image alone cannot support a diagnosis or a certainty"
                    ),
                    "interpretation",
                    [ev(f.fact_id) for f in self.img_facts][:20] or [],
                    flag="uncertain",
                    meta={"role": "image_limits"},
                )
            )
        gaps = [n for n in self.nodes if n.section == S_MISSING]
        if gaps:
            self.add(
                _node(
                    "unc_missing",
                    S_SAFETY,
                    f"{len(gaps)} {'item is' if len(gaps) == 1 else 'items are'} missing from your records. "
                    "They are listed in the section on missing information, with the question to ask for each.",
                    "interpretation",
                    [g.id for g in gaps],
                    flag="missing",
                )
            )
        seen: list[str] = []
        for r in self.reports:
            for u in r.uncertainties:
                if u.impact == "low" or len(seen) >= 4 or any(similar(u.text, x) for x in seen):
                    continue
                seen.append(u.text)
                self.add(
                    _node(
                        f"j_unc_{r.specialist}_{u.id}",
                        S_SAFETY,
                        _sentence(f"The {r.name} perspective was unsure: {u.text}"),
                        "interpretation",
                        [f"unc_{r.specialist}_{u.id}"],
                        flag="uncertain",
                    )
                )
        shown_notes = [
            n
            for n in self.ctx.uncertainties
            if not (
                (fact := self.facts.get(n.fact_id)) is not None
                and is_own_description(fact.doc_id)
                and n.text.startswith(("the date", "low extraction"))
            )
        ]
        for note in shown_notes[:3]:
            self.add(
                _node(
                    f"func_{note.fact_id}",
                    S_SAFETY,
                    _sentence(f"A detail in your records is uncertain: {note.text}"),
                    "interpretation",
                    [ev(note.fact_id)],
                    flag="uncertain",
                )
            )

    # ═══ 8. priority list ═══
    def priorities(self) -> None:
        # Within one priority, a point a reviewer rated a material concern comes before a routine record
        # discrepancy or a missing detail, so it is neither pushed down the list nor cut by the cap. This orders by
        # the reviewers' own importance label; it is NOT clinical triage (see docs/report-quality-and-regression.md).
        def tier(derived: Sequence[str]) -> int:
            return 0 if any(d.startswith(_REVIEWER_RAISED) for d in derived) else 1

        ranked = sorted(
            enumerate(self.issues), key=lambda p: (_PRIORITY_ORDER[p[1][0]], tier(p[1][3]), p[0])
        )[:MAX_ISSUES]
        shown_gaps = 0
        kept: list[tuple[int, tuple[Priority, str, str, list[str]]]] = []
        for pair in ranked:
            text = pair[1][1]
            if "not in your records" in text or "No reason" in text:
                # "Not in your records" lines are already listed, one by one, in the missing-information section
                # (each with its question). Priorities lists only the few that rank highest, so real concerns are
                # not buried under a long copy of that list. Nothing is deleted: the section keeps every item.
                shown_gaps += 1
                if shown_gaps > MAX_GAP_PRIORITIES and pair[1][0] != "high":
                    continue
            kept.append(pair)
        for n, (_, (priority, text, why, derived)) in enumerate(kept, start=1):
            gap = "not in your records" in text or "No reason" in text
            self.add(
                _node(
                    f"issue_{n}",
                    S_ISSUES,
                    text,
                    "interpretation",
                    derived,
                    flag="missing" if gap else None,
                    priority=priority,
                    meta={"why": why},
                )
            )
