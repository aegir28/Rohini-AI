"""Controller: durable state graph. Order, retries (max 1), per-step and whole-run deadlines, budget, checkpoints
after every step, idempotent steps keyed by (case, step, input hash), early view after case building, and
'incomplete' (never partial-as-complete) on failure or timeout. Traces carry no patient text."""
from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from . import composer, interviewer, ledger, readers, reviewers, skillpacks, verifier
from .budget import BudgetExhausted, PaidCallsNotAllowed
from .context import Ctx, live_facts
from .gateway import ModelGateway
from .llm import LLM, Meter
from .prompts import PROMPTS
from .safety import record_rule_alarms, run_sentinel, scan_facts, scan_text
from .schemas import (Case, CaseRecord, Claim, Result, ResultItem, ResultSection, SourceOut, Trace, UrgentEvent,
                      canonical_json, input_hash, make_id)
from .settings import API_STEPS, RunConfig, step_plan
from .store import SQLiteStore, Store
from .synthetic import NotSynthetic, check_case, sniff_kind
from .texts import fixed, fixed_texts

OPTIONAL_STEPS = {"interim_review", "domain_screen", "deep_review", "challenge"}
PHASE_A = ["upload_check", "reading", "case_building", "questions"]
PHASE_B = ["interim_review", "domain_screen", "deep_review", "challenge", "verify", "ledger", "compose",
           "final_checks"]


class Refusal(Exception):
    def __init__(self, code: str, reason: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.reason = reason


@dataclass
class CaseInput:
    case_id: str
    language: str = "en"
    user_text: str = ""
    goal: str = ""
    data_class: str = "synthetic"
    answers: list[dict] = field(default_factory=list)
    docs: list[readers.RawDoc] = field(default_factory=list)
    user_id: str = "synthetic-user"


@dataclass
class RunOutput:
    state: str                        # complete | incomplete | failed | refused | awaiting_answers
    record: CaseRecord | None = None
    result: dict | None = None
    facts: list[dict] = field(default_factory=list)
    ledger: dict = field(default_factory=dict)
    traces: list[dict] = field(default_factory=list)
    status: dict = field(default_factory=dict)
    early: dict | None = None
    error: dict | None = None
    mock: bool = False


def api_fact(f) -> dict:
    s = f.source_refs[0] if f.source_refs else None
    return {"id": f.id, "kind": f.kind, "name": f.name, "value": f.value, "unit": f.unit, "ref_range": f.ref_range,
            "date": f.date, "status": f.status if f.status in ("verified", "uncertain", "user_reported") else "uncertain",
            "confidence": f.confidence,
            "source": {"document_id": s.document_id, "page": s.page, "exact_text": s.exact_text} if s else None,
            "extraction_method": s.extraction_method if s else None, "second_read_agrees": f.second_read_agrees}


def early_view(rec: CaseRecord) -> dict:
    """Labelled 'review still running': facts, timeline, conflicts, gaps (after case building)."""
    lang = rec.case.language
    return {"label": fixed("review_running", lang), "completeness": "incomplete", "case_version": rec.case.record_version,
            "facts": [api_fact(f) for f in live_facts(rec)],
            "timeline": [{"date": t.date, "fact_ids": t.fact_ids, "label": t.label} for t in rec.live("timeline")],
            "conflicts": [{"id": c.id, "type": c.type, "fact_ids": c.fact_ids, "description": c.description}
                          for c in rec.live("conflicts")],
            "gaps": [{"id": g.id, "description": g.description, "why_it_matters": g.why_it_matters}
                     for g in rec.live("gaps")]}


def _prompts_hash() -> str:
    return hashlib.sha256("|".join(sorted(p.id for p in PROMPTS.values())).encode()).hexdigest()[:12]


class Controller:
    def __init__(self, gateway: ModelGateway, cfg: RunConfig, store: Store | None = None, *,
                 packs_dir: str | None = None, run_id: str | None = None, created_at: str | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 on_early: Callable[[dict], Awaitable[None] | None] | None = None,
                 on_urgent: Callable[[CaseRecord], None] | None = None) -> None:
        self.gateway = gateway
        self.cfg = cfg
        self.store: Store = store or SQLiteStore(":memory:")
        self.packs_dir = packs_dir
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.created_at = created_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.clock = clock
        self.on_early = on_early
        self.on_urgent = on_urgent        # called the moment any alarm is written (persist / show at once)
        self.meter = Meter()
        self.llm = LLM(gateway, cfg, self.meter)
        self.ctx: Ctx | None = None
        self.steps: dict[str, dict[str, Any]] = {n: {"name": n, "status": "pending", "ms": 0} for n in API_STEPS}
        self.traces: list[dict] = []
        self.failed_steps: list[str] = []
        self.hard_failed = False
        self.error_code: str | None = None
        self.refusal: Refusal | None = None
        self._active_s = 0.0
        self._phase_start = 0.0
        self.early: dict | None = None
        self.docs: list[readers.RawDoc] = []
        self.plan = step_plan(cfg)

    # ------------------------------------------------------------------ record handling
    def _attach(self, rec: CaseRecord) -> CaseRecord:
        rec.set_urgent_hook(lambda r: self.on_urgent(r) if self.on_urgent else None)
        return rec

    def _restore(self, record_json: str) -> None:
        """Replace the working record by a snapshot (rollback / cached step) WITHOUT losing any alarm."""
        assert self.ctx is not None
        old = self.ctx.record
        new = self._attach(CaseRecord.model_validate_json(record_json))
        new.merge_urgent_from(old)
        self.ctx.record = new

    # ------------------------------------------------------------------ time and budget
    def _elapsed(self) -> float:
        return self._active_s + (self.clock() - self._phase_start)

    def _remaining(self) -> float:
        return self.cfg.deadline_s - self._elapsed()

    # ------------------------------------------------------------------ step runner
    def _hash(self, name: str, extra: Any = "") -> str:
        return input_hash(name, self.ctx.record, self.cfg.model_dump(), self.gateway.name, _prompts_hash(), extra)

    def _trace(self, name: str, t0: float, status: str, err: str | None, cached: bool) -> dict:
        m = self.meter.steps.get(name, {})
        # cost/tokens are the DELTA for this step only (meter is per step name; each step name runs once)
        tr = Trace(step=name, start=round(t0, 3), end=round(self.clock(), 3), ms=int((self.clock() - t0) * 1000),
                   model=m.get("model"), effort=m.get("effort"), prompt_version=m.get("prompt_version"),
                   input_tokens=m.get("input_tokens", 0), output_tokens=m.get("output_tokens", 0),
                   cost_usd=round(m.get("cost_usd", 0.0), 9), status=status, error_code=err, calls=m.get("calls", 0),
                   cached=cached, mock=self.gateway.is_mock)
        d = tr.model_dump()
        self.traces.append(d)
        return d

    def _set(self, name: str, status: str, ms: int = 0, reason: str | None = None) -> None:
        if name in self.steps:
            self.steps[name].update(status=status, ms=ms)
            if reason:
                self.steps[name]["skipped_reason"] = reason

    async def _step(self, name: str, fn: Callable[[Ctx], Awaitable[Any]], *, optional: bool = False,
                    extra_hash: Any = "", enabled: bool = True) -> bool:
        ctx = self.ctx
        assert ctx is not None
        t0 = self.clock()
        if not enabled:
            self._set(name, "skipped", 0, "config")
            self._trace(name, t0, "skipped", None, False)
            return True
        if self.hard_failed:
            self._set(name, "skipped", 0, "upstream_failure")
            self._trace(name, t0, "skipped", "upstream_failure", False)
            return False
        self._set(name, "running")
        if self._remaining() <= 0:
            return self._fail(name, t0, "timeout", optional)
        if self.meter.total_cost() > self.cfg.budget_usd:
            return self._fail(name, t0, "budget_exhausted", optional)
        h = self._hash(name, extra_hash)
        cached = self.store.get_step(ctx.record.case.id, name, h)
        if cached:
            self._restore(cached["record_json"])
            self._set(name, "done", 0)
            self._trace(name, t0, "done", None, True)
            return True
        snapshot = ctx.record.model_dump_json()
        err: str | None = None
        for attempt in range(2):                     # at most one retry
            try:
                remaining = max(0.01, self._remaining())
                await asyncio.wait_for(fn(ctx), timeout=min(self.cfg.step_deadline_s, remaining))
                err = None
                break
            except Refusal as e:
                self.refusal = e
                err = e.code
                self._restore(snapshot)
                break
            except (BudgetExhausted, PaidCallsNotAllowed) as e:
                err = getattr(e, "code", "budget_exhausted")
                self._restore(snapshot)
                break
            except asyncio.TimeoutError:
                err = "timeout"
            except Exception as e:                   # noqa: BLE001  (type name only, never the message: no patient text)
                err = f"step_error:{type(e).__name__}"
            self._restore(snapshot)
            if self._remaining() <= 0:
                break
        if err:
            return self._fail(name, t0, err, optional)
        ms = int((self.clock() - t0) * 1000)
        tr = self._trace(name, t0, "done", None, False)
        self.store.put_step(ctx.record.case.id, self.run_id, name, h, ctx.record.model_dump_json(), tr, "done")
        self._set(name, "done", ms)
        return True

    def _fail(self, name: str, t0: float, code: str, optional: bool) -> bool:
        ms = int((self.clock() - t0) * 1000)
        self._set(name, "failed", ms)
        self._trace(name, t0, "failed", code, False)
        self.failed_steps.append(name)
        self.error_code = self.error_code or code
        if not optional:
            self.hard_failed = True
        return False

    # ------------------------------------------------------------------ step functions
    async def _f_upload_check(self, ctx: Ctx) -> None:
        # RULE LANE FIRST: the person's own words are scanned before any refusal or model call.
        record_rule_alarms(ctx.record, {"user_text": ctx.record.case.user_text, "goal": ctx.record.case.goal},
                           where="user_text")
        raw = [(d.name, d.data) for d in self.docs]
        for name, data in raw:
            if sniff_kind(name, data) == "unknown":
                raise Refusal("unsupported_type", "unsupported file type")
        try:
            check_case({"data_class": ctx.record.case.data_class}, raw)
        except NotSynthetic as e:
            raise Refusal("not_synthetic", e.reason) from e
        await run_sentinel(self.llm, ctx.record, {"user_text": ctx.record.case.user_text,
                                                  "goal": ctx.record.case.goal}, where="user_text", step="upload_check")

    async def _f_reading(self, ctx: Ctx) -> None:
        report = await readers.read_documents(self.llm, ctx.record, self.docs, step="reading",
                                              max_concurrency=self.cfg.max_concurrency)
        ctx.notes["read_report"] = report.__dict__
        record_rule_alarms(ctx.record, {f"page{i}": p.text for i, p in enumerate(ctx.record.pages) if p.text},
                           where="page")
        # cross-document: e.g. pregnancy said in the person's text, BP and urine protein on the visit record
        record_rule_alarms(ctx.record, {"combined": "\n".join([ctx.record.case.user_text, ctx.record.case.goal] +
                                                              [p.text for p in ctx.record.pages])}, where="record")
        await run_sentinel(self.llm, ctx.record, {}, where="facts", step="reading", facts=live_facts(ctx.record))

    async def _f_case_building(self, ctx: Ctx) -> None:
        from .case_builder import build_case
        rep = build_case(ctx.record)
        ctx.notes["build_report"] = {"duplicate_groups": len(rep.duplicate_groups), "conflicts": rep.conflicts,
                                     "unit_conversion_failures": len(rep.unit_conversion_failures)}

    async def _f_questions(self, ctx: Ctx) -> None:
        await interviewer.run_interviewer(ctx, "questions")

    async def _f_answers(self, ctx: Ctx, answers: list[dict]) -> None:
        record_rule_alarms(ctx.record, {f"answer{i}": (a.get("text") or "") for i, a in enumerate(answers)},
                           where="answer")
        changed = interviewer.apply_answers(ctx, answers)
        texts = {f"answer{i}": (a.get("text") or "") for i, a in enumerate(answers) if a.get("text")}
        if texts:
            await run_sentinel(self.llm, ctx.record, texts, where="answer", step="questions")
        if changed:   # user fixed facts: new record version, derived sections rebuilt
            from .case_builder import build_case
            ctx.record.reset_derived()
            build_case(ctx.record)

    async def _f_interim(self, ctx: Ctx) -> None:
        await reviewers.run_interim(ctx, "interim_review")

    async def _f_screen(self, ctx: Ctx) -> None:
        if ctx.packs:
            await reviewers.run_screen(ctx, "domain_screen")
        ctx.notes["screen_checklists"] = len(ctx.packs)

    async def _f_deep(self, ctx: Ctx) -> None:
        planned: list[str] = []
        if self.cfg.planner and ctx.packs:
            planned = [p.domain_id for p in sorted(ctx.record.plan, key=lambda p: p.rank)] or \
                await reviewers.run_planner(ctx, "deep_review")
        info = await reviewers.run_deep_reviews(ctx, planned, "deep_review")
        ctx.notes["deep_review"] = info

    async def _f_challenge(self, ctx: Ctx) -> None:
        await reviewers.run_challenger(ctx, "challenge")

    async def _f_verify(self, ctx: Ctx) -> None:
        ctx.notes["verify_concerns"] = await verifier.verify_concerns(ctx, "verify")

    async def _f_ledger(self, ctx: Ctx) -> None:
        info = await ledger.run_ledger(ctx, "ledger")
        if info["missing"]:
            raise RuntimeError("ledger incomplete")     # never continue with a ledger that lost a concern

    async def _f_compose(self, ctx: Ctx) -> None:
        ctx.notes["compose"] = await composer.run_composer(ctx, "compose")

    async def _f_final(self, ctx: Ctx) -> None:
        ctx.notes["final"] = await composer.finalize_result(
            ctx, "final_checks", complete=not self.failed_steps, failed_steps=list(self.failed_steps))

    # ------------------------------------------------------------------ incomplete fallback
    def _incomplete_result(self) -> None:
        ctx = self.ctx
        assert ctx is not None
        rec, lang = ctx.record, ctx.language
        if rec.result and rec.result.completeness == "complete" and not self.failed_steps:
            return
        claims: list[Claim] = []
        for cf in rec.live("conflicts"):
            ids = [i for i in cf.fact_ids if rec.fact_by_id(i)]
            if ids and not verifier.code_check(rec, cf.description, ids):
                claims.append(Claim(id=make_id("clm", "cf", cf.id), text=cf.description, cited_ids=ids,
                                    section="conflicts_missing", verifier_verdict="supported", action="keep"))
        if any(d.scan_quality == "poor" for d in rec.live("documents")):
            from .texts import UNREADABLE_NOTE
            claims.append(Claim(id=make_id("clm", "unreadable"), text=UNREADABLE_NOTE[lang], kind="code_note",
                                section="conflicts_missing", verifier_verdict="supported", action="keep"))
        # rule lane over what will be shown (no model needed)
        seen = {(e.rule_id, e.where) for e in rec.urgent_events}
        new = []
        for cl in claims:
            for rid in scan_text(cl.text):
                if (rid, "output") not in seen:
                    seen.add((rid, "output"))
                    new.append(UrgentEvent(id=make_id("urg", rid, "output"), rule_id=rid, source="rule", where="output"))
        if new:
            rec.write("urgent_events", new, "safety")
        res = composer.assemble_result(ctx, claims, [], complete=False, failed_steps=list(self.failed_steps) or ["run"],
                                       urgent=rec.urgent(fixed_texts()), next_steps_model=[])
        rec.write("results", [res], "composer")

    # ------------------------------------------------------------------ run
    def _new_ctx(self, inp: CaseInput) -> Ctx:
        rec = CaseRecord(case=Case(id=inp.case_id, user_id=inp.user_id, language=inp.language,  # type: ignore[arg-type]
                                   data_class=inp.data_class, user_text=inp.user_text, goal=inp.goal,
                                   budget_cents=int(self.cfg.budget_usd * 100)), created_at=self.created_at)
        all_packs = skillpacks.load_all(self.packs_dir)
        packs = skillpacks.select_packs(all_packs, self.cfg.enabled_packs)
        return Ctx(self.llm, self.cfg, self._attach(rec), packs, all_packs)

    async def _phase_a(self, inp: CaseInput) -> bool:
        self.docs = inp.docs
        dh = [hashlib.sha256(d.data).hexdigest()[:16] for d in inp.docs]
        ok = await self._step("upload_check", self._f_upload_check, extra_hash=dh)
        if self.refusal:
            return False
        ok = ok and await self._step("reading", self._f_reading, extra_hash=dh)
        ok = ok and await self._step("case_building", self._f_case_building)
        if ok:
            self.early = early_view(self.ctx.record)
            if self.on_early:
                r = self.on_early(self.early)
                if asyncio.iscoroutine(r):
                    await r
        else:
            return False
        ok = ok and await self._step("questions", self._f_questions)
        return ok

    async def _phase_b(self, answers: list[dict]) -> None:
        if answers:
            await self._step("apply_answers", lambda c: self._f_answers(c, answers), optional=False,
                             extra_hash=answers)
        p = self.plan
        await self._step("interim_review", self._f_interim, optional=True, enabled=p["interim_review"] == "run")
        await self._step("domain_screen", self._f_screen, optional=True, enabled=p["domain_screen"] == "run")
        await self._step("deep_review", self._f_deep, optional=True, enabled=p["deep_review"] == "run")
        await self._step("challenge", self._f_challenge, optional=True, enabled=p["challenge"] == "run")
        await self._step("verify", self._f_verify)
        await self._step("ledger", self._f_ledger)
        await self._step("compose", self._f_compose)
        await self._step("final_checks", self._f_final)

    async def run(self, inp: CaseInput) -> RunOutput:
        """Whole pipeline (answers, if any, come from the input)."""
        self._phase_start = self.clock()
        self.ctx = self._new_ctx(inp)
        self.store.put_run(self.run_id, inp.case_id, "reading", {})
        ok = await self._phase_a(inp)
        if self.refusal:
            return self._output("refused")
        if ok:
            self.ctx.record.case.state = "analyzing"
            self.store.put_run(self.run_id, inp.case_id, "analyzing", {})
            await self._phase_b(inp.answers)
        return self._output(None)

    async def run_until_questions(self, inp: CaseInput) -> RunOutput:
        """Phase A only: reading, case building, early view, questions. State 'awaiting_answers'."""
        self._phase_start = self.clock()
        self.ctx = self._new_ctx(inp)
        ok = await self._phase_a(inp)
        self._active_s += self.clock() - self._phase_start
        if self.refusal:
            return self._output("refused")
        if not ok:
            return self._output(None)
        self.ctx.record.case.state = "awaiting_answers"
        self.store.put_run(self.run_id, inp.case_id, "awaiting_answers",
                           {"active_s": self._active_s, "steps": self.steps, "traces": self.traces})
        return self._output("awaiting_answers")

    async def resume(self, answers: list[dict]) -> RunOutput:
        """Phase B after the person answered (or skipped). Restores the record from the last checkpoint."""
        info = self.store.get_run(self.run_id)
        rj = self.store.latest_record(self.run_id)
        if not info or not rj:
            raise KeyError("unknown run")
        self._active_s = float(info["info"].get("active_s", 0.0))
        self.steps = info["info"].get("steps", self.steps)
        self.traces = info["info"].get("traces", [])
        rec = self._attach(CaseRecord.model_validate_json(rj))
        all_packs = skillpacks.load_all(self.packs_dir)
        self.ctx = Ctx(self.llm, self.cfg, rec, skillpacks.select_packs(all_packs, self.cfg.enabled_packs), all_packs)
        self._phase_start = self.clock()
        rec.case.state = "analyzing"
        await self._phase_b(answers)
        return self._output(None)

    # ------------------------------------------------------------------ output
    def _output(self, forced: str | None) -> RunOutput:
        ctx = self.ctx
        assert ctx is not None
        rec = ctx.record
        if forced == "refused":
            code = self.refusal.code if self.refusal else "validation"
            err = {"error": {"code": code, "message_key": f"err_{code}", "retry_after_s": None}}
            urg = rec.urgent(fixed_texts())
            if urg is not None:
                err["urgent"] = urg.model_dump()          # a refusal never hides an alarm
            return RunOutput(state="refused", record=None, traces=self.traces, early=None, mock=self.gateway.is_mock,
                             error=err,
                             status=self._status("refused", code))
        if forced == "awaiting_answers":
            return RunOutput(state="awaiting_answers", record=rec, early=self.early, traces=self.traces,
                             facts=[api_fact(f) for f in live_facts(rec)], mock=self.gateway.is_mock,
                             status=self._status("awaiting_answers", None))
        if self.failed_steps or rec.result is None:
            try:
                self._incomplete_result()
            except Exception:                       # noqa: BLE001
                pass
        complete = (not self.failed_steps and rec.result is not None and rec.result.completeness == "complete")
        state = "complete" if complete else "incomplete"
        rec.case.state = state
        problems = ledger.verify_complete(rec)
        led = {"concerns": [{"id": c.id, "text": c.text, "origin": c.origin, "fact_ids": c.fact_ids, "fate": c.fate,
                             "fate_reason": c.fate_reason, "merged_into": c.merged_into, "domain_id": c.domain_id}
                            for c in rec.live("concerns")],
               "entries": [e.model_dump() for e in rec.live("ledger")], "complete": not problems and bool(rec.ledger or not rec.live("concerns")),
               "problems": problems}
        res = rec.result.to_api() if rec.result else None
        if res is not None:
            res["mock"] = self.gateway.is_mock
        self.store.put_run(self.run_id, rec.case.id, state, {"active_s": self._elapsed()})
        return RunOutput(state=state, record=rec, result=res, facts=[api_fact(f) for f in live_facts(rec)],
                         ledger=led, traces=self.traces, status=self._status(state, self.error_code), early=self.early,
                         mock=self.gateway.is_mock)

    def _status(self, state: str, error_code: str | None) -> dict:
        ctx = self.ctx
        rec = ctx.record if ctx else None
        urgent = rec.urgent(fixed_texts()) if rec else None
        notes = dict(ctx.notes) if ctx else {}
        for k in ("compose", "final", "verify_concerns", "deep_review"):
            notes.setdefault(k, None)
        listed = [dict(self.steps[n]) for n in API_STEPS]
        for s in listed:   # steps switched off by configuration are reported 'skipped'
            if s["status"] == "pending" and self.plan.get(s["name"]) == "skipped":
                s["status"], s["skipped_reason"] = "skipped", "config"
        return {
            "final_state": state, "mock": self.gateway.is_mock, "config": self.cfg.name,
            "gateway": self.gateway.name, "run_id": self.run_id,
            "urgent": urgent.model_dump() if urgent else None,
            "urgent_rule_ids": sorted({e.rule_id for e in rec.urgent_events}) if rec else [],
            "steps": listed, "failed_steps": self.failed_steps, "error_code": error_code,
            "elapsed_s": round(self._elapsed(), 3), "cost_usd": round(self.meter.total_cost(), 9),
            "planner": ("run" if (self.cfg.planner and self.cfg.deep_review) else "skipped"),
            "unknown_config_keys": self.cfg.unknown_keys(),
            "injection_flags": len(rec.injection_flags) if rec else 0,
            "screen_checklists": notes.get("screen_checklists", 0),
            "notes": {k: v for k, v in notes.items() if v is not None},
        }
