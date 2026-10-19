"""What the review team found, placed in the report only when it is verified against the ledger.

The specialists and the Interim Doctor work after the case-model report is built. Their findings are checked here:

* a finding is VERIFIED when it cites ledger facts (`fact_refs`) and every cited fact is a verified ledger entry; it is
  also required to cite at least one. A finding that cites nothing, or something unverified, is not shown: it is counted
  and logged for the administrator.
* a verified finding of high importance that adds something the simple view does not already say goes into the simple view
  (at most three); every other verified finding goes into "Show how Agent Jenny checked this". Nothing verified is left out.
* a finding that relies on reference knowledge (a knowledge pack or a guideline) must name its source; one that does not is
  dropped and logged (the pack citations are checked in `packs.py`).

Pure code over plain dicts (the stored specialist artifacts)."""

from typing import Any

from app.casemodel.ledger import Ledger
from app.casemodel.quality import Fix, near_duplicate

MAX_DEFAULT = 3


def _say(text: str) -> dict[str, Any]:
    return {"en": text, "simple": text, "hi": text, "hinglish": text, "translated": False}


def _ids_for(refs: list[str], led: Ledger) -> list[str] | None:
    """The ledger entity ids behind the cited facts, or None when any cited fact is not verified (or unknown)."""
    by_fact = led.by_fact_id()
    out: list[str] = []
    for ref in refs:
        entry = by_fact.get(ref) or led.get(ref)
        if entry is None or entry.status != "verified":
            return None
        out.append(entry.id)
    return out


def merge(report: dict[str, Any], led: Ledger, specialists: list[dict[str, Any]]) -> list[Fix]:
    """Adds `team_findings` ({default, details}) to the report and returns the admin log entries."""
    fixes: list[Fix] = []
    said = [ln["text"].get("en", "") for ln in report.get("in_short") or []] + [
        i["text"].get("en", "") for i in report.get("symptoms") or []
    ]
    default: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    unverified = 0
    for sp in specialists:
        rep = sp.get("report") if "report" in sp else sp
        if not isinstance(rep, dict) or rep.get("status") not in ("complete", None):
            continue
        who = str(rep.get("name") or rep.get("specialist") or sp.get("agent_id") or "specialist")
        for f in [*(rep.get("findings") or []), *(rep.get("considerations") or [])]:
            statement = str(f.get("statement", "")).strip()
            refs = [str(r) for r in f.get("fact_refs") or []]
            ids = _ids_for(refs, led) if refs else None
            if not statement or ids is None:
                unverified += 1
                continue
            item = {
                "text": _say(statement),
                "specialist": who,
                "importance": f.get("importance", "medium"),
                "evidence": ids,
                "badge": None,
            }
            novel = not any(near_duplicate(statement, s, 0.6) for s in said)
            if f.get("importance") == "high" and novel and len(default) < MAX_DEFAULT:
                default.append(item)
                said.append(statement)
            else:
                details.append(item)
    if default or details:
        report["team_findings"] = {"default": default, "details": details}
    if unverified:
        fixes.append(
            Fix(
                "specialist_finding_unverified",
                "team",
                f"{unverified} finding(s) not shown: not verified against the ledger",
            )
        )
    fixes.append(
        Fix("team_findings", "team", f"{len(default)} in the simple view, {len(details)} in the details")
    )
    return fixes


def claims_without_ledger_ids(items: list[dict[str, Any]], led: Ledger) -> tuple[list[dict[str, Any]], int]:
    """The Interim Doctor's claims (each with `fact_refs`): the ones that cite no verified ledger fact are dropped."""
    kept = [
        i for i in items if i.get("fact_refs") and _ids_for([str(r) for r in i["fact_refs"]], led) is not None
    ]
    return kept, len(items) - len(kept)
