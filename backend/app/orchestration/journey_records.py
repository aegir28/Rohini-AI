"""Journey sections 1-2: the case summary and what the records show."""

from app.docintel.normalize import NormalizedFact
from app.orchestration.concepts import group_by_meaning, imaging_kind, is_key_finding
from app.orchestration.journey_base import BuilderBase
from app.orchestration.journey_models import (
    S_RECORDS,
    S_SUMMARY,
    S_TESTS,
)
from app.orchestration.journey_support import (
    _PLAN_PREFIX,
    _RECORD_VERBS,
    _a,
    _node,
    _sentence,
    _value,
    _when,
    ev,
    is_plural_noun_phrase,
    join,
    lower_first,
    plain,
)
from app.orchestration.own_description import is_own_description

MAX_KEY_FINDINGS = 3
MAX_OUTSIDE_RESULTS = 6


class RecordSections(BuilderBase):
    def summary(self) -> None:
        # One statement per MEANING. A symptom or condition named in the records and again in the person's own words
        # ("finger pain" / "pain in the right index finger") is one statement that cites both sources, not two.
        for same in group_by_meaning(self.symptoms, lambda f: f.label):
            from_own = [f for f in same if is_own_description(f.doc_id)]
            from_rec = [f for f in same if not is_own_description(f.doc_id)]
            shown = (from_own or from_rec)[0]
            who = (
                "Your records and your own words both mention:"
                if from_own and from_rec
                else "You describe:"
                if from_own
                else "Your records mention:"
            )
            self.add(
                _node(
                    f"fact_{same[0].fact_id}",
                    S_SUMMARY,
                    _sentence(f"{who} {plain(shown.label)}{_when(shown)}"),
                    "patient_fact",
                    [ev(f.fact_id) for f in same],
                    meta={
                        "role": "symptom",
                        "from": "both"
                        if from_own and from_rec
                        else ("description" if from_own else "records"),
                        "label": lower_first(shown.label),
                    },
                )
            )
        for same in group_by_meaning(self.conditions, lambda f: f.label):
            from_own = [f for f in same if is_own_description(f.doc_id)]
            from_rec = [f for f in same if not is_own_description(f.doc_id)]
            f = (from_rec or from_own)[0]
            if from_rec and from_own:
                text = f"Your records document {plain(f.label)}, and you describe it too"
            elif from_own:
                text = f"You describe: {plain(f.label)}"
            elif f.certainty == "suspected":
                text = f"Your records mention {plain(f.label)} as a possibility"
            else:
                text = f"Your records document {plain(f.label)}"
            self.add(
                _node(
                    f"fact_{same[0].fact_id}",
                    S_SUMMARY,
                    _sentence(text),
                    "patient_fact",
                    [ev(x.fact_id) for x in same],
                    meta={
                        "role": "condition",
                        "from": "description" if (from_own and not from_rec) else "records",
                        "label": lower_first(f.label),
                    },
                )
            )
        # The headline finding of an imaging report belongs in the summary, once (section 2 then skips it).
        kind = imaging_kind(" ".join(f"{f.label} {f.snippet}" for f in self.ctx.facts))
        shown_findings = 0
        for f in self.rec:
            if f.category == "imaging_finding" and is_key_finding(f.label):
                label = lower_first(f.label).rstrip(".")
                self.add(
                    _node(
                        f"key_{f.fact_id}",
                        S_SUMMARY,
                        _sentence(
                            f"The {kind} report describes "
                            f"{label if is_plural_noun_phrase(label) else f'{_a(label)} {label}'}"
                        ),
                        "patient_fact",
                        [ev(f.fact_id)],
                        meta={"role": "key_finding"},
                    )
                )
                self._key_finding_ids.add(f.fact_id)
                shown_findings += 1
                if shown_findings >= MAX_KEY_FINDINGS:
                    break
        # What the clinician advised or proposed, in the record's own words.
        for f in [x for x in self.rec if x.category == "recommendation"][:2]:
            self.add(
                _node(
                    f"rec_{f.fact_id}",
                    S_SUMMARY,
                    _sentence(f"Your records say: {_PLAN_PREFIX.sub('', f.label)}{_when(f)}"),
                    "patient_fact",
                    [ev(f.fact_id)],
                    meta={"role": "recommendation", "label": lower_first(f.label)},
                )
            )
        # Results outside the range PRINTED on the report (never an outside range), with the value and that range.
        outside = [
            n
            for n in self.nodes
            if n.section == S_TESTS and n.meta.get("outside") and n.meta.get("kind") == "lab"
        ][:MAX_OUTSIDE_RESULTS]
        for n in outside:
            self.add(
                _node(
                    f"out_{n.id}",
                    S_SUMMARY,
                    _sentence(
                        f"Your {n.meta['test']} result is {n.meta['result']}, which is {n.meta['outside']} the range "
                        f"printed on your report ({n.meta['range_text']})"
                    ),
                    "patient_fact",
                    list(n.derived_from),
                    meta={
                        "role": "outside_range",
                        "test": n.meta["test"],
                        "result": n.meta["result"],
                        "direction": n.meta["outside"],
                        "range": n.meta["range_text"],
                    },
                )
            )
        listed = [c for c in self.med_cards if c.source != "description"]
        own_only = [c for c in self.med_cards if c.source == "description"]
        for group, lead, node_id in (
            (listed, "The medicines in your records are", "sum_treatment"),
            (own_only, "You say you also take", "sum_treatment_own"),
        ):
            if group:
                self.add(
                    _node(
                        node_id,
                        S_SUMMARY,
                        # A long list keeps to names (the doses are in the medicine section) so it stays easy to read.
                        _sentence(f"{lead} {join([c.phrase if len(group) <= 3 else c.name for c in group])}"),
                        "patient_fact",
                        [x for c in group for x in c.evidence],
                        meta={"role": "treatment"},
                    )
                )

    # ═══ 2. what the records show ═══
    def records(self) -> None:
        measures: list[NormalizedFact] = []
        for f in self.rec:
            if f.category in ("measurement", "vital_sign"):
                measures.append(f)
            elif f.category == "imaging_finding":
                if f.fact_id in self._key_finding_ids:
                    continue  # already the headline of the summary
                self.add(
                    _node(
                        f"fact_{f.fact_id}",
                        S_RECORDS,
                        _sentence(f"Your imaging report states: {lower_first(f.label)}{_when(f)}"),
                        "patient_fact",
                        [ev(f.fact_id)],
                        meta={"role": "imaging_report"},
                    )
                )
            elif f.category in _RECORD_VERBS:
                self.add(
                    _node(
                        f"fact_{f.fact_id}",
                        S_RECORDS,
                        # "Proposed treatment: chemotherapy" under "A recommendation in your records:" says it twice.
                        _sentence(f"{_RECORD_VERBS[f.category]}: {_PLAN_PREFIX.sub('', f.label)}{_when(f)}"),
                        "patient_fact",
                        [ev(f.fact_id)],
                        meta={"role": "record_statement"},
                    )
                )
        # Symptoms, conditions, medicines and tests have their own sections; the summary names the symptoms and
        # conditions, so they are not repeated here.
        if measures:
            parts = [f"{lower_first(f.label)} {_value(f)}".strip() for f in measures]
            self.add(
                _node(
                    "sum_measurements",
                    S_RECORDS,
                    _sentence(f"Measurements in your records: {'; '.join(parts)}"),
                    "patient_fact",
                    [ev(f.fact_id) for f in measures],
                )
            )
        for c in self.ctx.conflicts:
            high = c.kind in ("medication", "lab")
            text = _sentence(c.description)
            self.add(
                _node(
                    f"conf_{c.id}",
                    S_RECORDS,
                    text,
                    "interpretation",
                    [ev(x) for x in c.fact_ids],
                    flag="disagreement",
                    priority="high" if high else "medium",
                )
            )
            self.issue(
                "high" if high else "medium",
                text,
                "When records disagree, a doctor needs to say which one is right.",
                [f"conf_{c.id}"],
            )
