"""Journey sections 5-6: what is missing, and the symptoms and current treatment."""

import re

from app.orchestration import clinical_context as cc
from app.orchestration.concepts import group_by_meaning
from app.orchestration.journey_base import BuilderBase
from app.orchestration.journey_models import (
    S_MISSING,
    S_SYMPTOMS,
    JourneyNode,
    Priority,
)
from app.orchestration.journey_support import (
    _PLAN_PREFIX,
    _PRIORITY_ORDER,
    MAX_MISSING_ITEMS,
    GapSlot,
    _names_of,
    _node,
    _sentence,
    _sym_label,
    _when,
    ev,
    gap_question,
    is_normal_finding,
    is_plural_noun_phrase,
    is_sentence_like,
    join,
    lower_first,
    near_duplicate,
    plain,
    text_key,
)
from app.orchestration.own_description import is_own_description


class GapSections(BuilderBase):
    def missing(self) -> None:
        registry = cc.load()
        slots: dict[str, GapSlot] = {}

        def slot(key: str, display: str, tid: str | None) -> GapSlot:
            if key not in slots:
                if tid is None:
                    # The same thing asked for in different words by another perspective is ONE gap.
                    for other in slots.values():
                        if other.tid is None and near_duplicate(other.display, display):
                            return other
                slots[key] = GapSlot(display=display, tid=tid)
            return slots[key]

        for r in self.reports:
            for m in r.missing_info:
                tid = cc.match_test(m.item)
                if tid and tid in self.present_tests:
                    continue
                s = slot(
                    tid or text_key(m.item),
                    registry.tests[tid].name if tid else m.item.strip().rstrip("."),
                    tid,
                )
                s.whys.append(m.why_it_matters)
                s.raisers.append(r.name)
                s.mandatory = s.mandatory or r.priority == "mandatory"
                s.ids.append(f"miss_{r.specialist}_{m.id}")
        for card in self.med_cards:
            for tid in card.absent_tests:
                if tid in self.present_tests:
                    continue
                s = slot(tid, registry.tests[tid].name, tid)
                s.meds.append(card.name)
                s.ids.append(f"gapmon_{card.fact}_{tid}")
                s.source.append(card.id)
                s.whys.append(registry.tests[tid].why_for_treatment)
        # Every candidate is built first, then ranked and capped (see the end of this method).
        pending: list[
            tuple[tuple[int, ...], JourneyNode, tuple[Priority, str, str, list[str]] | None, bool]
        ] = []
        for order, s in enumerate(slots.values()):
            info = registry.tests[s.tid] if s.tid else None
            meds = list(dict.fromkeys(s.meds))
            raisers = list(dict.fromkeys(s.raisers))
            whys = [w for w in s.whys if w]
            why = whys[0] if whys else "It could change how your doctor reads the rest of your records."
            if info and not meds:
                meds = [
                    c.name
                    for c in self.med_cards
                    if set(cc.medicine_groups_of(c.name)) & set(info.reviewed_with)
                ]
            sym = [x for x in (info.symptoms if info else []) if x in self.symptom_groups]
            if meds:
                decision = f"Your doctor's review of {join(meds)}: whether it still suits you."
            elif sym:
                decision = f"How your doctor understands {join([_sym_label(x) for x in sym])}."
            else:
                decision = "How completely your doctor can review your case."
            lead = f"{s.display}: not found in your records"
            if meds and not raisers:
                lead += f". Doctors usually look at it when they review {join(meds)}"
            node_id = (
                f"j_{s.ids[0]}"
                if s.ids and s.ids[0].startswith("miss_")
                else f"gap_{text_key(s.tid or s.display).replace(' ', '_')[:40]}"
            )
            derived = [i for i in s.ids if not i.startswith("gapmon_")] + s.source
            priority: Priority = "medium" if (meds or len(raisers) >= 2) else "low"
            short = info.short if info else lower_first(s.display)
            plural = info.plural if info else is_plural_noun_phrase(short)
            node = _node(
                node_id,
                S_MISSING,
                _sentence(lead),
                "interpretation",
                derived,
                flag="missing",
                priority=priority,
                meta={
                    "item": s.display,
                    "short": short,
                    "why": why,
                    "decision": decision,
                    # A listed test reads "Has my HbA1c been checked recently...". A free-text item from a
                    # perspective ("details regarding the type of procedure") does not fit "my ...", so it is
                    # asked about in words that fit any noun phrase.
                    "question": (
                        f"{'Have' if plural else 'Has'} my {short} been checked recently, "
                        "and what did it show?"
                        if info
                        else gap_question(short)
                        if is_sentence_like(short)
                        else f"I could not find {short} in my records. "
                        + (
                            "Are they available, and what do they show?"
                            if plural
                            else "Is it available, and what does it show?"
                        )
                    ),
                    "raised_by": join(raisers) if raisers else "A review of your medicines",
                },
            )
            are = "are" if plural else "is"
            if re.match(
                r"(?i)(an?|the|any|some)\s", short
            ):  # "a physical examination ..." is not "Your a ..."
                lead_in = (
                    f"Not in your records: {short}"  # a comma inside the item would break "X, for Y is not in ..."
                    if "," in short
                    else f"{short[0].upper()}{short[1:]} {are} not in your records"
                )
            else:
                lead_in = (
                    f"Not in your records: {short}"  # a comma inside the item would break "X, for Y is not in ..."
                    if "," in short
                    else f"Your {short} {are} not in your records"
                )
            issue = (priority, _sentence(lead_in), why, [node_id])
            # Rank: what the plan marked mandatory, what a medicine needs watched, what several perspectives
            # raised, then priority, then the order they were first raised in.
            rank = (
                0 if s.mandatory else 1,
                0 if meds else 1,
                -len(raisers),
                _PRIORITY_ORDER[priority],
                order,
            )
            pending.append((rank, node, issue, False))
        for i, g in enumerate(self.case.missing_information):
            low = g.item.lower()
            if low.startswith("dates for"):
                # A completeness check, not a clinical gap: it changes no assessment, so it is neither listed as
                # something missing nor turned into a question for a doctor.
                continue
            shown, ask = g.item, f"Where in my records is this written: {lower_first(g.item)}?"
            decision, priority = "How your results fit together in time.", "low"
            if mt := re.match(r"the documented purpose of: (.+)", g.item, re.I):
                shown = f"The reason for using {join(_names_of(mt.group(1)))} is not written in your records"
                ask = "What is each of my medicines for, and where is that written in my records?"
                decision, priority = (
                    "Whether each medicine is still the right one for your documented condition.",
                    "medium",
                )
            elif mt := re.match(r"the frequency of: (.+)", g.item, re.I):
                shown = f"How often to take {join(_names_of(mt.group(1)))} is not written in your records"
                ask = "How often should I be taking each of my medicines?"
                decision = "Whether the dose you take matches what was prescribed."
            elif mt := re.match(r"the dose of: (.+)", g.item, re.I):
                shown = f"The dose of {join(_names_of(mt.group(1)))} is not written in your records"
                ask = "What dose of each of my medicines am I meant to be taking?"
                decision = "Whether the dose you take matches what was prescribed."
            elif low.startswith("dates for"):
                shown = g.item.replace("finding(s)", "findings").replace(
                    "1 documented findings", "1 documented finding"
                )
                ask = "Can the missing dates in my records be filled in so my results can be placed in time?"
            elif "could not be read" in low:
                decision, priority = "What those documents might add to your case.", "medium"
                ask = "Could the documents that could not be read be provided in a readable form?"
            node = _node(
                f"cmiss_{i}",
                S_MISSING,
                _sentence(shown),
                "interpretation",
                [],
                flag="missing",
                priority=priority,
                meta={
                    "item": g.item,
                    "short": lower_first(shown),
                    "why": g.why_matters,
                    "decision": decision,
                    "question": ask,
                    "raised_by": "A check of your records",
                },
            )
            # Gaps about unreadable documents always stay; the others compete by priority.
            pending.append(
                (
                    (0 if "could not be read" in low else 2, 1, 0, _PRIORITY_ORDER[priority], 1000 + i),
                    node,
                    None,
                    "could not be read" in low,
                )
            )

        self._add_capped_missing(pending)

        if not self.facts and not self.img_facts:
            self.add(
                _node(
                    "gap_records",
                    S_MISSING,
                    "No medical details could be read from your records or your description",
                    "interpretation",
                    [],
                    flag="missing",
                    priority="high",
                    meta={
                        "item": "Readable medical records",
                        "short": "readable medical records",
                        "why": "Without them, no one can check your medicines, tests or symptoms.",
                        "decision": "Whether a useful review of your case is possible at all.",
                        "question": "Which records do you need from me to review my case?",
                        "raised_by": "A check of your records",
                    },
                )
            )
            self.issue(
                "high",
                "No medical details could be read from your records or your description.",
                "Without them, no one can check your medicines, tests or symptoms.",
                ["gap_records"],
            )

    def _add_capped_missing(
        self,
        pending: list[tuple[tuple[int, ...], JourneyNode, tuple[Priority, str, str, list[str]] | None, bool]],
    ) -> None:
        """Add the ranked missing-information items, at most MAX_MISSING_ITEMS in all, and one closing line naming
        the rest. Image-quality gaps (already added) and unreadable-document gaps are never dropped.

        The order is deterministic: what a mandatory perspective raised, what a medicine needs watched, what
        several perspectives raised, then priority, then the order they came in."""
        already = sum(1 for n in self.nodes if n.section == S_MISSING and n.id.startswith("gap_image_"))
        room = max(0, MAX_MISSING_ITEMS - already)
        ordered = sorted(pending, key=lambda p: p[0])
        keep: list[tuple[tuple[int, ...], JourneyNode, tuple[Priority, str, str, list[str]] | None, bool]] = [
            p for p in ordered if p[3]
        ]
        for p in ordered:
            if not p[3] and len(keep) < room:
                keep.append(p)
        kept_ids = {id(p) for p in keep}
        for p in pending:  # the order they were built in, so the report reads the same way every time
            if id(p) in kept_ids:
                self.add(p[1])
                if p[2] is not None:
                    self.issue(*p[2])
        # Anything beyond the cap is not listed: a long list of absent details does not help the person.

    # ═══ 6. symptoms and treatment ═══
    def symptoms_and_treatment(self) -> None:
        # A normal finding ("Fetal movements normal") stays in the summary as a record; it is not a symptom.
        symptoms = [f for f in self.symptoms if not is_normal_finding(f.label)]
        sym_ids = [ev(f.fact_id) for f in symptoms]
        if symptoms:
            self.add(
                _node(
                    "rel_symptoms",
                    S_SYMPTOMS,
                    _sentence(
                        "Your symptoms, in your records or your own description: "
                        + join(
                            [
                                plain(([f for f in g if is_own_description(f.doc_id)] or g)[0].label)
                                for g in group_by_meaning(symptoms, lambda f: f.label)
                            ]
                        )
                    ),
                    "patient_fact",
                    sym_ids,
                )
            )
        cond_ids = [ev(f.fact_id) for f in self.conditions]
        listed = [c for c in self.med_cards if c.source != "description"] or self.med_cards
        med_ids = [x for c in listed for x in c.evidence]
        with_reason = [c for c in listed if c.reason]
        for c in with_reason:
            self.add(
                _node(
                    f"rel_reason_{c.fact}",
                    S_SYMPTOMS,
                    _sentence(f"Your records give “{c.reason}” as the reason for {c.name}"),
                    "patient_fact",
                    c.evidence,
                )
            )
        if listed and len(with_reason) < len(listed):
            cond = [plain(f.label) for f in self.conditions]
            lead = f"You describe {join(cond)}. " if cond else ""
            unexplained = [c for c in listed if not c.reason]
            what = "what each one is for" if len(unexplained) > 1 else "what it is for"
            tail = " So they do not show which medicine is for which condition." if cond else ""
            self.add(
                _node(
                    "rel_none",
                    S_SYMPTOMS,
                    f"{lead}Your records list {join([c.name for c in listed])}. "
                    f"They do not say {what}.{tail}",
                    "interpretation",
                    med_ids + cond_ids + sym_ids,
                    flag="uncertain",
                    priority="medium",
                )
            )
        if symptoms and listed:
            self.add(
                _node(
                    "rel_cannot",
                    S_SYMPTOMS,
                    "Your records alone cannot show whether your symptoms fit your treatment. "
                    "They cannot show whether another cause should be considered. A doctor needs to look at this.",
                    "interpretation",
                    sym_ids + med_ids,
                    flag="uncertain",
                    priority="medium",
                )
            )
            self.issue(
                "medium",
                "Your records do not show whether your symptoms fit your current treatment.",
                "Only a doctor who examines you can judge this.",
                ["rel_cannot"],
            )
        if symptoms and not listed:
            said_prescribed = self._says_prescribed()
            if said_prescribed:
                # The records themselves say medicines were prescribed: "no medicine" would be false. What is missing
                # is the prescription, so the medicines (and their doses) cannot be identified or reviewed.
                text = (
                    "You say a doctor prescribed medicines after the injury. The prescription is not in your "
                    "records. So we cannot tell which medicines you were given, or whether they suit you or help, "
                    "until it is available."
                )
            else:
                text = (
                    "No medicine is listed in your records, so there is no treatment here to compare your "
                    "symptoms with. A doctor needs to look at what could explain them."
                )
            self.add(
                _node(
                    "rel_notreatment",
                    S_SYMPTOMS,
                    text,
                    "interpretation",
                    sym_ids,
                    flag="uncertain",
                    priority="medium",
                    meta={"prescribed_but_unlisted": "yes" if said_prescribed else "no"},
                )
            )
        registry = cc.load()
        for row in self.test_rows:
            if not row.tid or not row.shown:
                continue
            sym = [s for s in registry.tests[row.tid].symptoms if s in self.symptom_groups]
            if sym:
                self.add(
                    _node(
                        f"rel_test_{row.fact}",
                        S_SYMPTOMS,
                        _sentence(
                            f"{row.name} ({row.result}) is a result doctors look at when a person has "
                            f"{join([_sym_label(s) for s in sym])}. This is general background; "
                            "the records do not say how it relates to your symptoms"
                        ),
                        "interpretation",
                        [ev(row.fact), *sym_ids],
                        flag="uncertain",
                    )
                )
        for f in self.facts.values():
            if f.category in ("recommendation", "treatment_history"):
                label = lower_first(_PLAN_PREFIX.sub("", f.label))
                if f.category == "treatment_history":
                    # What was done, in the person's or the record's words: not "the plan".
                    own = is_own_description(f.doc_id)
                    text = f"{'You say' if own else 'Your records say'} that treatment was given: {plain(label)}{_when(f)}"
                else:
                    text = f"The plan in your records is {label}{_when(f)}"
                self.add(
                    _node(
                        f"rel_plan_{f.fact_id}",
                        S_SYMPTOMS,
                        _sentence(text),
                        "patient_fact",
                        [ev(f.fact_id)],
                    )
                )
        if listed:
            gaps = [c.name for c in listed if c.missing]
            count = {1: "one medicine", 2: "two medicines", 3: "three medicines"}.get(
                len(listed), f"{len(listed)} medicines"
            )
            detail = " For each one, some details are missing." if gaps else ""
            self.add(
                _node(
                    "rel_treatment",
                    S_SYMPTOMS,
                    f"Your records list {count}: {join([c.name for c in listed])}.{detail} "
                    "Ask your doctor what evidence supports each medicine and its dose.",
                    "interpretation",
                    med_ids,
                    priority="medium",
                )
            )
