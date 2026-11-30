"""Case Record (doc 03 section 1) and API shapes (doc 05). Single-writer rule enforced in code."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

Language = Literal["en", "hi", "hinglish"]
ObjStatus = Literal["verified", "uncertain", "user_reported", "rejected"]
FactKind = Literal["lab_value", "diagnosis", "finding", "medicine", "dose", "symptom", "procedure", "history",
                   "allergy", "vitals"]
SCHEMA_VERSION = "1"
DISCLAIMER_VERSION = "fixed_texts-unreviewed-1"


def make_id(prefix: str, *parts: Any) -> str:
    h = hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{h}"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Obj(Strict):
    id: str
    case_id: str = ""
    user_id: str = ""
    version: int = 1
    created_at: str = ""
    created_by: str = ""
    status: ObjStatus = "verified"
    supersedes_id: str | None = None


# ---------------------------------------------------------------- record objects
class Case(Strict):
    id: str
    user_id: str = "synthetic-user"
    language: Language = "en"
    data_class: str = "synthetic"
    record_version: int = 1
    state: str = "created"
    deadline_at: str | None = None
    budget_cents: int = 0
    user_text: str = ""
    goal: str = ""


class Document(Obj):
    name: str = ""
    storage_path: str = ""
    mime: str = ""
    sha256: str = ""
    page_count: int = 0
    doc_type: Literal["lab", "prescription", "scan_report", "discharge", "other"] = "other"
    doc_date: str | None = None
    source_org: str | None = None
    scan_quality: Literal["good", "poor"] | None = None
    malware_scan_result: str = "not_scanned"
    read_status: Literal["queued", "reading", "read", "failed"] = "queued"


class PageText(Obj):
    document_id: str
    page: int
    text: str = ""
    has_text_layer: bool = False
    method: Literal["text_layer", "vision", "none"] = "none"


class SourceRef(Strict):
    document_id: str
    page: int
    region: tuple[float, float, float, float] | None = None
    span: tuple[int, int] | None = None
    exact_text: str
    extraction_method: Literal["text_layer", "vision"] = "text_layer"
    reader_run_id: str = ""


class Fact(Obj):
    kind: FactKind
    name: str
    value: str | None = None
    unit: str | None = None
    ref_range: str | None = None
    date: str | None = None
    source_refs: list[SourceRef] = Field(default_factory=list)
    confidence: float = 0.9
    second_read_agrees: bool | None = None
    extra: dict[str, str] = Field(default_factory=dict)  # e.g. dose/frequency for medicines


class TimelineEvent(Obj):
    date: str
    fact_ids: list[str] = Field(default_factory=list)
    label: str = ""


class TrendPoint(Strict):
    date: str | None
    value: float
    unit: str
    fact_id: str


class Trend(Obj):
    measure: str
    points: list[TrendPoint] = Field(default_factory=list)
    direction: Literal["up", "down", "flat", "single"] = "single"
    unit_normalised: bool = True


class Medicine(Obj):
    name_as_written: str
    normalised_name: str | None = None
    dose: str | None = None
    frequency: str | None = None
    start_date: str | None = None
    stop_date: str | None = None
    prescriber: str | None = None
    fact_ids: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)


class Symptom(Obj):
    text: str
    onset: str | None = None
    severity: str | None = None
    source: Literal["user"] = "user"
    safety_flag: str | None = None


class Conflict(Obj):
    type: Literal["value", "medicine", "diagnosis", "date"]
    fact_ids: list[str] = Field(default_factory=list)
    description: str = ""
    resolved: bool = False


class Gap(Obj):
    description: str
    why_it_matters: str = ""
    ask_user: bool = True
    rank_score: float = 0.0
    kind: str = "other"
    fact_ids: list[str] = Field(default_factory=list)


class Hypothesis(Obj):
    label: str
    evidence_for: list[str] = Field(default_factory=list)
    evidence_against: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    origin: Literal["interim", "specialist"] = "interim"
    confidence_words: str = "possibility to discuss"


class DomainFinding(Obj):
    domain_id: str
    pack_version: str = ""
    outcome: Literal["concern", "no_signal", "cannot_tell"]
    fact_ids: list[str] = Field(default_factory=list)
    note: str = ""
    depth: Literal["screen", "deep"] = "screen"


class Concern(Obj):
    text: str
    origin: str = ""
    fact_ids: list[str] = Field(default_factory=list)
    fate: Literal["included", "merged_into", "unsupported", "unresolved"] | None = None
    fate_reason: str = ""
    merged_into: str | None = None
    domain_id: str | None = None


class PlanEntry(Obj):
    domain_id: str
    reason: str = ""
    rank: int = 0


class ConcernCheck(Obj):
    concern_id: str
    verdict: Literal["supported", "weak", "unsupported"]
    reasons: list[str] = Field(default_factory=list)
    repaired: bool = False
    repaired_text: str | None = None


class LedgerEntry(Obj):
    concern_id: str
    fate: Literal["included", "merged_into", "unsupported", "unresolved"]
    reason: str = ""
    merged_into: str | None = None
    downgraded: bool = False


class Question(Obj):
    """A question for the person's doctor (result)."""
    text: str
    why_ask: str = ""
    fact_ids: list[str] = Field(default_factory=list)
    could_change: Literal["urgency", "understanding", "tests", "treatment_discussion"] = "understanding"
    rank: int = 0


class Choice(Strict):
    id: str
    label: str


class UserQuestion(Obj):
    """A question the interviewer asks the person (API Question shape)."""
    key: str
    text: str
    why: str = ""
    type: Literal["single", "multi", "text"] = "single"
    choices: list[Choice] = Field(default_factory=list)
    allow_skip: bool = True
    gap_id: str | None = None
    rank_score: float = 0.0


class UserAnswer(Obj):
    question_key: str
    choice_ids: list[str] = Field(default_factory=list)
    text: str = ""
    skipped: bool = False


class Claim(Obj):
    text: str
    cited_ids: list[str] = Field(default_factory=list)
    concern_ids: list[str] = Field(default_factory=list)
    section: str = "attention"
    detail: str | None = None
    verifier_verdict: Literal["supported", "weak", "unsupported"] | None = None
    action: Literal["keep", "downgrade", "remove"] | None = None
    reasons: list[str] = Field(default_factory=list)
    kind: Literal["model", "code_note"] = "model"   # code_note = fixed code-authored note, no facts to verify


class InjectionFlag(Obj):
    document_id: str
    page: int
    pattern_id: str
    snippet_hash: str = ""
    line_no: int = 0


class UrgentEvent(Obj):
    rule_id: str
    source: str  # rule | model
    where: str = ""  # user_text | fact | output | answer | chat


# ---------------------------------------------------------------- API shapes
class Urgent(Strict):
    active: Literal[True] = True
    message: str
    rule_id: str


class ResultItem(Strict):
    id: str
    text: str
    detail: str | None = None
    source_fact_ids: list[str] = Field(default_factory=list)
    kind: Literal["model", "code_note"] = "model"      # code_note = fixed text written by code, not by a model


class ResultSection(Strict):
    id: Literal["attention", "connections", "changes", "conflicts_missing", "possibilities", "next_steps"]
    title: str
    summary: str
    items: list[ResultItem] = Field(default_factory=list)


class TopQuestion(Strict):
    id: str
    text: str
    why_ask: str = ""
    source_fact_ids: list[str] = Field(default_factory=list)
    could_change: Literal["urgency", "understanding", "tests", "treatment_discussion"] = "understanding"


class NextStep(Strict):
    id: str
    text: str


class SourceOut(Strict):
    fact_id: str
    document_id: str
    page: int
    exact_text: str
    document_name: str | None = None
    extraction_method: Literal["text_layer", "vision"] | None = None


class Result(Strict):
    id: str = ""
    case_version: int = 1
    language: Language = "en"
    completeness: Literal["complete", "incomplete"] = "incomplete"
    disclaimer: str = ""
    disclaimer_version: str = DISCLAIMER_VERSION
    screen_note: str | None = None
    sections: list[ResultSection] = Field(default_factory=list)
    top_questions: list[TopQuestion] = Field(default_factory=list)
    next_steps: list[NextStep] = Field(default_factory=list)
    sources: list[SourceOut] = Field(default_factory=list)
    urgent: Urgent | None = None
    claims: list[Claim] = Field(default_factory=list)
    review_note: str | None = None
    mock: bool = False

    def to_api(self) -> dict[str, Any]:
        d = self.model_dump(mode="json", exclude={"claims", "id", "disclaimer_version", "mock", "review_note"})
        return d


class ChatAnswer(Strict):
    answer: str
    source_fact_ids: list[str] = Field(default_factory=list)
    refused: bool = False
    urgent: Urgent | None = None


class StepStatus(Strict):
    name: str
    status: Literal["pending", "running", "done", "skipped", "failed"] = "pending"
    ms: int = 0


class Trace(Strict):
    """No patient text, ever (T5). Only ids, counts, hashes, names."""
    step: str
    start: float = 0.0
    end: float = 0.0
    ms: int = 0
    model: str | None = None
    effort: str | None = None
    prompt_version: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    status: str = "done"
    error_code: str | None = None
    calls: int = 0
    cached: bool = False
    mock: bool = False


# ---------------------------------------------------------------- the record with single-writer rule
class SingleWriterViolation(Exception):
    pass


# section -> allowed writers (create) ; REVISERS: allowed to create a new version of an existing object
WRITERS: dict[str, set[str]] = {
    "documents": {"intake"},
    "pages": {"reader"},
    "facts": {"reader"},
    "timeline": {"case_builder"},
    "trends": {"case_builder"},
    "medicines": {"case_builder"},
    "conflicts": {"case_builder"},
    "symptoms": {"interviewer"},
    "gaps": {"interviewer"},
    "user_questions": {"interviewer"},
    "answers": {"interviewer"},
    "hypotheses": {"interim_doctor", "deep_review"},
    "domain_findings": {"screen", "deep_review"},
    "concerns": {"interim_doctor", "screen", "deep_review", "challenger", "composer"},
    "plan": {"planner"},
    "concern_checks": {"verifier"},
    "ledger": {"ledger"},
    "claims": {"composer"},
    "questions": {"composer"},
    "injection_flags": {"reader"},
    "urgent_events": {"safety"},
    "results": {"composer"},
}
REVISERS: dict[str, set[str]] = {
    "facts": {"user"},
    "documents": {"reader", "intake"},
    "concerns": {"ledger"},
    "ledger": {"ledger"},
    "claims": {"verifier"},
}

SECTION_MODELS: dict[str, type[Obj]] = {
    "documents": Document, "pages": PageText, "facts": Fact, "timeline": TimelineEvent, "trends": Trend,
    "medicines": Medicine, "conflicts": Conflict, "symptoms": Symptom, "gaps": Gap,
    "user_questions": UserQuestion, "answers": UserAnswer, "hypotheses": Hypothesis,
    "domain_findings": DomainFinding, "concerns": Concern, "plan": PlanEntry,
    "concern_checks": ConcernCheck, "ledger": LedgerEntry, "claims": Claim, "questions": Question,
    "injection_flags": InjectionFlag, "urgent_events": UrgentEvent,
}


class CaseRecord(Strict):
    schema_version: str = SCHEMA_VERSION
    case: Case
    created_at: str = ""
    documents: list[Document] = Field(default_factory=list)
    pages: list[PageText] = Field(default_factory=list)
    facts: list[Fact] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    trends: list[Trend] = Field(default_factory=list)
    medicines: list[Medicine] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    symptoms: list[Symptom] = Field(default_factory=list)
    gaps: list[Gap] = Field(default_factory=list)
    user_questions: list[UserQuestion] = Field(default_factory=list)
    answers: list[UserAnswer] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    domain_findings: list[DomainFinding] = Field(default_factory=list)
    concerns: list[Concern] = Field(default_factory=list)
    plan: list[PlanEntry] = Field(default_factory=list)
    concern_checks: list[ConcernCheck] = Field(default_factory=list)
    ledger: list[LedgerEntry] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)
    injection_flags: list[InjectionFlag] = Field(default_factory=list)
    urgent_events: list[UrgentEvent] = Field(default_factory=list)
    results: list[Result] = Field(default_factory=list)
    # Not serialised: called whenever an urgent event is written, so the owner can persist/show it at once.
    _on_urgent: Any = PrivateAttr(default=None)

    def set_urgent_hook(self, fn: Any) -> None:
        self._on_urgent = fn

    def merge_urgent_from(self, other: "CaseRecord") -> None:
        """Alarms are never lost: used when a snapshot is restored (step rollback / cached step)."""
        have = {e.id for e in self.urgent_events}
        extra = [e for e in other.urgent_events if e.id not in have]
        if extra:
            self.urgent_events.extend(extra)
            if self._on_urgent:
                self._on_urgent(self)

    # -- writes
    def _check(self, section: str, writer: str, table: dict[str, set[str]]) -> None:
        if section not in table or writer not in table[section]:
            raise SingleWriterViolation(f"{writer!r} may not write section {section!r}")

    def write(self, section: str, objs: list[Any], writer: str) -> None:
        self._check(section, writer, WRITERS)
        cur = getattr(self, section)
        existing = {getattr(o, "id", None) for o in cur}
        for o in objs:
            if section != "results":
                if o.id in existing:
                    raise ValueError(f"object {o.id} already exists in {section}; use revise")
                if not o.case_id:
                    o.case_id = self.case.id
                if not o.user_id:
                    o.user_id = self.case.user_id
                if not o.created_by:
                    o.created_by = writer
                if not o.created_at:
                    o.created_at = self.created_at
                existing.add(o.id)
            cur.append(o)
        if section == "urgent_events" and objs and self._on_urgent:
            self._on_urgent(self)

    def revise(self, section: str, old_id: str, writer: str, **changes: Any) -> Any:
        """New version of an object; old one is kept with supersedes link (nothing is overwritten)."""
        self._check(section, writer, REVISERS)
        cur = getattr(self, section)
        old = next((o for o in reversed(cur) if o.id == old_id), None)
        if old is None:
            raise KeyError(old_id)
        data = old.model_dump()
        data.update(changes)
        data["version"] = old.version + 1
        data["supersedes_id"] = old.id + f"@v{old.version}"
        data["created_by"] = writer
        new = type(old).model_validate(data)
        # keep the old version under a versioned id so ids stay unique, new version keeps the live id
        idx = cur.index(old)
        archived = old.model_copy(update={"id": old.id + f"@v{old.version}"})
        cur[idx] = archived
        cur.append(new)
        return new

    # -- reads
    def live(self, section: str) -> list[Any]:
        return [o for o in getattr(self, section) if "@v" not in o.id]

    def reset_derived(self) -> None:
        """New record version after a user fix: derived sections are rebuilt; old versions live in checkpoints."""
        for sec in ("timeline", "trends", "medicines", "conflicts", "gaps", "user_questions", "hypotheses",
                    "domain_findings", "concerns", "plan", "concern_checks", "ledger", "claims", "questions",
                    "results"):
            setattr(self, sec, [])
        self.case.record_version += 1

    def fact_by_id(self, fid: str) -> Fact | None:
        for f in self.facts:
            if f.id == fid:
                return f
        return None

    @property
    def result(self) -> Result | None:
        return self.results[-1] if self.results else None

    def urgent(self, texts: dict[str, dict[str, str]]) -> Urgent | None:
        if not self.urgent_events:
            return None
        ev = self.urgent_events[0]
        return Urgent(message=texts["urgent"][self.case.language], rule_id=ev.rule_id)


def canonical_json(model: BaseModel | dict | list) -> str:
    """Stable JSON without timestamps, for idempotency hashes."""
    data = model.model_dump(mode="json") if isinstance(model, BaseModel) else model

    def strip(x: Any) -> Any:
        if isinstance(x, dict):
            return {k: strip(v) for k, v in sorted(x.items()) if k != "created_at"}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x

    return json.dumps(strip(data), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def input_hash(*parts: Any) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update((p if isinstance(p, str) else canonical_json(p)).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:24]
