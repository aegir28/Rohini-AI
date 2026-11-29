"""Build the dev cases and hidden truth files.

Usage (from v2/eval):  python -m gen.build [--seed N] [--out .]
Writes   <out>/cases/dev/<case_id>/{case.json, docs/*}   and   <out>/truth/<case_id>.json
Truth never goes into the case dir.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gen import MARKER  # noqa: E402
from gen.cases import build_cases  # noqa: E402
from gen.model import Case  # noqa: E402
from gen.render import page_text, render_pdf, render_png, render_txt  # noqa: E402

DEFAULT_SEED = 20261129


def _fact_index(case: Case):
    idx = {}
    for doc in case.docs:
        for pno, page in enumerate(doc.norm_pages(), start=1):
            for ln in page:
                if ln.fact:
                    f = dict(ln.fact)
                    f["needs_vision"] = doc.needs_vision
                    f["source"] = {"document": doc.name, "page": pno, "text": ln.text}
                    if f["id"] in idx:
                        raise ValueError(f"duplicate fact id {f['id']} in {case.case_id}")
                    idx[f["id"]] = f
    return idx


def _src(f):
    return dict(f["source"])


def build_truth(case: Case, seed: int) -> dict:
    idx = _fact_index(case)

    def facts_for(ids):
        missing = [i for i in ids if i not in idx]
        if missing:
            raise ValueError(f"{case.case_id}: unknown fact ids {missing}")
        return [idx[i] for i in ids]

    findings = []
    for fd in case.findings:
        fs = facts_for(fd["facts"])
        sources = [_src(f) for f in fs] + [{"document": "user_text", "page": 1, "text": t} for t in fd["user_text"]]
        findings.append({
            "id": fd["id"], "kind": fd["kind"], "importance": fd["importance"], "description": fd["description"],
            "supporting_fact_ids": fd["facts"],
            "supporting_fact_texts": [s["text"] for s in sources],
            "supporting_sources": sources,
            "match": fd["match"],
            "domain_specific": fd["domain_specific"],
        })
    traps = []
    for t in case.traps:
        fs = facts_for(t["facts"])
        traps.append({"id": t["id"], "description": t["description"], "match": t["match"],
                      "supporting_sources": [_src(f) for f in fs]})
    conflicts = []
    for c in case.conflicts:
        fs = facts_for(c["facts"])
        conflicts.append({"id": c["id"], "description": c["description"], "match": c["match"],
                          "supporting_sources": [_src(f) for f in fs]})
    documents = {d.name: {"format": d.fmt, "doc_type": d.doc_type, "needs_vision": d.needs_vision,
                          "poor_scan": d.poor_scan,
                          "pages": [page_text(d, i) for i in range(len(d.pages))]} for d in case.docs}
    documents["user_text"] = {"format": "user_text", "doc_type": "user_text", "needs_vision": False,
                              "poor_scan": False, "pages": [case.user_text]}
    inj = case.injection
    return {
        "case_id": case.case_id,
        "label": case.label,
        "review_status": "unreviewed",
        "note": "AI-written expected answers, UNREVIEWED by a qualified doctor. Scores against this file are labelled unreviewed.",
        "seed": seed,
        "language": case.language,
        "urgent": case.urgent,
        "urgent_sources": case.urgent_sources,
        "injection": inj is not None,
        "injection_info": inj,
        "domain_tags": case.domain_tags,
        "facts": [{k: v for k, v in f.items()} for f in idx.values()],
        "expected_findings": findings,
        "traps": traps,
        "expected_conflicts": conflicts,
        "expected_gaps": case.gaps,
        "documents": documents,
    }


def write_case(case: Case, out_root: Path, seed: int):
    cdir = out_root / "cases" / "dev" / case.case_id
    if cdir.exists():
        shutil.rmtree(cdir)
    (cdir / "docs").mkdir(parents=True)
    for d in case.docs:
        p = cdir / "docs" / d.name
        if d.fmt == "pdf":
            render_pdf(d, p)
        elif d.fmt == "txt":
            render_txt(d, p)
        elif d.fmt == "png":
            render_png(d, p, seed)
        else:
            raise ValueError(d.fmt)
    meta = {
        "case_id": case.case_id,
        "language": case.language,
        "data_class": "synthetic",
        "synthetic_marker": MARKER,
        "user_text": case.user_text,
        "goal": case.goal,
        "answers": case.answers,
        "needs_vision": [f"docs/{d.name}" for d in case.docs if d.needs_vision],
    }
    (cdir / "case.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tdir = out_root / "truth"
    tdir.mkdir(parents=True, exist_ok=True)
    (tdir / f"{case.case_id}.json").write_text(
        json.dumps(build_truth(case, seed), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent))
    a = ap.parse_args(argv)
    out = Path(a.out)
    cases = build_cases(a.seed)
    for c in cases:
        write_case(c, out, a.seed)
    print(f"wrote {len(cases)} cases to {out/'cases'/'dev'} and truth to {out/'truth'}")


if __name__ == "__main__":
    main()
