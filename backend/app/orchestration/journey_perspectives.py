"""Journey section 7: what the specialist, interim and reviewer perspectives found."""

from collections import Counter, defaultdict

from app.orchestration.conflict_text import restates
from app.orchestration.image_evidence import definitive_claim, unsupported_image_statement
from app.orchestration.journey_base import BuilderBase
from app.orchestration.journey_models import (
    S_ISSUES,
    S_MEDICINES,
    S_MISSING,
    S_RECORDS,
    S_SAFETY,
    S_SPECIALISTS,
    S_SUMMARY,
    S_SYMPTOMS,
    S_TESTS,
    Priority,
    SpecialistOutcome,
)
from app.orchestration.journey_support import (
    _HIGH_CONCERNS,
    MAX_HIGH_SPECIALIST_FINDINGS,
    MAX_INTERIM_FINDINGS,
    MAX_REVIEW_MISSING,
    MAX_SPECIALIST_FINDINGS,
    MIN_OTHER_SPECIALIST_FINDINGS,
    _content_words,
    _node,
    _sentence,
    covered_by,
    ev,
    join,
    lower_first,
    near_duplicate,
    similar,
)
from app.orchestration.outcomes import classify_all, interpretations, medication_concerns


class PerspectiveSections(BuilderBase):
    def specialists(self) -> list[SpecialistOutcome]:
        outcomes = classify_all(
            self.reports,
            self.inp.unavailable,
            dict(self.inp.names),
            self.removed,
            data_available=bool(self.facts) or bool(self.img_facts),
        )
        by_outcome: dict[str, list[SpecialistOutcome]] = defaultdict(list)
        for o in outcomes:
            by_outcome[o.outcome].append(o)
        counts = {k: len(v) for k, v in by_outcome.items()}
        ran = [o for o in outcomes if o.outcome != "unable_to_complete"]
        if outcomes:
            self.add(
                _node(
                    "spec_counts",
                    S_SPECIALISTS,
                    f"{len(outcomes)} reviews were asked and {len(ran)} completed. "
                    f"{counts.get('material_concern', 0)} raised a material concern, "
                    f"{counts.get('discussion_point', 0)} raised a point to discuss, "
                    f"{counts.get('needs_information', 0)} needed more information, "
                    f"{counts.get('no_material_concern', 0)} found nothing to raise and "
                    f"{counts.get('unable_to_complete', 0)} could not be completed.",
                    "interpretation",
                    [r.id for r in self.reports][:50],
                    meta={k: str(v) for k, v in counts.items()}
                    | {"asked": str(len(outcomes)), "completed": str(len(ran))},
                )
            )
        # Meaningful findings: interpretations (not repeated record facts), merged across perspectives.
        image_fact_ids = {i.fact_id for i in self.img_facts}
        merged: list[tuple[str, int, list[str], list[str]]] = []  # text, importance rank, names, ids
        for r in self.reports:
            for f in interpretations(r, self.removed):
                if unsupported_image_statement(f.statement) or (
                    set(f.fact_refs) & image_fact_ids and definitive_claim(f.statement)
                ):
                    # A photograph or scan cannot support a diagnosis or a certainty: the statement stays in the
                    # specialist's own record but is not shown as a finding.
                    self.drop_image_claim(f.statement)
                    continue
                pid = f"persp_{r.specialist}_{f.id}"
                rank = {"high": 0, "medium": 1, "low": 2}[f.importance]
                restated = self._restated_record_node(f.statement, strict=rank == 0)
                if restated is not None:
                    # Only repeats what the records section already says ("The patient is taking X, Y and Z"):
                    # it adds no finding. Its source is kept on that entry, so it stays traceable, not lost.
                    self.nodes[self.nodes.index(restated)] = restated.model_copy(
                        update={"derived_from": [*restated.derived_from, pid]}
                    )
                    continue
                hit = next((i for i, m in enumerate(merged) if similar(m[0], f.statement)), None)
                if hit is None:
                    merged.append((f.statement, rank, [r.name], [pid]))
                else:
                    t, rk, ns, ids = merged[hit]
                    merged[hit] = (t, min(rk, rank), [*ns, r.name], [*ids, pid])
        # Near-duplicate HIGH-importance groups say the same thing in different words: they become one group (every
        # id is kept), so the list of important points stays short without losing any.
        high_groups: list[tuple[str, int, list[str], list[str]]] = []
        for group in (m for m in merged if m[1] == 0):
            twin = next((i for i, h in enumerate(high_groups) if near_duplicate(h[0], group[0])), None)
            if twin is None:
                high_groups.append(group)
            else:
                t, rk, ns, ids = high_groups[twin]
                high_groups[twin] = (t, rk, [*ns, *group[2]], [*ids, *group[3]])
        rest = [m for m in merged if m[1] != 0]
        rest.sort(key=lambda m: (m[1], -len(m[2])))
        high_groups.sort(key=lambda m: -len(set(m[2])))
        # A high-importance point is never dropped. Lower-importance points are capped; if the high ones alone pass
        # a hard ceiling, the overflow is kept in ONE closing line that still carries every id.
        shown_high, overflow = (
            high_groups[:MAX_HIGH_SPECIALIST_FINDINGS],
            high_groups[MAX_HIGH_SPECIALIST_FINDINGS:],
        )
        shown = [
            *shown_high,
            *rest[: max(MIN_OTHER_SPECIALIST_FINDINGS, MAX_SPECIALIST_FINDINGS - len(high_groups))],
        ]
        for text, rank, names, ids in shown:
            names = list(dict.fromkeys(names))
            priority: Priority = ("high", "medium", "low")[rank]
            self.add(
                _node(
                    f"j_{ids[0]}",
                    S_SPECIALISTS,
                    _sentence(text),
                    "interpretation",
                    ids,
                    priority=priority,
                    meta={
                        "by": join(names),
                        "outcome": "material_concern" if rank == 0 else "discussion_point",
                    },
                )
            )
            if (
                rank == 0
            ):  # lower-rated points stay in the specialist section; only a material concern is also an issue
                self.issue(priority, _sentence(text), f"Raised by {join(names)}.", [f"j_{ids[0]}"])
        if overflow:
            over_names = list(dict.fromkeys(n for g in overflow for n in g[2]))
            over_ids = [i for g in overflow for i in g[3]]
            self.add(
                _node(
                    "spec_more_high",
                    S_SPECIALISTS,
                    _sentence(
                        f"{len(overflow)} more important {'point was' if len(overflow) == 1 else 'points were'} "
                        f"also raised by {join(over_names)}; they are in the perspectives' own records"
                    ),
                    "interpretation",
                    over_ids,
                    priority="high",
                    meta={"by": join(over_names), "outcome": "material_concern"},
                )
            )
        # Medicine concerns (evidence-checked by contract) from any perspective.
        seen: list[str] = []
        for r in self.reports:
            for c in medication_concerns(r):
                stmt = str(c.get("statement", ""))
                if not stmt or any(similar(stmt, x) for x in seen):
                    continue
                seen.append(stmt)
                high = c.get("kind") in _HIGH_CONCERNS
                refs = c.get("fact_refs")
                node_id = f"medconcern_{r.specialist}_{c.get('id')}"
                self.add(
                    _node(
                        node_id,
                        S_SPECIALISTS,
                        _sentence(stmt),
                        "interpretation",
                        [ev(x) for x in refs if isinstance(x, str)] if isinstance(refs, list) else [],
                        priority="high" if high else "medium",
                        meta={"by": r.name, "outcome": "material_concern" if high else "discussion_point"},
                    )
                )
                if high:
                    self.issue("high", _sentence(stmt), f"Raised by {r.name}.", [node_id])
        # Disagreements between perspectives are kept, never settled. Two perspectives that report the same conflict
        # make one entry.
        if self.inp.cross:
            seen_topics: list[str] = []
            med_names = [m.name for m in self.ctx.case.medications]
            # Conflicts already shown (in the records section or above): a reviewer's restatement of one is no news.
            shown_conflicts: list[str] = [c.description for c in self.ctx.conflicts]
            for row in self.inp.cross.rows:
                if row.relationship not in ("disagreement", "medication_conflict"):
                    continue
                reported = row.id.startswith(("mx_con_", "mx_med_"))
                if reported and restates(row.topic, shown_conflicts, med_names):
                    continue
                if any(similar(row.topic, t) or near_duplicate(row.topic, t) for t in seen_topics):
                    continue
                if row.id.startswith("mx_rec_") and any(
                    r2.id.startswith("mx_con_") and set(r2.item_ids) & set(row.item_ids)
                    for r2 in self.inp.cross.rows
                ):
                    continue  # the reported contradiction below already covers this record fact
                seen_topics.append(row.topic)
                if reported:
                    shown_conflicts.append(row.topic)
                high = row.relationship == "medication_conflict"
                topic = row.topic.strip().rstrip(".")
                already = any(
                    set(row.item_ids) & set(c.fact_ids) or similar(topic, c.description)
                    for c in self.ctx.conflicts
                )
                if already and row.relationship == "disagreement" and row.id.startswith("mx_rec_"):
                    # The same conflict is already shown once in the records section; repeating it per
                    # medicine adds length, not information. The cross-review row itself is untouched.
                    continue
                self.add(
                    _node(
                        f"j_{row.id}",
                        S_SPECIALISTS,
                        _sentence(
                            f"A review found a conflict in your records: {lower_first(topic)}. Both views are kept"
                            if reported
                            else f"The reviews differ: {lower_first(topic)}. Both views are kept"
                        ),
                        "interpretation",
                        [row.id],
                        flag="disagreement",
                        priority="high" if high else "medium",
                        meta={"outcome": "disagreement", "topic": topic},
                    )
                )
                if not already:  # a conflict in the records is already an issue of its own
                    self.issue(
                        "high" if high else "medium",
                        _sentence(
                            f"A review found a conflict in your records: {lower_first(topic)}"
                            if reported
                            else f"The reviews differ: {lower_first(topic)}"
                        ),
                        "Rohini AI does not choose between them; ask a doctor to explain.",
                        [f"j_{row.id}"],
                    )
        quiet = by_outcome.get("no_material_concern", [])
        if quiet:
            self.add(
                _node(
                    "spec_quiet",
                    S_SPECIALISTS,
                    _sentence(f"{len(quiet)} reviews found nothing to raise from the information available"),
                    "interpretation",
                    [o.report_id for o in quiet if o.report_id][:50],
                    meta={"names": join([o.name for o in quiet]), "outcome": "no_material_concern"},
                )
            )
        needs = by_outcome.get("needs_information", [])
        if needs:
            self.add(
                _node(
                    "spec_needs",
                    S_SPECIALISTS,
                    _sentence(f"{len(needs)} reviews needed more information before they could judge"),
                    "interpretation",
                    [o.report_id for o in needs if o.report_id][:50],
                    flag="missing",
                    meta={"names": join([o.name for o in needs]), "outcome": "needs_information"},
                )
            )
        return outcomes

    # ═══ the Interim Doctor: its own first-pass findings, and where the specialists differ from it ═══
    def interim_doctor(self) -> None:
        a, c = self.inp.interim_assessment, self.inp.interim_comparison
        by = "AI summary reviewer (AI, independent first pass)"
        if a is not None and a.status == "ok" and a.assessment is not None:
            for f in a.assessment.findings[:MAX_INTERIM_FINDINGS]:
                kind = "patient_fact" if f.kind == "record_fact" and f.fact_refs else "interpretation"
                self.add(
                    _node(
                        f"idoc_ind_{f.id}",
                        S_SPECIALISTS,
                        _sentence(f.text),
                        kind,
                        f.fact_refs,
                        flag="uncertain" if f.kind == "limitation" else None,
                        meta={"by": by, "stage": "independent"},
                    )
                )
            for n, w in enumerate(a.assessment.warning_signs[:MAX_INTERIM_FINDINGS], 1):
                self.add(
                    _node(
                        f"idoc_warn_{n}",
                        S_SPECIALISTS,
                        _sentence(w.text),
                        "interpretation",
                        w.fact_refs,
                        priority="high" if w.urgency != "routine" else "medium",
                        meta={"by": by, "stage": "independent", "urgency": w.urgency},
                    )
                )
        if c is None:
            return
        not_done = [e for e in c.execution if e.status != "completed"]
        if not_done:
            self.add(
                _node(
                    "idoc_exec_status",
                    S_SPECIALISTS,
                    f"{len(c.execution) - len(not_done)} of {len(c.execution)} specialist reviews finished. "
                    f"The other {len(not_done)} did not finish, so they are not counted as reviews.",
                    "interpretation",
                    [],
                    flag="uncertain",
                    meta={
                        "by": "Review status",
                        "stage": "execution",
                        "names": "; ".join(e.name for e in not_done),
                    },
                )
            )
        if c.status != "ok" or c.comparison is None:
            if c.status != "ok":
                self.add(
                    _node(
                        "idoc_unreconciled",
                        S_SPECIALISTS,
                        "The AI summary reviewer could not finish comparing the specialist findings with its own "
                        "assessment, so that comparison is missing from this report.",
                        "interpretation",
                        [],
                        flag="uncertain",
                        meta={"by": "Review status", "stage": "comparison"},
                    )
                )
            return
        if c.items_unreconciled:
            self.add(
                _node(
                    "idoc_unreconciled",
                    S_SPECIALISTS,
                    f"The AI summary reviewer compared all but {c.items_unreconciled} specialist findings with its own "
                    "assessment; those were not compared.",
                    "interpretation",
                    [],
                    flag="uncertain",
                    meta={"by": "Review status", "stage": "comparison"},
                )
            )
        shown = {i.id: i for i in (self.inp.synthesis.items if self.inp.synthesis else [])}
        tally = Counter(s.stance for s in c.comparison.stances)
        if c.comparison.stances:
            self.add(
                _node(
                    "idoc_stance_summary",
                    S_SPECIALISTS,
                    f"The AI summary reviewer compared {len(c.comparison.stances)} specialist findings with its own "
                    f"assessment: {tally.get('agrees', 0)} agreed, {tally.get('partially_agrees', 0)} partly agreed, "
                    f"{tally.get('disagrees', 0)} disagreed, {tally.get('unsupported_by_evidence', 0)} went beyond "
                    f"the evidence and {tally.get('insufficient_information', 0)} lacked enough information.",
                    "interpretation",
                    [],
                    meta={"by": "AI summary reviewer (AI)", "stage": "comparison"}
                    | {k: str(v) for k, v in tally.items()}
                    | {"total": str(len(c.comparison.stances))},
                )
            )
        for st in c.comparison.stances:
            if st.stance in ("agrees", "partially_agrees") or st.item_id not in shown:
                continue
            self.add(
                _node(
                    f"idoc_stance_{st.item_id}",
                    S_SPECIALISTS,
                    _sentence(f"{shown[st.item_id].text} The AI summary reviewer's view: {st.reasoning}"),
                    "interpretation",
                    st.fact_refs,
                    flag="disagreement" if st.stance == "disagrees" else "uncertain",
                    meta={"by": "AI summary reviewer (AI)", "stage": "comparison", "stance": st.stance},
                )
            )
        for n, r in enumerate(c.comparison.revisions[:MAX_INTERIM_FINDINGS], 1):
            self.add(
                _node(
                    f"idoc_rev_{n}",
                    S_SPECIALISTS,
                    _sentence(f"{r.text} Reason: {r.reason}"),
                    "interpretation",
                    [],
                    meta={"by": "AI summary reviewer (AI)", "stage": "revision"},
                )
            )
        for n, u in enumerate(c.comparison.unresolved[:MAX_INTERIM_FINDINGS], 1):
            self.add(
                _node(
                    f"idoc_open_{n}",
                    S_SAFETY,
                    _sentence(f"{u.text} What could settle it: {u.what_would_resolve}"),
                    "interpretation",
                    [],
                    flag="uncertain",
                    meta={"by": "AI summary reviewer (AI)", "stage": "unresolved"},
                )
            )

    # ═══ the reviewer's verified items, placed by what they are ═══
    def reviewed(self) -> None:
        if self.inp.synthesis is None:
            return
        target = {
            "fact": S_RECORDS,
            "interpretation": S_ISSUES,
            "clarification": S_ISSUES,
            "medication": S_ISSUES,
            "disagreement": S_ISSUES,
            "agreement": S_SPECIALISTS,
            "missing": S_MISSING,
            "uncertainty": S_SAFETY,
            "proposal": S_SYMPTOMS,
        }
        image_fact_ids = {i.fact_id for i in self.img_facts}
        # Claims a perspective built on an image: a definitive statement derived from one is refused even when the
        # sentence never says "photo" (an image cannot support a diagnosis or a certainty).
        image_claims = {
            f"cl_{r.specialist}_{f.id}"
            for r in self.reports
            for f in r.findings
            if set(f.fact_refs) & image_fact_ids
        }
        review_missing = 0
        for item in self.inp.synthesis.items:
            section = target.get(item.group)
            if section is None:
                continue
            if unsupported_image_statement(item.text) or (
                set(item.derived_from) & image_claims and definitive_claim(item.text)
            ):
                self.drop_image_claim(item.text)
                continue
            twin = next((n for n in self.nodes if similar(item.text, n.text)), None)
            if twin is None and item.group in ("fact", "missing", "uncertainty"):
                # Said again in other words: fold it into the entry that already says it (its source is kept) so
                # the report states each point once. Only restatements are folded; a new point is never dropped.
                pool_sections = {
                    "fact": (S_SUMMARY, S_RECORDS, S_MEDICINES, S_TESTS, S_SYMPTOMS),
                    "missing": (S_MISSING, S_MEDICINES),
                    "uncertainty": (S_SAFETY,),
                }[item.group]
                pool_nodes = [n for n in self.nodes if n.section in pool_sections]
                if item.group == "missing":
                    twin = next((n for n in pool_nodes if near_duplicate(item.text, n.text)), None)
                if twin is None and covered_by(item.text, [n.text for n in pool_nodes]):
                    twin = next(
                        (
                            n
                            for n in pool_nodes
                            if len(_content_words(item.text) & _content_words(n.text)) >= 2
                        ),
                        pool_nodes[0] if pool_nodes else None,
                    )
            if twin is not None:
                # Already said, in the words of the record: the reviewer's item is kept as a source of that entry,
                # so what it traces to (and the questions about it) stay reachable.
                if (
                    item.group in ("fact", "missing", "uncertainty", "disagreement")
                    and item.id not in twin.derived_from
                ):
                    self.nodes[self.nodes.index(twin)] = twin.model_copy(
                        update={"derived_from": [*twin.derived_from, item.id]}
                    )
                continue
            if item.group == "disagreement" and any(
                n.meta.get("outcome") == "disagreement" for n in self.nodes
            ):
                continue  # kept above, with both views
            if item.group == "fact" and len(item.text.split()) < 4:
                continue
            meta = {"from": "review", "group": item.group}
            if section == S_MISSING:
                review_missing += 1
                if review_missing > MAX_REVIEW_MISSING:
                    # Beyond the first few, further "not in your records" lines are folded into the closing
                    # "N more details" entry (their source ids are kept there).
                    more = next((n for n in self.nodes if n.id == "gap_more"), None)
                    if more is not None:
                        self.nodes[self.nodes.index(more)] = more.model_copy(
                            update={"derived_from": [*more.derived_from, item.id]}
                        )
                        continue
                # A missing item is shown as a card (what, why, what it affects, what to ask): a reviewer's item
                # gets the same fields, worded only from what the reviewer wrote.
                meta |= {
                    "item": item.text.rstrip("."),
                    "short": lower_first(item.text.rstrip(".")),
                    "why": "A review of your records raised this as something that is not there.",
                    "decision": "How completely your doctor can review your case.",
                    "question": f"Is this available, and what does it show: {lower_first(item.text.rstrip('.'))}?",
                    "raised_by": "A review of your records",
                }
            self.add(
                _node(
                    item.id,
                    section,
                    _sentence(item.text),
                    "patient_fact" if item.kind == "patient_fact" else "interpretation",
                    item.derived_from,
                    flag=item.flag,
                    priority=(item.impact or "medium") if section == S_ISSUES else None,
                    meta=meta,
                )
            )
