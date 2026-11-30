"""Application service: cases, documents, jobs, results, share, chat, deletion. Routers stay thin."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from .. import companion, interviewer
from ..blobstore import BlobStore
from ..context import Ctx
from ..controller import CaseInput, Controller, api_fact
from ..gateway import MockGateway, ModelGateway
from ..llm import LLM
from ..readers import RawDoc
from ..schemas import CaseRecord, SECTION_MODELS
from ..safety import record_rule_alarms, scan_text
from ..settings import API_STEPS, load_config
from ..skillpacks import load_all, select_packs
from ..sqlstore import CaseGone, SqlStore
from ..texts import fixed_texts
from ..uploadguard import MAX_FILES_PER_CASE, UploadError, validate_upload
from .errors import ApiError
from .repo import Repo

LOG = logging.getLogger("rohini.api")
VERSION = "0.2.0"
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
CHAT_RESERVE_USD = 0.05
RUNNING = ("reading", "facts_ready", "analyzing")
READABLE = ("awaiting_answers", "analyzing", "complete", "incomplete")


@dataclass
class ApiSettings:
    gateway: str = "mock"
    config: str = "baseline_A"
    packs_dir: str | None = None
    user_budget_usd: float = 5.0
    rate_limits: dict[str, int] = field(default_factory=lambda: {"upload": 30, "analyze": 20, "chat": 30,
                                                                  "write": 120, "read": 600})
    rate_window_s: float = 60.0
    max_concurrent_jobs: int = 4
    max_job_attempts: int = 2
    public_base_url: str = ""

    @classmethod
    def from_env(cls) -> "ApiSettings":
        e = os.environ
        return cls(gateway=e.get("ROHINI_GATEWAY", "mock"), config=e.get("ROHINI_CONFIG", "baseline_A"),
                   packs_dir=e.get("ROHINI_SKILLPACKS_DIR"), user_budget_usd=float(e.get("ROHINI_USER_BUDGET_USD", "5")),
                   max_concurrent_jobs=int(e.get("ROHINI_MAX_JOBS", "4")),
                   public_base_url=e.get("ROHINI_PUBLIC_BASE_URL", ""))


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def check_id(v: str) -> str:
    if not ID_RE.match(v or ""):
        raise ApiError("forbidden_not_found")      # malformed ids never reach SQL and look like 'not found'
    return v


class Service:
    def __init__(self, db, blob: BlobStore, settings: ApiSettings,
                 gateway_factory: Callable[[], ModelGateway] | None = None) -> None:
        self.db, self.blob, self.s = db, blob, settings
        self.repo = Repo(db)
        self.gateway_factory = gateway_factory or self._default_gateway
        self.tasks: dict[str, asyncio.Task] = {}
        self._share_hits: dict[str, Any] = {}
        self.live: dict[str, Controller] = {}
        self._sem: asyncio.Semaphore | None = None

    def _default_gateway(self) -> ModelGateway:
        from ..cli import build_gateway
        return build_gateway(self.s.gateway, load_config(self.s.config))

    def _semaphore(self) -> asyncio.Semaphore:
        if self._sem is None:
            self._sem = asyncio.Semaphore(self.s.max_concurrent_jobs)
        return self._sem

    # ------------------------------------------------------------ guards
    def rate(self, uid: str, bucket: str) -> None:
        ra = self.repo.rate_hit(uid, bucket, self.s.rate_limits.get(bucket, 600), self.s.rate_window_s)
        if ra is not None:
            raise ApiError("rate_limited", ra)

    def share_limit(self, ip: str) -> int | None:
        """Public share endpoint: per-IP sliding window, in memory (keeps it off the user-keyed tables)."""
        import collections
        limit, window = self.s.rate_limits.get("share", 60), self.s.rate_window_s
        now = time.time()
        q = self._share_hits.setdefault(ip, collections.deque())
        while q and q[0] < now - window:
            q.popleft()
        if len(q) >= limit:
            return max(1, int(q[0] + window - now) + 1)
        q.append(now)
        return None

    def case_or_404(self, uid: str, cid: str) -> dict:
        c = self.repo.get_case(uid, check_id(cid))
        if c is None:
            raise ApiError("forbidden_not_found")
        return c

    def _caps(self) -> tuple[float, float]:
        return load_config(self.s.config).budget_usd, self.s.user_budget_usd

    def check_budget(self, uid: str, cid: str) -> None:
        cc, uc = self._caps()
        if not self.repo.budget_ok(uid, cid, cc, uc):
            raise ApiError("budget_exhausted")

    def reserve_budget(self, uid: str, cid: str, run_cap: float | None = None) -> float:
        """Atomic reservation against the case AND the user ledger (parallel cases share the user cap)."""
        cc, uc = self._caps()
        amt = self.repo.reserve(uid, cid, run_cap if run_cap is not None else cc, cc, uc)
        if amt is None:
            raise ApiError("budget_exhausted")
        return amt

    # ---- alarms: persisted the moment any lane fires, shown on Case / Status / Result / Chat
    def note_alarm(self, uid: str, cid: str, rule_id: str | None) -> None:
        if rule_id:
            self.repo.set_urgent(uid, cid, rule_id)

    def urgent_hook(self, uid: str, cid: str):
        def hook(rec: CaseRecord) -> None:
            if rec.urgent_events:
                self.note_alarm(uid, cid, rec.urgent_events[0].rule_id)
        return hook

    def _urgent_obj(self, c: dict) -> dict | None:
        if not c.get("urgent_rule_id"):
            return None
        return {"active": True, "message": fixed_texts()["urgent"][c["language"]], "rule_id": c["urgent_rule_id"]}

    # ------------------------------------------------------------ shapes
    def case_shape(self, c: dict) -> dict:
        urgent = self._urgent_obj(c)
        return {"id": c["id"], "language": c["language"], "state": c["state"], "record_version": c["record_version"],
                "document_count": len(self.repo.list_docs(c["user_id"], c["id"])), "created_at": iso(c["created_at"]),
                "urgent": urgent}

    @staticmethod
    def doc_shape(d: dict) -> dict:
        return {"id": d["id"], "name": d["name"], "mime": d["mime"], "pages": d["pages"], "status": d["status"],
                "scan_quality": d["scan_quality"]}

    # ------------------------------------------------------------ cases / documents
    def create_case(self, uid: str, language: Any) -> dict:
        if language not in ("en", "hi", "hinglish"):
            raise ApiError("validation")
        return self.case_shape(self.repo.create_case(uid, language))

    async def add_document(self, uid: str, cid: str, filename: str | None, data: bytes) -> dict:
        c = self.case_or_404(uid, cid)
        if c["state"] != "created":
            raise ApiError("case_not_ready")
        if len(self.repo.list_docs(uid, cid)) >= MAX_FILES_PER_CASE:
            raise ApiError("too_many_files")
        try:
            info = await asyncio.to_thread(validate_upload, filename, data)
        except UploadError as e:
            raise ApiError(e.code) from None
        sha = hashlib.sha256(data).hexdigest()
        if any(d["sha256"] == sha for d in self.repo.list_docs(uid, cid)):
            raise ApiError("validation")                      # same file twice
        path = self.blob.put(uid, cid, data)
        return self.doc_shape(self.repo.add_doc(uid, cid, info.safe_name, info.mime, sha, info.pages, path))

    def delete_document(self, uid: str, cid: str, did: str) -> None:
        c = self.case_or_404(uid, cid)
        d = self.repo.get_doc(uid, cid, check_id(did))
        if d is None:
            raise ApiError("forbidden_not_found")
        if c["state"] in RUNNING:
            raise ApiError("case_not_ready")
        self.blob.delete(d["storage_path"])
        self.db.run("DELETE FROM documents WHERE id=? AND user_id=?", (did, uid), uid=uid)
        self.repo.reset_case_derived(uid, cid)               # new record version: old derived data and shares go
        # alarms stay (sticky across record versions): they may come from chat, answers or the goal, not only documents
        self.repo.update_case(uid, cid, state="created", record_version=c["record_version"] + 1, active_run_id=None,
                              error_code=None)

    async def _cancel_job(self, cid: str) -> None:
        """Cancel and AWAIT the running job of a case, so nothing can be written after a delete (review H8)."""
        t = self.tasks.pop(cid, None)
        if t is not None and not t.done():
            t.cancel()
            try:
                await t
            except BaseException:  # noqa: BLE001
                pass
        self.live.pop(cid, None)

    async def delete_case(self, uid: str, cid: str) -> None:
        self.case_or_404(uid, cid)
        await self._cancel_job(cid)
        for d in self.repo.list_docs(uid, cid):
            self.blob.delete(d["storage_path"])
        self.blob.delete_prefix(f"{uid}/{cid}")
        self.repo.delete_case_rows(uid, cid)

    # ------------------------------------------------------------ jobs
    def start_analyze(self, uid: str, cid: str, goal_text: str | None) -> dict:
        c = self.case_or_404(uid, cid)
        if c["state"] in RUNNING or c["state"] == "awaiting_answers":
            return {"run_id": c["active_run_id"]}              # idempotent: already started
        if c["state"] not in ("created",):
            raise ApiError("case_not_ready")
        if not self.repo.list_docs(uid, cid):
            raise ApiError("validation")
        reserved = self.reserve_budget(uid, cid)
        run_id = "run_" + os.urandom(8).hex()
        if not self.repo.cas_state(uid, cid, ("created",), "reading", run_id):
            self.repo.settle(uid, cid, reserved, 0.0)
            c = self.case_or_404(uid, cid)                     # a concurrent request won: return its run
            return {"run_id": c["active_run_id"]}
        if goal_text:
            self.repo.update_case(uid, cid, goal_text=goal_text[:2000])
            hits = scan_text(goal_text)                        # rule lane NOW, before the job is even queued
            self.note_alarm(uid, cid, hits[0] if hits else None)
        self._submit(self.repo.create_job(uid, cid, "analyze", {"run_id": run_id, "reserved": reserved}), uid, cid)
        return {"run_id": run_id}

    def retry(self, uid: str, cid: str) -> dict:
        c = self.case_or_404(uid, cid)
        if c["state"] not in ("incomplete", "failed"):
            raise ApiError("case_not_ready")
        reserved = self.reserve_budget(uid, cid)
        run_id = "run_" + os.urandom(8).hex()
        if not self.repo.cas_state(uid, cid, ("incomplete", "failed"), "reading", run_id):
            self.repo.settle(uid, cid, reserved, 0.0)
            return {"run_id": self.case_or_404(uid, cid)["active_run_id"]}
        self.repo.update_case(uid, cid, error_code=None)
        self._submit(self.repo.create_job(uid, cid, "analyze", {"run_id": run_id, "reserved": reserved}), uid, cid)
        return {"run_id": run_id}

    def start_answers(self, uid: str, cid: str, answers: Any) -> dict:
        c = self.case_or_404(uid, cid)
        if not isinstance(answers, list) or len(answers) > 20:
            raise ApiError("validation")
        if c["state"] == "analyzing":
            return {"run_id": c["active_run_id"]}
        if c["state"] != "awaiting_answers":
            raise ApiError("case_not_ready")
        rec = self._record(uid, cid)
        key_of = {q.id: q.key for q in rec.live("user_questions")} if rec else {}
        out = []
        for a in answers:
            if not isinstance(a, dict) or a.get("question_id") not in key_of:
                raise ApiError("validation")
            out.append({"question_key": key_of[a["question_id"]], "choice_ids": [str(x) for x in (a.get("choice_ids") or [])][:10],
                        "text": str(a.get("text") or "")[:2000], "skipped": bool(a.get("skipped"))})
        reserved = self.reserve_budget(uid, cid)
        if not self.repo.cas_state(uid, cid, ("awaiting_answers",), "analyzing"):
            self.repo.settle(uid, cid, reserved, 0.0)
            return {"run_id": self.case_or_404(uid, cid)["active_run_id"]}
        for a in out:                                          # rule lane NOW on the person's answers
            hits = scan_text(a["text"])
            if hits:
                self.note_alarm(uid, cid, hits[0])
        self._submit(self.repo.create_job(uid, cid, "answers", {"run_id": c["active_run_id"], "answers": out,
                                                                "reserved": reserved}), uid, cid)
        return {"run_id": c["active_run_id"]}

    def _submit(self, jid: str, uid: str, cid: str) -> None:
        old = self.tasks.get(cid)
        if old is not None and not old.done():
            return                                              # one live job per case
        self.tasks[cid] = asyncio.get_running_loop().create_task(self._run_job(uid, jid))

    async def recover(self) -> dict[str, int]:
        """Startup: unfinished jobs are resumed from checkpoints; after too many attempts they are marked
        incomplete. A restart never produces a fake 'complete'."""
        resumed = failed = 0
        for j in self.repo.unfinished_jobs():
            uid, cid = j["user_id"], j["case_id"]
            if j["attempts"] >= self.s.max_job_attempts:
                self.repo.update_job(uid, j["job_id"], state="failed", error_code="restart_limit")
                self.repo.update_case(uid, cid, state="incomplete", error_code="run_failed")
                failed += 1
            else:
                self._submit(j["job_id"], uid, cid)
                resumed += 1
        return {"resumed": resumed, "marked_incomplete": failed}

    def _docs_for(self, uid: str, cid: str) -> list[RawDoc]:
        return [RawDoc(d["name"], self.blob.get(d["storage_path"]), d["mime"]) for d in self.repo.list_docs(uid, cid)]

    def _controller(self, uid: str, c: dict, run_id: str, reserved: float | None = None) -> Controller:
        cfg = load_config(self.s.config)
        if reserved is not None:
            cfg = cfg.model_copy(update={"budget_usd": reserved})   # the run can never spend more than it reserved
        ctl = Controller(self.gateway_factory(), cfg, SqlStore(self.db, uid, guard_case=c["id"]),
                         packs_dir=self.s.packs_dir, run_id=run_id, on_urgent=self.urgent_hook(uid, c["id"]))
        return ctl

    async def _run_job(self, uid: str, jid: str) -> None:
        job = self.repo.get_job(uid, jid)
        if job is None:
            return
        cid = job["case_id"]
        payload = json.loads(job["payload"])
        run_id = payload["run_id"]
        self.repo.update_job(uid, jid, state="running", attempts=job["attempts"] + 1)
        started = time.time()
        reserved = float(payload.get("reserved") or 0.0)
        if job["attempts"] > 0:
            # recovered job: the crashed attempt's spend is unknown, so its reservation stays booked (conservative)
            # and this attempt reserves again (review A-L3)
            cc, uc = self._caps()
            reserved = self.repo.reserve(uid, cid, cc, cc, uc) or 0.0
            if reserved <= 0.0:
                self.repo.update_job(uid, jid, state="failed", error_code="budget_exhausted")
                if self.repo.get_case(uid, cid):
                    self.repo.update_case(uid, cid, state="incomplete", error_code="budget_exhausted")
                self.tasks.pop(cid, None)
                return
        ctl: Controller | None = None
        try:
            async with self._semaphore():
                c = self.repo.get_case(uid, cid)
                if c is None:
                    return
                ctl = self._controller(uid, c, run_id, reserved or None)
                self.live[cid] = ctl

                async def on_early(_e: dict) -> None:
                    self.repo.cas_state(uid, cid, ("reading",), "facts_ready")

                ctl.on_early = on_early
                if job["kind"] == "analyze":
                    inp = CaseInput(case_id=cid, language=c["language"], user_text="", goal=c["goal_text"],
                                    data_class="synthetic", answers=[], docs=self._docs_for(uid, cid), user_id=uid)
                    out = await ctl.run_until_questions(inp)
                else:
                    out = await ctl.resume(payload["answers"])
                self._finish(uid, cid, jid, ctl, out, started)
        except asyncio.CancelledError:
            raise
        except CaseGone:
            pass                                                  # deleted while running: nothing is written
        except Exception as e:  # noqa: BLE001
            LOG.error("job failed type=%s case=%s", type(e).__name__, cid)       # type only, never the message
            if self.repo.get_case(uid, cid):
                self.repo.update_job(uid, jid, state="failed", error_code="run_failed")
                self.repo.update_case(uid, cid, state="failed", error_code="run_failed")
        finally:
            # spend is booked whatever happened (done, failed, cancelled): reservation -> actual
            if reserved or ctl is not None:
                self.repo.settle(uid, cid, reserved, ctl.meter.total_cost() if ctl else 0.0)
            self.live.pop(cid, None)
            cur = self.tasks.get(cid)
            if cur is not None and cur is asyncio.current_task():
                self.tasks.pop(cid, None)

    def _finish(self, uid: str, cid: str, jid: str, ctl: Controller, out, started: float) -> None:
        if self.repo.get_case(uid, cid) is None:
            raise CaseGone()
        rec = out.record
        fields: dict[str, Any] = {}
        if out.state == "refused":
            fields = {"state": "failed", "error_code": (out.error or {}).get("error", {}).get("code", "validation")}
        elif out.state == "awaiting_answers":
            fields = {"state": "awaiting_answers"}
        else:
            fields = {"state": out.state, "error_code": out.status.get("error_code")}
        if rec is not None:
            if rec.urgent_events:                    # only ever SET here, never cleared
                fields["urgent_rule_id"] = rec.urgent_events[0].rule_id
            fields["record_version"] = rec.case.record_version
            rj = rec.model_dump_json()      # final record (incl. an 'incomplete' result built after the last step)
            SqlStore(self.db, uid).put_step(cid, ctl.run_id, "final_state", hashlib.sha256(rj.encode()).hexdigest()[:24],
                                            rj, {"step": "final_state", "status": "done"}, "done")
            self.repo.save_record_items(uid, cid, rec.case.record_version, self._items(rec))
            by_sha = {d["sha256"]: d for d in self.repo.list_docs(uid, cid)}
            for d in rec.live("documents"):
                api = by_sha.get(d.sha256)
                if api:
                    self.repo.update_doc(uid, api["id"], status=d.read_status, scan_quality=d.scan_quality,
                                         pages=d.page_count or api["pages"])
        self.repo.save_traces(uid, cid, ctl.run_id, out.traces)
        self.repo.update_case(uid, cid, **fields)
        self.repo.update_job(uid, jid, state="done", payload=json.dumps(
            {"run_id": ctl.run_id, "steps": out.status.get("steps"), "elapsed_s": out.status.get("elapsed_s")}))

    @staticmethod
    def _items(rec: CaseRecord) -> list[tuple[str, str, int, str]]:
        items = []
        for sec in list(SECTION_MODELS) + ["results"]:
            for o in getattr(rec, sec):
                items.append((sec, getattr(o, "id", "") or sec, getattr(o, "version", 1), o.model_dump_json()))
        return items

    # ------------------------------------------------------------ reads
    def _record(self, uid: str, cid: str) -> CaseRecord | None:
        rj = SqlStore(self.db, uid).latest_record_for_case(cid)
        return CaseRecord.model_validate_json(rj) if rj else None

    def _docmap(self, uid: str, cid: str, rec: CaseRecord) -> dict[str, str]:
        by_sha = {d["sha256"]: d["id"] for d in self.repo.list_docs(uid, cid)}
        return {d.id: by_sha.get(d.sha256, d.id) for d in rec.live("documents")}

    def status(self, uid: str, cid: str) -> dict:
        c = self.case_or_404(uid, cid)
        job = self.repo.latest_job(uid, cid)
        steps = [{"name": n, "status": "pending", "ms": 0} for n in API_STEPS]
        elapsed = 0.0
        ctl = self.live.get(cid)
        if ctl is not None:
            steps = [{"name": s["name"], "status": s["status"], "ms": s["ms"]} for s in
                     (ctl.steps[n] for n in API_STEPS)]
            elapsed = ctl._elapsed()
        elif job and job["state"] == "done":
            p = json.loads(job["payload"])
            if p.get("steps"):
                steps = [{"name": s["name"], "status": s["status"], "ms": s["ms"]} for s in p["steps"]]
            elapsed = float(p.get("elapsed_s") or 0)
        elif job:
            elapsed = max(0.0, time.time() - job["created_at"])
        u = self._urgent_obj(c)
        return {"state": c["state"], "elapsed_s": round(elapsed, 3), "review_running": c["state"] in RUNNING,
                "steps": steps, "urgent": u, "message_key": f"status_{c['state']}"}

    def documents(self, uid: str, cid: str) -> list[dict]:
        self.case_or_404(uid, cid)
        return [self.doc_shape(d) for d in self.repo.list_docs(uid, cid)]

    def _names(self, uid: str, cid: str) -> dict[str, str]:
        return {d["id"]: d["name"] for d in self.repo.list_docs(uid, cid)}

    def facts(self, uid: str, cid: str) -> list[dict]:
        c = self.case_or_404(uid, cid)
        rec = self._record(uid, cid)
        if rec is None or c["state"] in ("created", "reading"):
            raise ApiError("case_not_ready")
        dm = self._docmap(uid, cid, rec)
        names = self._names(uid, cid)
        out = []
        for f in rec.facts:
            if "@v" in f.id or f.status == "rejected":
                continue
            d = api_fact(f)
            if d["source"]:
                d["source"]["document_id"] = dm.get(d["source"]["document_id"], d["source"]["document_id"])
                d["source"]["document_name"] = names.get(d["source"]["document_id"])
            d.pop("extraction_method", None)
            d.pop("second_read_agrees", None)
            out.append(d)
        return out

    def questions(self, uid: str, cid: str) -> list[dict]:
        c = self.case_or_404(uid, cid)
        rec = self._record(uid, cid)
        if rec is None or c["state"] in ("created", "reading", "facts_ready"):
            raise ApiError("case_not_ready")
        return [{"id": q.id, "text": q.text, "why": q.why, "type": q.type,
                 "choices": [{"id": ch.id, "label": ch.label} for ch in q.choices], "allow_skip": True}
                for q in rec.live("user_questions")][:5]

    def result(self, uid: str, cid: str) -> dict:
        c = self.case_or_404(uid, cid)
        if c["state"] not in ("complete", "incomplete"):
            raise ApiError("case_not_ready")
        return self._result_api(uid, cid)

    def _result_api(self, uid: str, cid: str, public: bool = False) -> dict:
        rec = self._record(uid, cid)
        if rec is None or rec.result is None:
            raise ApiError("case_not_ready")
        res = rec.result.to_api()
        c = self.repo.get_case(uid, cid)
        if c is not None and c.get("urgent_rule_id"):
            res["urgent"] = self._urgent_obj(c)               # alarms raised later (chat, fact edit) are shown too
        dm = self._docmap(uid, cid, rec)
        names = self._names(uid, cid)
        if public:                    # file names are untrusted and may hold names/phone numbers: generic labels only
            names = {i: f"Document {n}" for n, i in enumerate(names, start=1)}
        for s in res["sources"]:
            s["document_id"] = dm.get(s["document_id"], s["document_id"])
            s["document_name"] = names.get(s["document_id"])
        return res

    async def patch_fact(self, uid: str, cid: str, fid: str, body: Any) -> dict:
        c = self.case_or_404(uid, cid)
        if not isinstance(body, dict) or body.get("action") not in ("confirm", "correct", "reject"):
            raise ApiError("validation")
        if c["state"] not in ("awaiting_answers", "complete", "incomplete"):
            raise ApiError("case_not_ready")
        rec = self._record(uid, cid)
        if rec is None or check_id(fid) not in {f.id for f in rec.facts if "@v" not in f.id}:
            raise ApiError("forbidden_not_found")
        act = body["action"]
        if act == "confirm":
            rec.revise("facts", fid, "user", status="verified", confidence=1.0)
        elif act == "reject":
            rec.revise("facts", fid, "user", status="rejected")
        else:
            ch = {k: str(body[k])[:200] for k in ("name", "value", "unit", "date") if body.get(k) is not None}
            if not ch:
                raise ApiError("validation")
            rec.revise("facts", fid, "user", status="user_reported", confidence=1.0, **ch)
        from ..case_builder import build_case
        rec.set_urgent_hook(self.urgent_hook(uid, cid))
        changed = rec.fact_by_id(fid)
        record_rule_alarms(rec, {"fact_edit": " ".join(str(body.get(k) or "") for k in ("name", "value", "unit", "date"))},
                           where="fact_edit", facts=[changed] if changed else [])
        rec.reset_derived()
        build_case(rec)
        cfg = load_config(self.s.config)
        cfg = cfg.model_copy(update={"interviewer_model": False})   # code part of the interviewer only
        ctx = Ctx(LLM(MockGateway(), cfg), cfg, rec)
        await interviewer.run_interviewer(ctx)
        ver = rec.case.record_version
        key = hashlib.sha256(f"{fid}|{json.dumps(body, sort_keys=True)}|{ver}".encode()).hexdigest()[:24]
        SqlStore(self.db, uid).put_step(cid, c["active_run_id"] or "run_fix", f"user_fix_v{ver}", key,
                                        rec.model_dump_json(), {"step": "user_fix", "status": "done"}, "done")
        self.repo.revoke_case_shares(uid, cid)
        self.repo.update_case(uid, cid, state="awaiting_answers", record_version=ver)
        return {"record_version": ver}

    # ------------------------------------------------------------ share
    def create_share(self, uid: str, cid: str) -> dict:
        c = self.case_or_404(uid, cid)
        if c["state"] not in ("complete", "incomplete"):
            raise ApiError("case_not_ready")
        res = self._result_api(uid, cid, public=True)
        token, exp = self.repo.create_share(uid, cid, json.dumps(res, ensure_ascii=False))
        return {"token": token, "url": f"{self.s.public_base_url}/v1/share/{token}", "expires_at": iso(exp)}

    def delete_share(self, uid: str, cid: str, token: str) -> None:
        self.case_or_404(uid, cid)
        if not self.repo.revoke_share(uid, cid, token):
            raise ApiError("forbidden_not_found")

    def shared_result(self, token: str) -> dict:
        if not token or len(token) > 128:
            raise ApiError("forbidden_not_found")
        r = self.repo.share_lookup(token)
        if r is None:
            raise ApiError("forbidden_not_found")
        return json.loads(r)

    # ------------------------------------------------------------ chat
    async def chat(self, uid: str, cid: str, message: Any) -> dict:
        c = self.case_or_404(uid, cid)
        if not isinstance(message, str) or not message.strip() or len(message) > 2000:
            raise ApiError("validation")
        rec = self._record(uid, cid)
        if rec is None or c["state"] not in READABLE:
            raise ApiError("case_not_ready")
        reserved = self.reserve_budget(uid, cid, run_cap=CHAT_RESERVE_USD)
        cfg = load_config(self.s.config)
        llm = LLM(self.gateway_factory(), cfg)
        rec.set_urgent_hook(self.urgent_hook(uid, cid))
        all_packs = load_all(self.s.packs_dir)
        ctx = Ctx(llm, cfg, rec, select_packs(all_packs, cfg.enabled_packs), all_packs)
        try:
            ans = await companion.chat(ctx, message)
        finally:
            self.repo.settle(uid, cid, reserved, llm.meter.total_cost())
        out = ans.model_dump(mode="json")
        cur = self.repo.get_case(uid, cid)
        if out.get("urgent") is None and cur and cur.get("urgent_rule_id"):
            out["urgent"] = self._urgent_obj(cur)             # sticky: any earlier alarm stays on every later answer
        return out
