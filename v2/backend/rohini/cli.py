"""CLI per the charter:
python -m rohini.cli run --case <case_dir> --config <config.json|name> --gateway mock|openai --out <out_dir>
Outputs: result.json, facts.json, ledger.json, traces.json, status.json (+ early.json). Exit 0 even when the
review is 'incomplete' or refused (that is a result); non-zero only for crashes / bad invocation."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .budget import BudgetGuard, PaidCallsNotAllowed, paid_allowed
from .controller import CaseInput, Controller, RunOutput
from .gateway import MockGateway, OpenAIGateway
from .readers import RawDoc
from .settings import load_config
from .store import SQLiteStore

DOC_EXTS = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".txt": "text/plain"}


def load_case_dir(case_dir: str | Path) -> CaseInput:
    d = Path(case_dir)
    meta = json.loads((d / "case.json").read_text(encoding="utf-8"))
    docs = []
    docs_dir = d / "docs"
    if docs_dir.is_dir():
        for p in sorted(docs_dir.iterdir()):
            if p.is_file() and not p.name.startswith("."):
                docs.append(RawDoc(p.name, p.read_bytes(), DOC_EXTS.get(p.suffix.lower(), "")))
    return CaseInput(case_id=str(meta.get("case_id") or d.name), language=meta.get("language", "en"),
                     user_text=meta.get("user_text", ""), goal=meta.get("goal", ""),
                     data_class=str(meta.get("data_class", "")), answers=list(meta.get("answers") or []), docs=docs)


def write_outputs(out: RunOutput, out_dir: str | Path) -> None:
    o = Path(out_dir)
    o.mkdir(parents=True, exist_ok=True)

    def dump(name: str, obj) -> None:
        (o / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")

    # Add the original file name next to the opaque document id (for evaluators and debugging; no patient text).
    names = {}
    if out.record is not None:
        names = {d.id: d.name for d in out.record.live("documents")}

    def add_names(items):
        for it in items or []:
            src = it.get("source") if isinstance(it.get("source"), dict) else it
            if isinstance(src, dict) and src.get("document_id") in names:
                src["document_name"] = names[src["document_id"]]

    add_names(out.facts)
    if isinstance(out.result, dict):
        add_names(out.result.get("sources"))
    dump("result.json", out.result if out.result is not None else (out.error or {"completeness": "incomplete"}))
    dump("facts.json", out.facts)
    dump("ledger.json", out.ledger or {"concerns": [], "entries": [], "complete": True, "problems": []})
    dump("traces.json", out.traces)
    dump("status.json", out.status)
    if out.early is not None:
        dump("early.json", out.early)


def build_gateway(kind: str, cfg):
    if kind == "mock":
        return MockGateway()
    if kind == "openai":
        if not paid_allowed():
            raise PaidCallsNotAllowed("ROHINI_ALLOW_PAID=1 is required with --gateway openai")
        return OpenAIGateway(BudgetGuard(run_budget_usd=cfg.budget_usd))
    raise ValueError(f"unknown gateway {kind}")


async def run_case(case_dir: str, config: str, gateway: str, out_dir: str, *, store_path: str | None = None,
                   packs_dir: str | None = None) -> RunOutput:
    cfg = load_config(config)
    gw = build_gateway(gateway, cfg)
    ctl = Controller(gw, cfg, SQLiteStore(store_path or ":memory:"), packs_dir=packs_dir)
    out = await ctl.run(load_case_dir(case_dir))
    write_outputs(out, out_dir)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rohini.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the pipeline on a case directory")
    r.add_argument("--case", required=True)
    r.add_argument("--config", required=True, help="config JSON path or name (baseline_A, B_full, C_all51, ablate_<part>)")
    r.add_argument("--gateway", choices=["mock", "openai"], default="mock")
    r.add_argument("--out", required=True)
    r.add_argument("--store", default=None, help="optional SQLite checkpoint file (default: in memory)")
    r.add_argument("--packs", default=None, help="skill pack directory (default v2/shared/skillpacks)")
    v = sub.add_parser("validate-packs", help="validate skill pack JSON files")
    v.add_argument("--dir", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "validate-packs":
        from .skillpacks import validate_dir
        rep = validate_dir(args.dir)
        print(json.dumps(rep, indent=2))
        return 0 if not rep["errors"] and not rep["duplicates"] else 1
    try:
        out = asyncio.run(run_case(args.case, args.config, args.gateway, args.out, store_path=args.store,
                                   packs_dir=args.packs))
    except PaidCallsNotAllowed as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    print(f"state={out.state} mock={out.mock} out={args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
