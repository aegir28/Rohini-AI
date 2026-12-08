"""What the review team found, placed in the report only when it is verified against the ledger.

The specialists and the Interim Doctor work after the case-model report is built. Their findings are checked here:

* a finding is VERIFIED when it cites ledger facts (`fact_refs`) and every cited fact is a verified ledger entry; it is
  also required to cite at least one. A finding that cites nothing, or something unverified, is not shown: it is counted
  and logged for the administrator.
* a verified finding of high importance that adds something the simple view does not already say goes into the simple view
  (at most three); every other verified finding goes into "Show how Rohini AI checked this". Nothing verified is left out.
* a finding that relies on reference knowledge (a knowledge pack or a guideline) must name its source; one that does not is
  dropped and logged (the pack citations are checked in `packs.py`).

Pure code over plain dicts (the stored specialist artifacts)."""

import re
from typing import Any

from app.casemodel.ledger import Ledger
from app.casemodel.quality import Fix, near_duplicate

MAX_DEFAULT = 3
MAX_CONDITIONS = (
    3  # the simple view's limit (brief.MAX_CONDITIONS); more must-not-miss items may push past it
)
_CONF = {"high": 3, "medium": 2, "low": 1}
# where each triage list goes in the report (specialist_base_v5)
TRIAGE_SECTIONS = {
    "must_rule_out": "conditions",
    "suggested_tests": "tests_to_discuss",
    "med_risks": "medicine_safety",
}
_TEMPLATE = re.compile(
    r"\b(ask (a|your|the) doctor( urgently)?( whether| if)?|needs? to be ruled out( urgently)?|is needed|are needed|"
    r"should be (checked|considered)|whether|possible|possibility of|consider)\b",
    re.I,
)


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


def _core(text: str) -> str:
    """What a line is about, without the question template and the reason ("because ...")."""
    head = re.split(r"\bbecause\b|,\s*as\b", text, maxsplit=1, flags=re.I)[0]
    return _TEMPLATE.sub(" ", head)


def _medical(text: str) -> set[str]:
    """The medical names in brackets ("a heart attack (acute coronary syndrome)")."""
    return {m.strip().lower() for m in re.findall(r"\(([^()]{3,60})\)", text)}


def same_point(a: str, b: str) -> bool:
    """Two lines name the same condition, test or medicine risk (template words and reasons ignored)."""
    ma, mb = _medical(a), _medical(b)
    if ma & mb:
        return True
    return near_duplicate(_core(a), _core(b), 0.7)


def _en(item: dict[str, Any]) -> str:
    t = item.get("text")
    return str(t.get("en", "")) if isinstance(t, dict) else str(t or "")


def _triage_items(
    specialists: list[dict[str, Any]], led: Ledger
) -> tuple[dict[str, list[dict[str, Any]]], int]:
    """Verified triage items per list, the same point from several specialists merged into one (all names kept)."""
    out: dict[str, list[dict[str, Any]]] = {k: [] for k in TRIAGE_SECTIONS}
    dropped = 0
    for sp in specialists:
        rep = sp.get("report") if "report" in sp else sp
        if not isinstance(rep, dict) or rep.get("status") not in ("complete", None):
            continue
        who = str(rep.get("name") or rep.get("specialist") or sp.get("agent_id") or "specialist")
        triage = (rep.get("extensions") or {}).get("triage") or {}
        for kind in TRIAGE_SECTIONS:
            for it in triage.get(kind) or []:
                text = str(it.get("text", "")).strip()
                refs = [str(r) for r in it.get("fact_refs") or []]
                ids = _ids_for(refs, led) if refs else None
                if not text or ids is None:
                    dropped += 1
                    continue
                conf = str(it.get("confidence", "low"))
                same = next((x for x in out[kind] if same_point(x["statement"], text)), None)
                if same is None:
                    out[kind].append(
                        {
                            "statement": text,
                            "specialists": [who],
                            "evidence": ids,
                            "confidence": conf,
                            "would_change": str(it.get("would_change") or ""),
                            "urgent": bool(it.get("urgent")),
                        }
                    )
                else:
                    same["specialists"] = list(dict.fromkeys([*same["specialists"], who]))
                    same["evidence"] = list(dict.fromkeys([*same["evidence"], *ids]))
                    same["urgent"] = same["urgent"] or bool(it.get("urgent"))
                    if _CONF.get(conf, 0) > _CONF.get(same["confidence"], 0):
                        same["confidence"] = conf
    for (
        items
    ) in out.values():  # urgent first, then more specialists agreeing, then confidence (stable otherwise)
        items.sort(key=lambda x: (not x["urgent"], -len(x["specialists"]), -_CONF.get(x["confidence"], 0)))
    return out, dropped


def _line(x: dict[str, Any], kind: str) -> dict[str, Any]:
    names = ", ".join(x["specialists"])
    item: dict[str, Any] = {
        "text": _say(x["statement"]),
        "evidence": x["evidence"],
        "badge": None,
        "source": "specialist",
        "specialists": x["specialists"],
        "confidence": x["confidence"],
        "would_change": x["would_change"],
        "urgent": x["urgent"],
        "reviewed": False,
    }
    if kind == "must_rule_out":
        item |= {
            "short": _say(x["statement"]),
            "why": _say(f"Raised by the review team ({names})."),
            "confirm": _say(x["would_change"] or "A doctor can say whether this needs checking."),
            "must_not_miss": x["urgent"],
        }
    return item


def merge_triage(report: dict[str, Any], led: Ledger, specialists: list[dict[str, Any]]) -> list[Fix]:
    """Verified v5 triage items flow into the report's main sections: must_rule_out -> "conditions" (Possible
    conditions), suggested_tests -> "tests_to_discuss", med_risks -> "medicine_safety". An item the report already
    says (from the rules or the Interim Doctor) is not repeated; the existing line gains the specialists' names.
    Order in Possible conditions: the rules' must-not-miss items, then urgent specialist rule-outs, then the other
    existing items, then the other specialist items; past the simple view's limit the rest go to `conditions_more`
    (nothing verified is dropped). Every item keeps its source and the specialists behind it."""
    items, dropped = _triage_items(specialists, led)
    fixes: list[Fix] = []
    added = {k: 0 for k in TRIAGE_SECTIONS}
    for kind, section in TRIAGE_SECTIONS.items():
        existing = list(report.get(section) or [])
        for e in existing:
            e.setdefault("source", "rules" if e.get("must_not_miss") else "report")
        new: list[dict[str, Any]] = []
        for x in items[kind]:
            twin = next((e for e in existing if same_point(_en(e), x["statement"])), None)
            if twin is not None:
                twin["specialists"] = list(
                    dict.fromkeys([*(twin.get("specialists") or []), *x["specialists"]])
                )
                continue
            new.append(_line(x, kind))
        added[kind] = len(new)
        if kind == "must_rule_out":
            first = [e for e in existing if e.get("must_not_miss")]
            urgent = [n for n in new if n["must_not_miss"]]
            rest = [e for e in existing if not e.get("must_not_miss")]
            later = [n for n in new if not n["must_not_miss"]]
            ordered = [*first, *urgent, *rest, *later]
            cap = max(MAX_CONDITIONS, len(first) + len(urgent) + 1)
            for rank, c in enumerate(ordered, start=1):
                c["rank"] = rank
            report[section] = ordered[:cap]
            if ordered[cap:]:
                report["conditions_more"] = [*(report.get("conditions_more") or []), *ordered[cap:]]
        else:
            report[section] = [
                *[n for n in new if n.get("urgent")],
                *existing,
                *[n for n in new if not n.get("urgent")],
            ]
    order = report.get("section_order")
    if isinstance(order, list):
        for section, after in (("tests_to_discuss", "tests"), ("medicine_safety", "medicines")):
            if section not in order:
                order.insert(order.index(after) + 1 if after in order else len(order), section)
    if dropped:
        fixes.append(
            Fix("specialist_triage_unverified", "team", f"{dropped} triage item(s) not shown: not verified")
        )
    fixes.append(
        Fix(
            "specialist_triage",
            "team",
            f"{added['must_rule_out']} conditions, {added['suggested_tests']} tests, {added['med_risks']} medicine risks added",
        )
    )
    return fixes


def merge(report: dict[str, Any], led: Ledger, specialists: list[dict[str, Any]]) -> list[Fix]:
    """Adds `team_findings` ({default, details}) to the report (the detail view), then the verified v5 triage items to
    the main sections (see `merge_triage`), and returns the admin log entries."""
    fixes: list[Fix] = merge_triage(report, led, specialists)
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
