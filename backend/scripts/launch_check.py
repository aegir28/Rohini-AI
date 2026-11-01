"""Launch check: run SYNTHETIC cases through the real deployed pipeline with Luna and report what it did.

    cd backend && PYTHONPATH=. uv run python scripts/launch_check.py [--cases 6] [--timeout 600] [--json out.json]

It talks to a running backend over HTTP exactly as the app does (create a case, upload synthetic PDFs, start the analysis,
wait, read the case report), then scores each report against the gold case's expected answers with the same scorer the
release gate uses. It prints:

  * accuracy       correct shown facts / all shown facts            (gate: >= 98 %)
  * completeness   present facts found / all present facts          (gate: >= 95 %)
  * hallucinations facts shown that the documents do not contain    (gate: none)
  * average seconds per report (start of analysis to finished)
  * the REAL cost per report in rupees, from the usage ledger the backend itself keeps
    (needs ROHINI_TEST_ADMIN_JWT; without it the cost is reported as "not measured", never guessed)

Environment (names only; values are never printed):
    ROHINI_API_BASE_URL     e.g. https://<backend>/api/v1
    ROHINI_TEST_USER_JWT    a normal test user's access token (the cases are created under this user)
    ROHINI_TEST_ADMIN_JWT   optional: an administrator's token, only used to read per-run cost
    ADVISORAI_AI_INR_PER_USD  optional: the exchange rate (default 95, the backend's own default); the rate used is printed

The data is the synthetic gold set only (evals/gold/cases). The scores measure the pipeline on synthetic documents; they
are NOT medical accuracy. Each case uses one report (credit) of the test user.
"""

import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.casemodel.goldscore import score_case, summarize  # noqa: E402
from tests.docs_support import make_pdf  # noqa: E402

GOLD = BACKEND.parent / "evals" / "gold" / "cases"
MIN_ACCURACY = 0.98
MIN_COMPLETENESS = 0.95
DOC_TYPES = {
    "lab": "lab",
    "prescription": "prescription",
    "imaging_report": "imaging",
    "note": "consult",
    "discharge": "discharge",
}


def micro_usd_to_inr(micro_usd: int, inr_per_usd: float) -> float:
    return micro_usd / 1_000_000 * inr_per_usd


def average(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def run_cost_micro(rows: list[dict[str, Any]], run_ids: list[str]) -> dict[str, int]:
    """Cost (micro-USD) per run id found in the admin cost list; a run missing from it is simply absent."""
    wanted = set(run_ids)
    return {str(r["run_id"]): int(r["cost_micro_usd"]) for r in rows if str(r.get("run_id")) in wanted}


def gold_cases(limit: int) -> list[Path]:
    return [
        d for d in sorted(GOLD.iterdir()) if (d / "input.json").exists() and (d / "expected.json").exists()
    ][:limit]


class Runner:
    def __init__(self, base: str, jwt: str, timeout: float) -> None:
        self.http = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {jwt}"}, timeout=60.0)
        self.timeout = timeout

    def one(self, folder: Path) -> dict[str, Any]:
        data = json.loads((folder / "input.json").read_text(encoding="utf-8"))
        expected = json.loads((folder / "expected.json").read_text(encoding="utf-8"))
        created = self.http.post(
            "/cases",
            json={
                "intent": "Understanding my treatment",
                "concern": (data.get("own_text") or "Please explain my reports.")[:500],
                "proposed_treatment": "Not sure yet",
                "age_years": 40,
                "sex": "M",
            },
        )
        created.raise_for_status()
        case_id = created.json()["id"]
        for doc in data["docs"]:
            pdf = make_pdf(list(doc["pages"]))
            up = self.http.post(
                f"/cases/{case_id}/documents/upload-url",
                json={
                    "name": f"{doc['doc_id']}.pdf",
                    "type": DOC_TYPES.get(doc["kind"], "other"),
                    "mime_type": "application/pdf",
                    "size_bytes": len(pdf),
                },
            )
            up.raise_for_status()
            put = httpx.put(
                up.json()["upload_url"],
                content=pdf,
                headers={"Content-Type": "application/pdf"},
                timeout=60.0,
            )
            put.raise_for_status()
            self.http.post(
                f"/cases/{case_id}/documents/{up.json()['document_id']}/complete"
            ).raise_for_status()
        started_at = time.perf_counter()
        start = self.http.post(
            f"/cases/{case_id}/analysis", headers={"Idempotency-Key": f"launch-{uuid.uuid4().hex}"}
        )
        start.raise_for_status()
        run_id = start.json()["run_id"]
        status = "running"
        while time.perf_counter() - started_at < self.timeout:
            status = self.http.get(f"/analysis/{run_id}").json().get("status", "running")
            if status != "running":
                break
            time.sleep(4)
        seconds = time.perf_counter() - started_at
        report: dict[str, Any] | None = None
        if status in {"complete", "partial"}:
            got = self.http.get(f"/analysis/{run_id}/case-report")
            report = got.json() if got.status_code == 200 else None
        score = score_case(expected, report) if report else None
        return {
            "case": folder.name,
            "run_id": run_id,
            "status": status,
            "seconds": round(seconds, 1),
            "score": score,
        }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=int, default=6)
    ap.add_argument("--timeout", type=float, default=600.0)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args(argv)
    base = os.environ.get("ROHINI_API_BASE_URL", "").rstrip("/")
    jwt = os.environ.get("ROHINI_TEST_USER_JWT", "")
    admin = os.environ.get("ROHINI_TEST_ADMIN_JWT", "")
    missing = [n for n, v in (("ROHINI_API_BASE_URL", base), ("ROHINI_TEST_USER_JWT", jwt)) if not v]
    if missing:
        print("FAIL  environment variables not set: " + ", ".join(missing))
        return 2
    rate = float(os.environ.get("ADVISORAI_AI_INR_PER_USD", "95"))

    runner = Runner(base, jwt, args.timeout)
    results = []
    for folder in gold_cases(args.cases):
        try:
            results.append(runner.one(folder))
            r = results[-1]
            print(f"  {r['case']}: {r['status']} in {r['seconds']} s")
        except httpx.HTTPError as exc:
            print(f"  {folder.name}: FAILED ({type(exc).__name__})")
            results.append(
                {"case": folder.name, "run_id": None, "status": "error", "seconds": 0.0, "score": None}
            )

    finished = [r for r in results if r["score"] is not None]
    summary = summarize([r["score"] for r in finished]) if finished else None
    accuracy = summary["overall"]["accuracy"] if summary else None
    coverage = summary["overall"].get("completeness") if summary else None
    halluc = len(summary["hallucinations"]) if summary else None
    avg_seconds = average([r["seconds"] for r in finished])

    cost_inr: float | None = None
    if admin and finished:
        rows = httpx.get(
            f"{base}/admin/costs/runs",
            params={"limit": 200},
            headers={"Authorization": f"Bearer {admin}"},
            timeout=60.0,
        )
        if rows.status_code == 200:
            per_run = run_cost_micro(rows.json(), [r["run_id"] for r in finished])
            if per_run:
                cost_inr = micro_usd_to_inr(sum(per_run.values()), rate) / len(per_run)

    def fmt(v: float | None, pct: bool = False, unit: str = "") -> str:
        if v is None:
            return "not measured"
        return f"{v * 100:.1f} %" if pct else f"{v:.2f}{unit}"

    print()
    print(f"Cases run: {len(results)}   finished with a report: {len(finished)}")
    print(f"Accuracy      : {fmt(accuracy, pct=True)}   (gate {MIN_ACCURACY * 100:.0f} %)")
    print(f"Completeness  : {fmt(coverage, pct=True)}   (gate {MIN_COMPLETENESS * 100:.0f} %)")
    print(f"Hallucinations: {halluc if halluc is not None else 'not measured'}   (gate 0)")
    print(f"Avg time/report: {fmt(avg_seconds, unit=' s')}")
    print(
        f"Real cost/report: {('Rs ' + format(cost_inr, '.2f')) if cost_inr is not None else 'not measured (set ROHINI_TEST_ADMIN_JWT)'}   (rate used: Rs {rate:g} per USD)"
    )
    print("Synthetic documents only: these are pipeline scores, not medical accuracy.")
    ok = (
        bool(finished)
        and len(finished) == len(results)
        and accuracy is not None
        and accuracy >= MIN_ACCURACY
        and coverage is not None
        and coverage >= MIN_COMPLETENESS
        and not halluc
    )
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    if args.json:
        args.json.write_text(
            json.dumps(
                {
                    "cases": len(results),
                    "finished": len(finished),
                    "accuracy": accuracy,
                    "completeness": coverage,
                    "hallucinations": halluc,
                    "avg_seconds": avg_seconds,
                    "cost_inr_per_report": cost_inr,
                    "inr_per_usd": rate,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
