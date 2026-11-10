"""Specialist gold scoring: which specialists a record snippet activates, scored per specialty.

Each gold case (evals/specialists/cases.yaml) is a short record snippet with the specialty that must be activated and the
neighbouring specialties that may also be. A snippet activates the specialists the production signal router selects for it
(registry/signals.yaml lexicons and the triggers of registry/agents.yaml; the baseline "always" specialists are not counted).
A second figure, `pack_recall`, says how often the specialty's own knowledge pack is among the nearest passages (the evidence
library's hashing embedder and similarity floor).

* recall(S)     of the cases that belong to S, the share where S is activated;
* precision(S)  of the cases that activate S, the share where S belongs (it is the expected one or an allowed neighbour).

A specialist below `MIN_PRECISION` is flagged in the admin accuracy dashboard. Scripted and deterministic: no model call. A
live-model run scores the specialists' real findings against the same expectations; this scores only whether the right
knowledge is brought to the right case."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import anyio

from app.agents.registry import SpecialtyRegistry
from app.casemodel import knowledge
from app.core.yamlfast import safe_load
from app.evidence.embedding import MIN_SIMILARITY, HashingEmbedder, cosine
from app.router.contracts import RouterInput
from app.router.signals import SignalExtractor
from app.router.strategies import RegistryRuleStrategy
from app.schemas import CaseV1

CASES = Path(__file__).resolve().parents[3] / "evals" / "specialists" / "cases.yaml"
MIN_PRECISION = 0.95
MIN_RECALL = 0.95


@dataclass
class SpecialtyScore:
    specialty: str
    cases: int = 0  # gold cases that belong to it
    hits: int = 0  # ... where it was activated
    activated: int = 0  # all cases that activated it
    correct: int = 0  # ... where it belongs
    pack_cases: int = 0
    pack_hits: int = 0  # cases where its own knowledge pack was among the nearest passages
    misses: list[str] = field(default_factory=list)
    false_alarms: list[str] = field(default_factory=list)

    @property
    def recall(self) -> float | None:
        return round(self.hits / self.cases, 4) if self.cases else None

    @property
    def pack_recall(self) -> float | None:
        return round(self.pack_hits / self.pack_cases, 4) if self.pack_cases else None

    @property
    def precision(self) -> float | None:
        return round(self.correct / self.activated, 4) if self.activated else None


def load_cases(path: Path = CASES) -> list[dict[str, Any]]:
    raw = safe_load(path.read_text(encoding="utf-8"))["cases"]
    return [{"specialty": s, **c} for s, rows in raw.items() for c in rows]


def _case(text: str) -> CaseV1:
    return CaseV1.model_validate(
        {
            "schema_version": "case.v1",
            "case_id": "gold",
            "demographics": {"age": 40, "sex": "F"},
            "chief_concern": text,
            "symptoms": [],
            "diagnoses": [],
            "history": [],
            "allergies": [],
            "medications": [],
            "investigations": {"labs": [], "imaging": [], "ecg": [], "pathology": []},
            "procedures": [],
            "surgeries": [],
            "treatment_history": [],
            "recommendations": [],
            "proposed": {"treatment": [], "procedure": []},
            "timeline_ref": "tl",
            "unresolved_questions": [],
            "missing_information": [],
            "evidence_refs": [],
            "extensions": {},
        }
    )


class _Router:
    """Which specialists the production signal router selects for a snippet (the baseline 'always' ones are not counted)."""

    def __init__(self) -> None:
        self.strategy = RegistryRuleStrategy(SpecialtyRegistry.from_file(), SignalExtractor.from_file())

    def activate(self, text: str) -> list[str]:
        proposal = anyio.run(self.strategy.propose, RouterInput(case=_case(text)))
        reg = {s.id: s for s in self.strategy._registry.specs()}
        baseline = {
            sid
            for sid, spec in reg.items()
            if spec.triggers and all(t.signal == "always" for t in spec.triggers)
        }
        return sorted({c.specialty for c in proposal.candidates} - baseline)


class _Packs:
    """Which specialties' knowledge packs the snippet retrieves best (hashing embedder, the evidence library's floor)."""

    def __init__(self) -> None:
        self.emb = HashingEmbedder()
        self.items = [(i.specialty, i) for p in knowledge.packs().values() for i in p.items]
        self.vecs = self.emb.embed([i.text for _, i in self.items])

    def top(self, text: str, k: int = 6) -> list[str]:
        q = self.emb.embed([text])[0]
        hits = sorted(
            ((cosine(q, v), spec) for (spec, _), v in zip(self.items, self.vecs, strict=True)), reverse=True
        )
        return list(dict.fromkeys(spec for sc, spec in hits[:k] if sc >= MIN_SIMILARITY))


def score(cases: list[dict[str, Any]] | None = None) -> dict[str, SpecialtyScore]:
    cases = cases if cases is not None else load_cases()
    router, packs = _Router(), _Packs()
    out = {s: SpecialtyScore(s) for s in knowledge.packs() if s != knowledge.INTERIM}
    for c in cases:
        want, ok = c["specialty"], {c["specialty"], *c.get("also", [])}
        out[want].pack_cases += 1
        out[want].pack_hits += want in packs.top(c["q"])
        got = router.activate(c["q"])
        out[want].cases += 1
        if want in got:
            out[want].hits += 1
        else:
            out[want].misses.append(c["q"][:60])
        for g in got:
            out[g].activated += 1
            if g in ok:
                out[g].correct += 1
            else:
                out[g].false_alarms.append(c["q"][:60])
    return out


def summary(scores: dict[str, SpecialtyScore]) -> dict[str, Any]:
    rows = {
        s: {
            "cases": v.cases,
            "recall": v.recall,
            "precision": v.precision,
            "pack_recall": v.pack_recall,
            "flagged": bool(v.precision is not None and v.precision < MIN_PRECISION),
        }
        for s, v in sorted(scores.items())
    }
    cases = sum(v.cases for v in scores.values())
    hits = sum(v.hits for v in scores.values())
    act = sum(v.activated for v in scores.values())
    cor = sum(v.correct for v in scores.values())
    return {
        "specialties": rows,
        "cases": cases,
        "recall": round(hits / cases, 4) if cases else None,
        "precision": round(cor / act, 4) if act else None,
        "pack_recall": round(sum(v.pack_hits for v in scores.values()) / cases, 4) if cases else None,
        "flagged": sorted(s for s, r in rows.items() if r["flagged"]),
        "min_precision": MIN_PRECISION,
        "method": "the production signal router (registry/signals.yaml and the agent triggers); pack recall is hashing-embedder retrieval over the knowledge packs; scripted, no model",
    }
