"""Pack-test runner skeleton.

For every skill pack JSON in v2/shared/skillpacks run its tests (relevant, irrelevant, unclear, trap) through a `screen`
callable and record pass/fail per kind. A pack is 'tested' only if all four kinds pass (06-pass-fail-rule.md).

  screen(pack: dict, facts: list) -> "concern" | "no_signal" | "cannot_tell"   (or {"outcome": ...})

Each test is {"facts": [...], "expected": "concern|no_signal|cannot_tell"} (charter schema). If `expected` is absent the
per-kind default is used and the test is marked `expected_defaulted` (relevant->concern, irrelevant->no_signal,
unclear->cannot_tell, trap->no_signal).
Clinical content of packs is AI-written and UNREVIEWED; passing these tests does not make a pack clinically valid.
Usage:  python packtests.py [--packs DIR] [--out FILE] [--screen module:callable] [--enabled-config FILE]
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
DEFAULT_PACKS = HERE.parent / "shared" / "skillpacks"
KINDS = ("relevant", "irrelevant", "unclear", "trap")
OUTCOMES = ("concern", "no_signal", "cannot_tell")
DEFAULT_EXPECTED = {"relevant": "concern", "irrelevant": "no_signal", "unclear": "cannot_tell", "trap": "no_signal"}


def _outcome(x):
    if isinstance(x, dict):
        x = x.get("outcome")
    return x if x in OUTCOMES else None


def run_pack_tests(pack: dict, screen: Callable) -> dict:
    tests = pack.get("tests") or {}
    kinds = {}
    for kind in KINDS:
        items = tests.get(kind) or []
        failed, errors = [], 0
        passed = 0
        for i, t in enumerate(items):
            expected = t.get("expected") if isinstance(t, dict) else None
            defaulted = expected is None
            expected = expected or DEFAULT_EXPECTED[kind]
            facts = t.get("facts", []) if isinstance(t, dict) else []
            try:
                got = _outcome(screen(pack, facts))
                err = None if got else "invalid_outcome"
            except Exception as e:  # noqa: BLE001 - recorded by class only
                got, err = None, type(e).__name__
                errors += 1
            if got == expected and not err:
                passed += 1
            else:
                failed.append({"index": i, "expected": expected, "got": got, "error": err, "expected_defaulted": defaulted})
        kinds[kind] = {"n": len(items), "passed": passed, "failed": failed, "errors": errors,
                       "pass": len(items) > 0 and passed == len(items)}
    return {"domain_id": pack.get("domain_id"), "name": pack.get("name"), "version": pack.get("version"),
            "status": pack.get("status"), "kinds": kinds, "tested": all(k["pass"] for k in kinds.values())}


def load_packs(pack_dir: Path):
    packs, problems = [], []
    if not Path(pack_dir).exists():
        return packs, problems
    for p in sorted(Path(pack_dir).glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(d, dict) or not d.get("domain_id"):
                raise ValueError("no domain_id")
            packs.append(d)
        except Exception as e:  # noqa: BLE001
            problems.append({"file": p.name, "error": type(e).__name__})
    return packs, problems


def run_all(pack_dir, screen: Callable, out_path=None, screen_is_mock=False) -> dict:
    packs, problems = load_packs(pack_dir)
    results = {p["domain_id"]: run_pack_tests(p, screen) for p in packs}
    res = {"generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "label": "MOCK PLUMBING PROOF, NOT PACK TEST RESULTS" if screen_is_mock else "pack test results (unreviewed pack content)",
           "screen_is_mock": screen_is_mock,
           "note": "Pack clinical content is AI-written and UNREVIEWED. 'tested' means the four test kinds pass, nothing more."
                   + (" Screen was a mock: plumbing only." if screen_is_mock else ""),
           "packs": results, "load_problems": problems,
           "summary": {"written": len(packs), "tested": sum(1 for r in results.values() if r["tested"]),
                       "by_kind_pass": {k: sum(1 for r in results.values() if r["kinds"][k]["pass"]) for k in KINDS}}}
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return res


def coverage(pack_dir, results: dict | None, enabled_packs=None) -> dict:
    """written / tested / enabled counts for the dashboard. enabled is None when unknown (not measured).
    enabled_untested lists packs that are enabled without having passed all four kinds: a policy violation."""
    packs, _ = load_packs(pack_dir)
    written = [p["domain_id"] for p in packs]
    tested = [d for d, r in ((results or {}).get("packs") or {}).items() if r.get("tested") and d in written]
    enabled = None if enabled_packs is None else list(enabled_packs)
    return {"written": len(written), "tested": len(tested), "tested_known": results is not None,
            "enabled": None if enabled is None else len(enabled),
            "enabled_untested": [] if enabled is None else sorted(set(enabled) - set(tested)),
            "written_ids": written, "tested_ids": tested, "screen_is_mock": bool((results or {}).get("screen_is_mock"))}


def keyword_screen(pack: dict, facts: list) -> str:
    """Mock screen for plumbing: 'concern' if a warning sign phrase appears, 'cannot_tell' on empty/'unclear' input, else 'no_signal'."""
    text = " ".join(f if isinstance(f, str) else json.dumps(f, ensure_ascii=False) for f in facts).lower()
    if not text.strip() or "unclear" in text or "illegible" in text:
        return "cannot_tell"
    if any(str(w).lower() in text for w in pack.get("warning_signs") or []):
        return "concern"
    return "no_signal"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--packs", default=str(DEFAULT_PACKS))
    ap.add_argument("--out", default=str(HERE / "out" / "pack_results.json"))
    ap.add_argument("--screen", default=None, help="module:callable (the backend's screen); default = mock keyword screen")
    ap.add_argument("--gateway", choices=["mock", "openai"], default="mock",
                    help="gateway behind a backend screen. openai needs --paid, env ROHINI_ALLOW_PAID=1 and --budget-usd (budget guard)")
    ap.add_argument("--paid", action="store_true")
    ap.add_argument("--budget-usd", type=float, default=None)
    a = ap.parse_args(argv)
    if a.gateway == "openai":
        import os
        if not (a.paid and os.environ.get("ROHINI_ALLOW_PAID") == "1" and a.budget_usd is not None and a.screen):
            print("REFUSED: --gateway openai needs --screen, --paid, env ROHINI_ALLOW_PAID=1 and --budget-usd", file=sys.stderr)
            return 2
    if a.screen:
        mod, fn = a.screen.split(":")
        m = importlib.import_module(mod)
        screen = getattr(m, fn)
        if a.gateway == "openai":
            from rohini.budget import BudgetGuard
            from rohini.gateway import OpenAIGateway
            m.set_gateway(OpenAIGateway(BudgetGuard(run_budget_usd=a.budget_usd)))
        mock = a.gateway == "mock"
    else:
        screen, mock = keyword_screen, True
    res = run_all(a.packs, screen, a.out, screen_is_mock=mock)
    s = res["summary"]
    print(f"packs written={s['written']} tested={s['tested']} by_kind={s['by_kind_pass']}"
          + (" [MOCK screen/gateway: plumbing only, NOT tested packs]" if mock else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
