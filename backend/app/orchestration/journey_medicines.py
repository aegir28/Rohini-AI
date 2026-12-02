"""Journey sections 3-4: the medicines and the tests already in the records."""

import re
from collections import defaultdict

from app.docintel.normalize import NormalizedFact
from app.orchestration import clinical_context as cc
from app.orchestration import medication_response
from app.orchestration.journey_base import BuilderBase
from app.orchestration.journey_models import (
    S_MEDICINES,
    S_RECORDS,
    S_TESTS,
)
from app.orchestration.journey_support import (
    _HIGH_CONCERNS,
    _INJURY,
    _SAMPLE_DATE,
    UNREAD_NAME,
    MedCard,
    TestRow,
    _detail_start,
    _med_key,
    _node,
    _sentence,
    _sym_label,
    _value,
    cap,
    dose_and_frequency,
    ev,
    is_unread_name,
    join,
    lower_first,
    plain,
    range_direction,
    similar,
    text_key,
)
from app.orchestration.outcomes import medication_concerns
from app.orchestration.own_description import is_own_description
from app.schemas.case import Medication


class MedicineSections(BuilderBase):
    def medicines(self) -> None:
        by_key: dict[str, dict[str, list[tuple[Medication, NormalizedFact]]]] = defaultdict(
            lambda: {"rec": [], "own": []}
        )
        order: list[str] = []
        for m, f in self._medication_facts():
            key = _med_key(m.name)
            if key not in order:
                order.append(key)
            by_key[key]["own" if is_own_description(f.doc_id) else "rec"].append((m, f))
        first_seen = {k: i for i, k in enumerate(order)}
        order.sort(key=lambda k: (0 if by_key[k]["rec"] else 1, first_seen[k]))
        own_names = [m.name for m, f in self._medication_facts() if is_own_description(f.doc_id)]
        registry = cc.load()
        for key in order:
            rec, own = by_key[key]["rec"], by_key[key]["own"]
            m, f = (rec or own)[0]
            source = "both" if rec and own else ("records" if rec else "description")
            m_dose, m_freq = dose_and_frequency(m.dose, m.freq)
            unread = is_unread_name(m.name)
            shown_name = UNREAD_NAME if unread else m.name
            phrase = " ".join(p for p in (shown_name, m_dose, m_freq.lower() if m_freq else None) if p)
            evidence = [ev(x.fact_id) for _, x in rec + own]
            missing = [
                label
                for label, present in (
                    ("the reason it is used", m.indication),
                    ("the dose", m_dose),
                    ("how often it is taken", m_freq),
                    ("how long it has been taken", m.duration),
                )
                if not present
            ]
            related: list[str] = []
            absent: list[str] = []
            for tid in cc.monitoring_for(m.name):
                info = registry.tests[tid]
                row = next((r for r in self.test_rows if r.tid == tid), None)
                if row is not None:
                    related.append(f"{cap(info.short)}: {row.result}")
                else:
                    absent.append(tid)
                    related.append(f"{cap(info.short)}: not in your records")
            concerns: list[str] = []
            safety: list[str] = []  # only the serious kinds count toward a "potential safety concern" outcome
            first_word = text_key(m.name).split(" ")[0]
            for r in self.reports:
                for c in medication_concerns(r):
                    stmt = str(c.get("statement", ""))
                    if stmt and first_word in stmt.lower() and not any(similar(stmt, x) for x in concerns):
                        concerns.append(stmt)
                        if c.get("kind") in _HIGH_CONCERNS:
                            safety.append(stmt)
            conflict = any(c.kind == "medication" and f.fact_id in c.fact_ids for c in self.ctx.conflicts)
            card = MedCard(
                id=f"med_{m.fact_ref}",
                name=shown_name,
                unread=unread,
                phrase=phrase,
                source=source,
                evidence=evidence,
                missing=missing,
                absent_tests=absent,
                reason=m.indication,
                dose=m_dose,
                freq=m_freq,
                fact=f.fact_id,
                conflict=conflict,
            )
            self.med_cards.append(card)
            not_written = "Not written in your records"
            meta = {
                "medicine": shown_name,
                "dose": m_dose or not_written,
                "frequency": m_freq or not_written,
                "duration": m.duration or not_written,
                "reason": m.indication or not_written,
                "reason_documented": "yes" if m.indication else "no",
                "from": source,
                "quote": f.snippet,
                "missing": "; ".join(missing)
                if missing
                else "Nothing further is missing about this medicine.",
                "related_results": "; ".join(related)
                if related
                else "No usual follow-up test is on Rohini AI's background list for this medicine.",
            }
            if concerns:
                meta["points_raised"] = " ".join(concerns[:2])
            injury = any(
                re.search(r"fractur|injur|sprain|tear|dislocat", plain(f.label), re.I)
                for f in [*self.conditions, *self.symptoms]
            ) or any(
                f.category == "imaging_finding" and re.search(r"fractur", f.label, re.I)
                for f in self.facts.values()
            )
            response = medication_response.assess(
                start=m.start or _detail_start(f),
                indication=m.indication,
                facts=list(self.facts.values()),
                safety_statements=safety,
                conflicting=conflict,
                injury_context=injury,
            )
            if unread:
                meta["note"] = (
                    "The name of this medicine could not be read from your prescription. Please ask your pharmacist "
                    "or prescriber to confirm which medicine it is."
                )
            meta["response"] = response.label
            meta["response_code"] = response.outcome
            if response.basis:
                meta["response_basis"] = " ".join(response.basis)
            if response.limitation:
                meta["response_limit"] = response.limitation
            meta["response_note"] = medication_response.DISCLAIMER
            if source == "records" and own_names:
                meta["note"] = "You did not mention this medicine in your own description."
            if source == "description":
                meta["note"] = "You mention this medicine, but it is not in your uploaded records."
            self.add(_node(card.id, S_MEDICINES, _sentence(phrase), "patient_fact", evidence, meta=meta))
        rx_uploaded = "prescription" in self.ctx.unreadable_kinds or any(
            d.type == "prescription" for d in self.ctx.documents
        )
        if rx_uploaded and not any(c.source in ("records", "both") for c in self.med_cards):
            # A prescription was uploaded but no medicine could be confirmed from it: say so; never "none prescribed".
            self.add(
                _node(
                    "med_unread",
                    S_MEDICINES,
                    "A prescription was uploaded, but its medicine names, doses and timings could not be read with certainty, so whether the medicines are safe or helping cannot be assessed yet.",
                    "interpretation",
                    [],
                    flag="uncertain",
                )
            )
            self.issue(
                "high",
                "The medicines on your prescription could not be read clearly.",
                "Please upload a clearer photo, or ask your doctor or pharmacist to confirm what was prescribed.",
                ["med_unread"],
            )
        if not self.med_cards and not rx_uploaded and self._says_prescribed():
            # Medicines were prescribed according to the records or the person, but no prescription is available: the
            # medicines cannot be identified, so nothing about their safety or effect is judged, and "none were
            # prescribed" is never said.
            self.add(
                _node(
                    "med_unlisted",
                    S_MEDICINES,
                    "You say a doctor prescribed medicines. No prescription is in your records, so the medicines "
                    "and doses cannot be identified. Their safety, interactions and effect cannot be assessed "
                    "yet. Your prescriber or pharmacist can confirm what you were given.",
                    "interpretation",
                    [x for x in (self.nodes_ids_for_prescribed())],
                    flag="uncertain",
                )
            )
            self.issue(
                "medium",
                "The medicines you were prescribed are not identified in your records.",
                "Without the prescription, their safety, interactions and effect cannot be reviewed.",
                ["med_unlisted"],
            )
        unlisted = [c for c in self.med_cards if c.source == "records"]
        if own_names and unlisted:
            names = join([c.name for c in unlisted])
            self.add(
                _node(
                    "disc_medicines",
                    S_RECORDS,
                    _sentence(
                        f"In your own description you name {join(own_names)}. Your records also list {names}"
                    ),
                    "interpretation",
                    [x for c in unlisted for x in c.evidence],
                    flag="disagreement",
                )
            )
            self.issue(
                "medium",
                _sentence(f"Your records list {names}, which you did not mention in your own description"),
                "A doctor should confirm which medicines you really take.",
                ["disc_medicines"],
            )
        noreason = [c for c in self.med_cards if not c.reason]
        if noreason:
            self.issue(
                "medium",
                _sentence(f"No reason is written in your records for {join([c.name for c in noreason])}"),
                "Without a written reason, it is hard to judge whether each medicine is still the right one.",
                [x for c in noreason for x in c.evidence],
            )
        for card in self.med_cards:
            if card.conflict:
                self.issue(
                    "high",
                    _sentence(f"Your records give different details for {card.name}"),
                    "Different doses or timings in the records need a doctor's answer.",
                    card.evidence,
                )

    def _document_date(self, fact: NormalizedFact) -> str:
        """The sample or report date written in the same document, for a result whose own row carries none. Only
        when the document states exactly one such date: the date is shown as the document's, never as the row's."""
        found = {
            f.date.text
            for f in self.facts.values()
            if f.doc_id == fact.doc_id
            and f.category == "encounter"
            and f.date.text
            and _SAMPLE_DATE.search(f.label)
        }
        return f"{found.pop()} (the sample date written in the same document)" if len(found) == 1 else ""

    # ═══ 4. tests ═══
    def tests(self) -> None:
        inv = self.case.investigations
        registry = cc.load()
        med_names = [m.name for m, _ in self._medication_facts()]
        hidden: list[str] = []
        injury_context = any(
            _INJURY.search(f.label)
            for f in [*self.conditions, *(x for x in self.facts.values() if x.category == "history")]
        )
        symptom_groups: list[str] = []
        for f in self.symptoms:
            symptom_groups += cc.symptom_groups_of(f.label)
        self.symptom_groups = list(dict.fromkeys(symptom_groups))
        for kind, items in (
            ("lab", inv.labs),
            ("imaging", inv.imaging),
            ("heart tracing", inv.ecg),
            ("pathology", inv.pathology),
        ):
            for it in items:
                fact = self.facts.get(it.fact_ref)
                if fact is None or is_own_description(fact.doc_id):
                    continue
                result = " ".join(p for p in (it.value, it.impression or it.diagnosis) if p) or (
                    "No result is written in the record"
                )
                tid = cc.match_test(it.name)
                info = registry.tests.get(tid) if tid else None
                if tid:
                    self.present_tests.add(tid)
                why = info.role if info else "The records do not say why this was done."
                linked = list(
                    dict.fromkeys(
                        n
                        for n in med_names
                        if info and set(cc.medicine_groups_of(n)) & set(info.reviewed_with)
                    )
                )
                sym = [s for s in (info.symptoms if info else []) if s in self.symptom_groups]
                condition_words = {
                    w for c in self.conditions for w in text_key(c.label).split() if len(w) > 3
                }
                about_condition = bool(condition_words & set(text_key(it.name).split()))
                # A relation is stated ONLY when the case supports it (a documented medicine, a described symptom or a
                # documented condition). Never a generic association from a background list.
                relation = None
                if linked and info:
                    relation = f"Doctors look at it when they review {join(linked)}. {info.why_for_treatment}"
                elif sym and info:
                    relation = f"You describe {join([_sym_label(s) for s in sym])}. {info.why_for_treatment}"
                # A symptom-only link is NOT enough when the symptoms have a documented injury behind them: a normal
                # blood count or kidney value in the same packet as a finger fracture says nothing about the fracture
                # and is not explained. Without an injury the symptom link stands (tiredness and a haemoglobin).
                if sym and info and not linked and injury_context:
                    relation = None
                outside = range_direction(it.value, it.reference_range) if kind == "lab" else None
                relevant = bool(it.flag) or bool(outside) or relation is not None or about_condition
                meta = {
                    "test": it.name,
                    "result": result,
                    "date": it.date or self._document_date(fact) or "No date in the records",
                    "why": why,
                    "quote": fact.snippet,
                    "kind": kind,
                }
                if relation is not None:
                    meta["relation"] = relation
                if it.reference_range:
                    meta["reference_range"] = it.reference_range
                # The value and unit exactly as the document states them, so a chart can plot a number without
                # re-parsing prose. Never filled in when the document does not state them.
                if it.value:
                    meta["value"] = it.value
                if it.unit:
                    meta["unit"] = it.unit
                if outside:
                    meta["outside"] = outside[0]
                    meta["range_text"] = outside[1]
                    if not it.flag:
                        self.issue(
                            "medium",
                            _sentence(
                                f"Your {it.name} result ({result}) is {outside[0]} the range printed on your report "
                                f"({outside[1]})"
                            ),
                            "A result outside the range printed on the report is worth asking about.",
                            [f"test_{it.fact_ref}"],
                        )
                if it.flag:
                    meta["marked"] = f"The document marks this result as {it.flag}."
                    self.issue(
                        "high",
                        _sentence(f"Your records mark {it.name} ({result}) as {it.flag}"),
                        "A result the document itself marks as outside the usual range is worth asking about.",
                        [f"test_{it.fact_ref}"],
                    )
                if kind == "imaging":
                    continue  # an imaging report is a finding (section 2), not a result row with a number
                self.test_rows.append(TestRow(tid, result, it.name, it.fact_ref, relevant))
                if not relevant:
                    hidden.append(ev(it.fact_ref))
                    continue  # an unrelated laboratory result is not shown or explained in the patient's report
                self.add(
                    _node(
                        f"test_{it.fact_ref}",
                        S_TESTS,
                        _sentence(f"{it.name}: {result}"),
                        "patient_fact",
                        [ev(it.fact_ref)],
                        meta=meta,
                    )
                )
        if hidden:
            many = len(hidden) > 1
            self.add(
                _node(
                    "tests_not_shown",
                    S_TESTS,
                    f"{len(hidden)} other test result{'s' if many else ''} in your records "
                    f"{'are' if many else 'is'} not marked by the document as outside the usual range and "
                    f"{'are' if many else 'is'} not linked to your current problem, so "
                    f"{'they are' if many else 'it is'} not explained here. The documents are still part of your "
                    "records.",
                    "interpretation",
                    hidden,
                    meta={"role": "tests_not_shown"},
                )
            )
        measures = [f for f in self.rec if f.category in ("measurement", "vital_sign")]
        if measures:
            info = registry.tests["body_size"]
            result = "; ".join(f"{lower_first(f.label)} {_value(f)}".strip() for f in measures)
            self.present_tests.add("body_size")
            for f in measures:
                tid = cc.match_test(f.label)
                if tid:
                    self.present_tests.add(tid)
            self.add(
                _node(
                    "test_measurements",
                    S_TESTS,
                    _sentence(f"Measurements: {result}"),
                    "patient_fact",
                    [ev(f.fact_id) for f in measures],
                    meta={
                        "test": "Height, weight and BMI",
                        "result": result,
                        "date": "No date in the records",
                        "why": info.role,
                        "relation": info.why_for_treatment,
                        "quote": measures[0].snippet,
                        "kind": "measurement",
                    },
                )
            )
