"""Stage 8 (the second-opinion layer), plain code driven by the rule packs.

* Treatment vs usual practice: what is usually done in this situation, next to what the records show, framed as
  QUESTIONS and never as a verdict. Source: the matching rule packs, which are marked engineer-drafted until a named
  clinician reviews them.
* Which kind of specialist to see, with the reason.
* What to bring: the pack's list plus whatever this case is missing.
* Doctor view: a compact clinical summary of the same case for the clinic visit (in-app only)."""

from pydantic import BaseModel, ConfigDict, Field

from app.casemodel.entities import CaseModel
from app.casemodel.names import join_points
from app.casemodel.packs import RulePack, select


class UsualPracticeRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str
    usual: str
    records_show: str
    question: str
    pack_id: str
    reviewed: bool


class SpecialistAdvice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    who: str
    why: str
    pack_id: str
    reviewed: bool


class SecondOpinion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    specialists: list[SpecialistAdvice] = Field(default_factory=list)
    usual_practice: list[UsualPracticeRow] = Field(default_factory=list)
    bring: list[str] = Field(default_factory=list)
    packs: list[str] = Field(default_factory=list)
    all_packs_reviewed: bool = False
    pack_note: str = ""


def _case_text(case: CaseModel) -> str:
    return " ".join(
        [
            *(c.name for c in case.conditions),
            *(s.name for s in case.symptoms),
            *(p.name for p in case.procedures),
            *(e.label for e in case.events),
            *case.patient_concerns,
        ]
    )


def build_second_opinion(case: CaseModel, packs: list[RulePack] | None = None) -> SecondOpinion:
    packs = packs if packs is not None else select(_case_text(case))
    plan_known = any(
        e.event_type == "treatment" and (e.doc_id or e.source == "explicit") for e in case.events
    )
    specialists: list[SpecialistAdvice] = []
    usual: list[UsualPracticeRow] = []
    bring: list[str] = []
    for pack in packs:
        for sp in pack.specialists:
            if all(sp.who != x.who for x in specialists):
                specialists.append(
                    SpecialistAdvice(
                        who=sp.who, why=sp.why, pack_id=pack.id, reviewed=pack.clinically_reviewed
                    )
                )
        for up in pack.usual_practice:
            usual.append(
                UsualPracticeRow(
                    topic=up.topic,
                    usual=up.usual,
                    records_show="The records do not say."
                    if not plan_known
                    else "A treatment step is mentioned; its details are not in the records.",
                    question=up.question,
                    pack_id=pack.id,
                    reviewed=pack.clinically_reviewed,
                )
            )
        for b in pack.bring:
            if b not in bring:
                bring.append(b)
    # Items this case is missing, from the rules' own findings
    for g in case.gaps:
        if g.rule_id in ("R05", "R06", "R10"):
            extra = {
                "R06": "The prescription, or the medicine packs and strips themselves",
                "R05": "The result of every test that was advised",
                "R10": "Any other record that covers this point: "
                + g.text.rstrip(".")[:1].lower()
                + g.text.rstrip(".")[1:],
            }[g.rule_id]
            if extra not in bring:
                bring.append(extra)
    reviewed = all(p.clinically_reviewed for p in packs)
    return SecondOpinion(
        specialists=specialists[:3],
        usual_practice=usual[:6],
        bring=bring[:10],
        packs=[p.id for p in packs],
        all_packs_reviewed=reviewed,
        pack_note=""
        if reviewed
        else "These points of usual practice come from a checklist written by the Agent Jenny team that has not yet been "
        "reviewed by a clinician. Treat them as things to ask, not as standards.",
    )


def doctor_view(case: CaseModel, so: SecondOpinion) -> dict[str, object]:
    """A compact summary for the clinic visit. Every line is an entity id plus the text it came from."""

    def line(ent_id: str, text: str) -> dict[str, str]:
        return {"id": ent_id, "text": text}

    return {
        "presenting": [line(c.id, c.name) for c in case.conditions[:4]],
        "timeline": [
            line(
                e.id,
                f"{e.date or 'undated'}: {e.label}"
                + (" (approximate)" if e.date_precision == "approx" else ""),
            )
            for e in sorted((e for e in case.events if e.date), key=lambda e: e.date or "")[:8]
        ],
        "symptoms": [line(s.id, s.name) for s in case.symptoms[:6]],
        "key_results": [
            line(
                o.id,
                f"{o.name} {o.value or ''} {o.unit or ''} ({o.status.replace('_', ' ')})".replace("  ", " "),
            )
            for o in case.observations
            if o.status in ("low", "high", "not_classifiable")
        ][:8],
        "imaging": [
            line(
                i.id,
                f"{i.modality} {'image (AI observation)' if i.is_image else 'report'}"
                f"{' ' + i.study_date if i.study_date else ''}: {join_points(i.findings[:2])}",
            )
            for i in case.imaging
        ],
        "medicines": [line(m.id, f"{m.name} {m.dose or ''}".strip()) for m in case.medications],
        "discrepancies": [line(d.id, d.text) for d in case.discrepancies if d.rule_id != "R11"],
        "gaps": [line(g.id, g.text) for g in case.gaps],
        "specialist_to_consider": [s.who for s in so.specialists],
    }
