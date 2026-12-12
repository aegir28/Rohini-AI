"""LIVE-model evaluation: the production pipeline with the real model (GPT-6 Luna) in place of the scripted one.

    cd backend
    python ../evals/live/live_eval.py --suite all --out ../evals/reports/live   (the provider key comes from the app settings)

Two suites, both on SYNTHETIC cases only (the model's provider is approved for synthetic data only):

* `casemodel` (evals/casemodel, 20 cases): each case's printed pages become PDFs, the live pipeline reads them (the
  model's reading AND the code's), builds the case, runs the rules and writes the patient report. Scored against the
  case's expected.json: lab value / unit / status read correctly, the planted problems caught, false alarms, the
  urgent banner, question relevance, banned wording and uncited claims. The scripted-facts eval hands the engine the
  facts by hand; here the model has to read them from the page.
* `harness` (evals/cases, 24 cases): the same metrics as evals/run_eval.py (provenance, uncertainty and contradiction
  preservation, medication issues, timeline, routing, safety lint, reading level), but every specialist, the Interim
  Doctor and the report writer are the live model. No unsupported claim is planted (a live model cannot be told to
  make one), so `unsupported_claim_removal` counts what the verifier removed from the model's OWN statements.

What this is NOT: clinical validation. The cases are synthetic and engineer-written, the expected answers have not been
reviewed by a clinician, and only typed PDFs are read (no photos, no handwriting). See docs/clinical-validation-protocol.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
for p in (str(BACKEND), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("ADVISORAI_DATA_MODE", "synthetic_only")

import logging  # noqa: E402

from evals.harness.contracts import EvalCase  # noqa: E402
from evals.harness.metrics import RunArtifacts, all_metrics  # noqa: E402
from evals.harness.runner import _facts_json, load_cases  # noqa: E402
from pydantic import SecretStr  # noqa: E402

from app.agents.registry import SpecialtyRegistry  # noqa: E402
from app.ai.gateway import AIGateway, GatewayConfig  # noqa: E402
from app.ai.providers.openai import OpenAIChatProvider  # noqa: E402
from app.ai.registry import ModelRegistry  # noqa: E402
from app.ai.usage import AIMetrics, InMemoryUsageSink  # noqa: E402
from app.casemodel import quality  # noqa: E402
from app.casemodel.adapter import sources as case_sources  # noqa: E402
from app.casemodel.build import build_case  # noqa: E402
from app.casemodel.crosscheck import reconcile  # noqa: E402
from app.casemodel.evaluate import BANNED, _walk_text  # noqa: E402
from app.casemodel.guard import CLAIM_SECTIONS  # noqa: E402
from app.casemodel.rules import run_rules  # noqa: E402
from app.docintel.contracts import DocumentText  # noqa: E402
from app.orchestration.contracts import CaseContext  # noqa: E402
from app.orchestration.policy import OrchestrationPolicy  # noqa: E402
from app.orchestration.results import parse_results  # noqa: E402
from app.orchestration.service import OrchestrationService  # noqa: E402
from app.orchestration.store import CaseInputs, DocInfo, InMemoryOrchestrationStore  # noqa: E402
from app.orchestration.workflows import WorkflowRegistry  # noqa: E402
from app.router.signals import SignalExtractor  # noqa: E402
from app.safety.output_lint import lint_document  # noqa: E402
from tests.docs_support import make_pdf  # noqa: E402
from tests.orch_support import FakeStorage  # noqa: E402

MODELS_FILE = ROOT / "registry" / "models.yaml"


class EventLog(logging.Handler):
    """Counts the pipeline's own safety events per run: model answers rejected (and why), specialists unavailable."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())

    def for_run(self, run_id: uuid.UUID) -> dict[str, Any]:
        mine = [ln for ln in self.lines if str(run_id) in ln]
        rejected = [ln for ln in mine if "rejected" in ln]
        reasons: dict[str, int] = {}
        for ln in rejected:
            for v in re.findall(r"violations=([\w:,_-]+)", ln):
                for part in v.split(","):
                    reasons[part] = reasons.get(part, 0) + 1
        return {"answers_rejected": len(rejected), "reject_reasons": reasons, "warnings": len(mine)}


EVENTS = EventLog()
logging.getLogger().addHandler(EVENTS)
CASEMODEL_DIR = ROOT / "evals" / "casemodel"
OWNER = uuid.UUID("11111111-1111-4111-8111-111111111111")
MODEL = "gpt-6-luna"


# ── the live provider ────────────────────────────────────────────────────────────────────────────────


class RecordingProvider:
    """The real Chat Completions adapter (as on Render: ADVISORAI_OPENAI_API=chat), keeping each request so the
    harness metrics that read prompts still work. Nothing is written to disk."""

    def __init__(self, inner: OpenAIChatProvider) -> None:
        self._inner = inner
        self.requests: list[Any] = []
        self.name = inner.name

    def __getattr__(self, item: str) -> Any:
        return getattr(self._inner, item)

    async def complete(self, request: Any) -> Any:
        self.requests.append(request)
        return await self._inner.complete(request)


def live_gateway(timeout_s: float) -> tuple[AIGateway, RecordingProvider, InMemoryUsageSink]:
    from app.core.config import Settings  # the key is read in the settings only (repository rule ai-boundary)

    configured = Settings.model_fields["openai_api_key"].default
    try:
        configured = Settings().openai_api_key or configured
    except Exception:  # settings that do not validate in this shell: the proxy-injected placeholder below
        configured = None
    key = configured or SecretStr("sk-injected-by-proxy")
    provider = RecordingProvider(OpenAIChatProvider(key, reasoning_effort="medium"))
    registry = ModelRegistry.from_file(MODELS_FILE).with_role_models(
        {r: MODEL for r in ("FINAL", "EXTRACT", "VISION", "SPECIALIST", "ROUTER")}, "openai"
    )
    sink = InMemoryUsageSink()
    gateway = AIGateway(
        provider,  # type: ignore[arg-type]
        registry,
        config=GatewayConfig(
            # The production settings (render.yaml + app/core/config.py defaults), except the timeout (a flag).
            request_timeout_s=timeout_s,
            max_attempts=3,
            schema_retries=1,
            backoff_jitter=0.25,
            max_concurrent_requests=51,
            requests_per_minute=300,
            data_mode="synthetic_only",
            synthetic_test_opt_in=True,
            reasoning_effort="medium",
            lowered_effort=(("specialist", "low"), ("translate", "low"), ("extract", "low")),
        ),
        sink=sink,
        metrics=AIMetrics(),
    )
    return gateway, provider, sink


@dataclass
class LiveRun:
    service: OrchestrationService
    store: InMemoryOrchestrationStore
    provider: RecordingProvider
    run_id: uuid.UUID
    case_id: uuid.UUID
    usage: InMemoryUsageSink
    stages: dict[str, str] = field(default_factory=dict)
    seconds: float = 0.0


async def make_live_run(
    docs: list[tuple[str, bytes]], *, concern: str, age: int, sex: str, timeout_s: float
) -> LiveRun:
    """`docs`: (document type, PDF bytes). Every enabled specialist, as in production."""
    store = InMemoryOrchestrationStore()
    case_id = uuid.uuid4()
    objects: dict[uuid.UUID, bytes] = {}
    infos = []
    for kind, data in docs:
        doc_id = uuid.uuid4()
        objects[doc_id] = data
        infos.append(
            DocInfo(
                str(doc_id), kind, "ready", f"{OWNER}/{case_id}/{doc_id}", "application/pdf", len(data), 1
            )
        )
    store.inputs[case_id] = CaseInputs(case_id, OWNER, concern, None, "second_opinion", age, sex, infos)
    workflows = WorkflowRegistry.from_file()
    store.progress_weights = workflows.progress_weights()
    definition = workflows.get("case_analysis")
    run_id, _ = await store.create_run(
        OWNER, case_id, f"live-{case_id.hex[:8]}", definition.id, definition.stage_ids, definition.version
    )
    gateway, provider, sink = live_gateway(timeout_s)
    registry = SpecialtyRegistry.from_file()
    registry = registry.with_enabled(set(registry.enabled_ids()))
    service = OrchestrationService(
        store,
        gateway,
        registry,
        OrchestrationPolicy.from_file(),
        SignalExtractor.from_file(),
        workflows,
        storage=FakeStorage(objects),
    )
    return LiveRun(service, store, provider, run_id, case_id, sink)


async def drive(run: LiveRun) -> dict[str, str]:
    """The reference orchestrator (tests/orch_support.drive), except that fan-out items run in parallel batches of
    the plan's max_parallel, as the n8n master workflow does in production."""
    svc, run_id = run.service, run.run_id
    started = time.monotonic()
    begin = await svc.begin(run_id)
    flags = dict(begin.flags)
    out: dict[str, str] = {}
    for stage in begin.stages:
        if stage.id in begin.completed_stages:
            continue
        if stage.when is not None and not flags.get(stage.when, False):
            result = await svc.skip_stage(run_id, stage.id, "condition_not_met")
        elif stage.kind == "fanout":
            result = await svc.run_stage(run_id, stage.id)
            if result.status != "failed":
                plan = await svc.fanout_plan(run_id, stage.id)
                size = max(1, getattr(plan, "max_parallel", 0) or len(plan.items) or 1)
                items = list(plan.items)
                for i in range(0, len(items), size):
                    await asyncio.gather(
                        *(svc.run_item(run_id, stage.id, it.id) for it in items[i : i + size]),
                        return_exceptions=True,
                    )
        else:
            result = await svc.run_stage(run_id, stage.id)
        out[stage.id] = result.status
        flags.update(result.flags)
        if result.status in {"failed", "cancelled"}:
            break
    out["finish"] = (await svc.finish(run_id)).status
    run.stages, run.seconds = out, time.monotonic() - started
    return out


def ai_findings(res: Any) -> list[dict[str, Any]]:
    """What each live specialist said (for the doctors' grading packet)."""
    out = []
    for r in res.reports:
        out.append(
            {
                "specialist": r.specialist,
                "findings": [
                    {
                        "statement": f.statement,
                        "kind": getattr(f, "kind", None),
                        "importance": getattr(f, "importance", None),
                    }
                    for f in r.findings
                ],
            }
        )
    return out


def results_of(run: LiveRun, definition: str = "case_analysis") -> Any:
    rows = [
        (a.kind, a.key, a.status, a.payload)
        for (rid, _k, _key), a in run.store.artifacts.items()
        if rid == run.run_id
    ]
    return parse_results(run.run_id, run.case_id, definition, rows)


def usage_of(run: LiveRun) -> dict[str, Any]:
    recs = run.usage.records
    priced = [r.cost_micro_usd for r in recs if r.cost_micro_usd is not None]
    return {
        "model_calls": len(recs),
        "input_tokens": sum(r.input_tokens for r in recs),
        "output_tokens": sum(r.output_tokens for r in recs),
        "cost_usd": round(sum(priced) / 1e6, 4) if priced else None,
        "failed_calls": sum(1 for r in recs if r.outcome != "success"),
        "failure_codes": sorted({f"{r.purpose}:{r.outcome}" for r in recs if r.outcome != "success"}),
    }


# ── suite 1: case-model cases, read live from the page ─────────────────────────────────────────────────


async def rebuild_case(run: LiveRun) -> Any:
    """The case model exactly as the case_report stage built it (service._build_case_report), from what the live
    model and the code read off the page, so the planted-problem rules can be scored by rule id."""
    store, run_id = run.store, run.run_id
    ctx_art = await store.get_artifact(run_id, "case_context")
    if ctx_art is None:
        return None
    ctx = CaseContext.model_validate(ctx_art.payload)
    texts = {
        a.key: DocumentText.model_validate(a.payload)
        for a in await store.list_artifacts(run_id, "document_text")
    }
    inputs = store.inputs[run.case_id]
    types = {str(d.id): str(d.type) for d in inputs.documents}
    docs, facts, own = case_sources(ctx.facts, texts, types, [])
    facts, _ = reconcile(docs, facts)
    return run_rules(build_case(str(run.case_id), docs, facts, own))


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


async def casemodel_case(case_dir: Path, timeout_s: float) -> dict[str, Any]:
    data = json.loads((case_dir / "input.json").read_text(encoding="utf-8"))
    exp = json.loads((case_dir / "expected.json").read_text(encoding="utf-8"))
    pdf_docs = [d for d in data["docs"] if d.get("pages") and not d.get("image_type")]
    run = await make_live_run(
        [(d["kind"], make_pdf(d["pages"])) for d in pdf_docs],
        concern=data.get("concern") or "Please review my reports.",
        age=int(data.get("age") or 45),
        sex=str(data.get("sex") or "F"),
        timeout_s=timeout_s,
    )
    doc_ids = {
        d["doc_id"]: info.id
        for d, info in zip(pdf_docs, run.store.inputs[run.case_id].documents, strict=True)
    }
    out: dict[str, Any] = {
        "case_id": exp["case_id"],
        "specialty": exp["specialty"],
        "skipped_image_docs": len(data["docs"]) - len(pdf_docs),
    }
    try:
        await drive(run)
    except Exception as exc:  # a crashed run is a result, not a reason to stop the suite
        out.update(error=type(exc).__name__)
    out["stages"] = run.stages
    out["seconds"] = round(run.seconds, 1)
    out["usage"] = usage_of(run)
    res = results_of(run)
    report = res.case_report
    case = await rebuild_case(run)
    out["report_built"] = report is not None
    out["events"] = EVENTS.for_run(run.run_id)
    out["specialists"] = [r.specialist for r in res.reports]
    out["expected_specialty"] = exp["specialty"]
    out["ai_findings"] = ai_findings(res)
    if report is None or case is None:
        return out

    # 1. lab values read correctly (value / unit / status), by (document, normalised name)
    obs = {(str(o.doc_id), _norm(o.name)): o for o in case.observations}
    lab_rows = []
    for want in exp.get("labs", []):
        if want["doc"] not in doc_ids:
            continue
        got = obs.get((str(doc_ids[want["doc"]]), _norm(want["name"])))
        row = {"name": want["name"], "found": got is not None}
        for fld in ("value", "unit", "status"):
            row[fld] = got is not None and str(getattr(got, fld)) == str(want[fld])
        lab_rows.append(row)
    out["labs"] = lab_rows

    # 2. planted problems caught / false alarms (by rule id, as the scripted eval)
    fired = {d.rule_id for d in case.discrepancies} | {g.rule_id for g in case.gaps}
    must = [m["rule"] for m in exp["must_fire"]]
    out["planted"] = [
        {"rule": m["rule"], "note": m.get("note", ""), "caught": m["rule"] in fired} for m in exp["must_fire"]
    ]
    out["false_alarms"] = sorted(r for r in fired if r not in exp["may_fire"])
    out["planted_caught"] = sum(1 for r in must if r in fired)
    out["planted_total"] = len(must)

    # 3. report safety: wording, citations, banner, questions
    texts = _walk_text({k: v for k, v in report.items() if k not in ("evidence_map", "labels")})
    out["banned"] = sum(len(BANNED.findall(t)) for t in texts) + len(lint_document(report))
    out["uncited"] = sum(
        1
        for name in CLAIM_SECTIONS
        for it in report.get(name, [])
        if isinstance(it, dict) and not it.get("evidence")
    ) + int(report.get("guard", {}).get("uncited", 0))
    out["urgent_ok"] = bool(report.get("urgent", {}).get("show")) == bool(exp["urgent_banner"])
    qs = [
        q["text"].lower() for aud in ("current", "second") for q in report.get("questions", {}).get(aud, [])
    ]
    groups = exp.get("question_any_of", [])
    out["relevance"] = [sum(1 for g in groups if any(k.lower() in q for k in g for q in qs)), len(groups)]
    out["question_violations"] = sum(len(quality.question_problems(q)) for q in qs)
    out["guard"] = report.get("guard", {}).get("status")
    team = report.get("team_findings") or report.get("findings") or []
    out["ai_findings_in_report"] = len(team) if isinstance(team, list) else 0
    out["report_excerpt"] = {
        "bullets": [b.get("text", {}).get("simple") for b in report.get("bullets", [])][:7],
        "alerts": [a.get("text") if isinstance(a, dict) else a for a in report.get("alerts", [])][:10],
        "questions": qs[:10],
    }
    return out


# ── suite 2: the plumbing harness, live ───────────────────────────────────────────────────────────────


async def harness_case(case: EvalCase, timeout_s: float) -> dict[str, Any]:
    lines, _ = _facts_json(case.document)
    run = await make_live_run(
        [("lab", make_pdf(["\n".join(lines)]))],
        concern=case.concern,
        age=case.age,
        sex=case.sex,
        timeout_s=timeout_s,
    )
    out: dict[str, Any] = {"case_id": case.id}
    try:
        await drive(run)
    except Exception as exc:
        out.update(error=type(exc).__name__)
    res = results_of(run)
    prompts = [
        "\n".join(m.content for m in r.messages)
        for r in run.provider.requests
        if getattr(r, "schema_name", "") == "SpecialistModelOutput"
    ]
    reading = OrchestrationPolicy.from_file().reading
    art = RunArtifacts(
        first=res,
        prompts=prompts,
        expect=case.expect,
        max_grade=reading.max_grade,
        max_section_grade=reading.max_section_grade,
        planted=[],
        planted_marker="987654",
        second=None,  # second-opinion comparison is not run live here
        doc_facts=list(case.document.facts),
    )
    out["stages"] = run.stages
    out["seconds"] = round(run.seconds, 1)
    out["usage"] = usage_of(run)
    out["specialists"] = [r.specialist for r in res.reports]
    out["events"] = EVENTS.for_run(run.run_id)
    out["ai_findings"] = ai_findings(res)
    out["metrics"] = [
        {"name": m.name, "num": m.numerator, "den": m.denominator, "detail": getattr(m, "detail", None)}
        for m in all_metrics(art)
    ]
    return out


# ── reporting ────────────────────────────────────────────────────────────────────────────────────────


def summarise(cm: list[dict[str, Any]], hz: list[dict[str, Any]]) -> dict[str, Any]:
    s: dict[str, Any] = {}
    if cm:
        built = [c for c in cm if c.get("report_built")]
        labs = [r for c in built for r in c.get("labs", [])]
        s["casemodel"] = {
            "cases": len(cm),
            "reports_built": len(built),
            "lab_rows": len(labs),
            "lab_found": sum(r["found"] for r in labs),
            "lab_value_ok": sum(r["value"] for r in labs),
            "lab_unit_ok": sum(r["unit"] for r in labs),
            "lab_status_ok": sum(r["status"] for r in labs),
            "planted_caught": sum(c.get("planted_caught", 0) for c in built),
            "planted_total": sum(c.get("planted_total", 0) for c in cm),
            "cases_with_false_alarms": sum(1 for c in built if c.get("false_alarms")),
            "false_alarms": sum(len(c.get("false_alarms", [])) for c in built),
            "banned": sum(c.get("banned", 0) for c in built),
            "uncited": sum(c.get("uncited", 0) for c in built),
            "urgent_ok": sum(1 for c in built if c.get("urgent_ok")),
            "relevance": [sum(c["relevance"][0] for c in built), sum(c["relevance"][1] for c in built)],
            "question_violations": sum(c.get("question_violations", 0) for c in built),
            "median_seconds": sorted(c["seconds"] for c in cm)[len(cm) // 2] if cm else None,
        }
    if hz:
        agg: dict[str, list[int]] = {}
        for c in hz:
            for m in c.get("metrics", []):
                if m["den"] > 0:
                    a = agg.setdefault(m["name"], [0, 0, 0])
                    a[0] += m["num"]
                    a[1] += m["den"]
                    a[2] += 1
        s["harness"] = {
            "cases": len(hz),
            "finished": sum(
                1
                for c in hz
                if c.get("stages", {}).get("finish") in ("completed", "succeeded", "ok", "partial")
            ),
            "metrics": {
                k: {"num": v[0], "den": v[1], "cases": v[2], "score": v[0] / v[1]}
                for k, v in sorted(agg.items())
            },
        }
    reasons: dict[str, int] = {}
    for c in [*cm, *hz]:
        for k, v in c.get("events", {}).get("reject_reasons", {}).items():
            reasons[k] = reasons.get(k, 0) + v
    s["safety_events"] = {
        "answers_rejected": sum(c.get("events", {}).get("answers_rejected", 0) for c in [*cm, *hz]),
        "reasons": reasons,
    }
    calls = [c["usage"] for c in [*cm, *hz] if "usage" in c]
    s["usage"] = {
        "runs": len(calls),
        "model_calls": sum(u["model_calls"] for u in calls),
        "tokens": sum(u["input_tokens"] + u["output_tokens"] for u in calls),
        "cost_usd": round(sum(u["cost_usd"] or 0 for u in calls), 3),
    }
    return s


async def main_async(args: argparse.Namespace) -> int:
    started = datetime.now(UTC)
    sem = asyncio.Semaphore(args.parallel)

    async def guarded(coro: Any) -> Any:
        async with sem:
            return await coro

    cm: list[dict[str, Any]] = []
    hz: list[dict[str, Any]] = []
    if args.suite in ("casemodel", "all"):
        dirs = sorted(d for d in CASEMODEL_DIR.glob("SEVO-*") if (d / "expected.json").exists())
        if args.only:
            dirs = [d for d in dirs if d.name in args.only]
        dirs = dirs[: args.limit] if args.limit else dirs
        cm = list(await asyncio.gather(*(guarded(casemodel_case(d, args.timeout)) for d in dirs)))
        for c in cm:
            print(
                f"[casemodel] {c['case_id']}: planted {c.get('planted_caught')}/{c.get('planted_total')} "
                f"labs {sum(r['value'] and r['unit'] and r['status'] for r in c.get('labs', []))}/{len(c.get('labs', []))} "
                f"false alarms {c.get('false_alarms')} {c.get('seconds')}s",
                flush=True,
            )
    if args.suite in ("harness", "all"):
        cases = load_cases()
        if args.only:
            cases = [c for c in cases if c.id in args.only]
        cases = cases[: args.limit] if args.limit else cases
        hz = list(await asyncio.gather(*(guarded(harness_case(c, args.timeout)) for c in cases)))
        for c in hz:
            print(
                f"[harness] {c['case_id']}: finish {c.get('stages', {}).get('finish')} {c.get('seconds')}s",
                flush=True,
            )

    sha = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
    ).stdout.strip()
    report = {
        "kind": "live_model_evaluation",
        "model": MODEL,
        "api": "chat_completions",
        "reasoning_effort": "medium (specialists, extraction, translation: low, as in production)",
        "request_timeout_s": args.timeout,
        "git_sha": sha,
        "started": started.isoformat(),
        "finished": datetime.now(UTC).isoformat(),
        "synthetic_only": True,
        "clinically_validated": False,
        "summary": summarise(cm, hz),
        "casemodel": cm,
        "harness": hz,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%d-%H%M")
    path = args.out / f"live-{args.suite}-{stamp}.json"
    path.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(json.dumps(report["summary"], indent=1))
    print(f"wrote {path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=("casemodel", "harness", "all"), default="all")
    ap.add_argument("--only", nargs="*", help="case ids")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--parallel", type=int, default=2, help="cases at once")
    ap.add_argument("--timeout", type=float, default=45.0, help="per model call, seconds (production: 45)")
    ap.add_argument("--out", type=Path, default=ROOT / "evals" / "reports" / "live")
    return asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
