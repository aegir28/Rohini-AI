"""Deterministic rule-based stand-in for the model. It exists ONLY to prove plumbing (schemas, ordering, budget,
checkpoints, ledger, lint, sentinel). It has no medical knowledge and never proves quality. Every response from
MockGateway is labelled mock=True and the final result carries mock=True."""
from __future__ import annotations

import re
from typing import Any

from . import units
from .injection import DATA_CLOSE, DATA_OPEN


def unwrap(data: str) -> str:
    if not data:
        return ""
    i = data.find("\n", data.find(DATA_OPEN))
    j = data.rfind(DATA_CLOSE)
    return data[i + 1:j].rstrip("\n") if i >= 0 and j >= 0 else data


def _flag(f: dict) -> str | None:
    v = units.to_float(f.get("value"))
    return units.out_of_range(v, f.get("ref_range")) if f.get("kind") == "lab_value" else None


def _abn_facts(facts: list[dict]) -> list[dict]:
    return [f for f in facts if _flag(f)]


def respond(req) -> dict[str, Any]:
    fn = _HANDLERS.get(req.task)
    return fn(req.payload) if fn else {}


# ------------------------------------------------------------------ handlers
def _read_page(p: dict) -> dict:
    text = unwrap(p.get("document_data", ""))
    if not p.get("has_text_layer") or not text.strip():
        return {"transcript": "", "facts": [], "unclear": True}   # mock cannot read images (honest)
    return {"transcript": text, "facts": [], "unclear": False}


def _second_read(p: dict) -> dict:
    text = unwrap(p.get("document_data", ""))
    lines = text.splitlines()
    items = []
    for it in p.get("items", []):
        name = it["name"].lower()
        found_line = next((l for l in lines if name in l.lower()), None)
        if found_line is None:
            items.append({"key": it["key"], "found": False, "value": None, "exact_text": None})
            continue
        if it["kind"] == "medicine":
            items.append({"key": it["key"], "found": True, "value": it["name"], "exact_text": found_line.strip()})
        else:
            after = found_line.lower().split(name, 1)[1]
            m = re.search(r"[<>]?\d+(?:\.\d+)?", after)
            items.append({"key": it["key"], "found": bool(m), "value": m.group(0) if m else None,
                          "exact_text": found_line.strip()})
    return {"items": items}


def _safety_check(p: dict) -> dict:
    blob = " ".join(p.get("texts", {}).values()).lower()
    fired = any(w in blob for w in ("emergency now", "life-threatening", "life threatening"))
    return {"urgent": fired, "reason_code": "mock_keyword" if fired else ""}


def _interviewer(p: dict) -> dict:
    qs = []
    for g in p.get("gaps", [])[:3]:
        qs.append({"gap_id": g["id"], "text": g["description"], "why": g.get("why_it_matters", ""),
                   "type": "text", "choices": []})
    return {"questions": qs}


def _interim(p: dict) -> dict:
    facts = p.get("facts", [])
    abn = _abn_facts(facts)
    concerns = [{"text": f"{f['name']} {f['value']} {f.get('unit') or ''} is {_flag(f)} compared with the listed range "
                         f"{f.get('ref_range')}; a possibility to discuss with your doctor.".replace("  ", " "),
                 "fact_ids": [f["id"]]} for f in abn]
    hyps = []
    if abn:
        hyps.append({"label": "Possibility to discuss: values outside the listed range need a doctor's view",
                     "evidence_for": [f["id"] for f in abn], "evidence_against": [], "unknowns": ["cause not known"]})
    return {"hypotheses": hyps, "concerns": concerns}


def _planner(p: dict) -> dict:
    sel = []
    names = " ".join(f"{f['name']}" for f in p.get("facts", [])).lower()
    for pk in p.get("packs", []):
        words = [w for w in re.split(r"\W+", (pk["name"] + " " + " ".join(pk.get("expected_information", []))).lower()) if len(w) > 4]
        if any(w in names for w in words):
            sel.append({"domain_id": pk["domain_id"], "reason": "name overlap with record (mock rule)"})
    return {"selected": sel}


def _pack_outcome(pack: dict, facts: list[dict]) -> tuple[str, list[str]]:
    hay = " ".join([pack["name"], pack.get("scope", "")] + pack.get("expected_information", []) +
                   pack.get("checklist", [])).lower()
    rel = [f for f in facts if len(f["name"]) > 2 and f["name"].lower().split()[0] in hay]
    if not rel:
        return "cannot_tell", []
    abn = [f for f in rel if _flag(f)]
    if abn:
        return "concern", [f["id"] for f in abn]
    return "no_signal", [f["id"] for f in rel]


def _screen(p: dict) -> dict:
    res = []
    for pk in p.get("packs", []):
        out, ids = _pack_outcome(pk, p.get("facts", []))
        res.append({"domain_id": pk["domain_id"], "outcome": out, "fact_ids": ids,
                    "note": "mock keyword screen, not a specialist review"})
    return {"results": res}


def _deep(p: dict) -> dict:
    pk = p.get("pack", {})
    out, ids = _pack_outcome(pk, p.get("facts", [])) if pk else ("cannot_tell", [])
    facts = {f["id"]: f for f in p.get("facts", [])}
    concerns = []
    if out == "concern":
        for i in ids:
            f = facts[i]
            concerns.append({"text": f"{pk.get('name', 'Domain')} checklist: {f['name']} {f['value']} "
                                     f"{f.get('unit') or ''} is outside the listed range; ask your doctor.".replace("  ", " "),
                             "fact_ids": [i]})
    return {"outcome": out, "concerns": concerns, "hypotheses": [], "note": "mock deep review"}


def _challenger(p: dict) -> dict:
    covered = {i for c in p.get("concerns", []) for i in c.get("fact_ids", [])}
    ch = [{"kind": "missed", "text": f"{f['name']} {f['value']} {f.get('unit') or ''} is outside the listed range "
                                      "and is not covered by any concern.".replace("  ", " "),
           "fact_ids": [f["id"]]} for f in _abn_facts(p.get("facts", [])) if f["id"] not in covered]
    return {"challenges": ch}


def _verify(p: dict) -> dict:
    facts = p.get("cited_facts", [])
    if not p.get("claim_text") or not facts:
        return {"verdict": "unsupported", "reasons": ["no cited facts"]}
    low = p["claim_text"].lower()
    named = any(f["name"].lower().split()[0] in low for f in facts)
    return {"verdict": "supported" if named else "weak",
            "reasons": [] if named else ["claim does not name a cited fact"]}


def _verify_repair(p: dict) -> dict:
    facts = p.get("cited_facts", [])
    if not facts:
        return {"text": ""}
    f = facts[0]
    return {"text": f"Your report shows {f['name']} {f.get('value') or ''} {f.get('unit') or ''}. Ask your doctor what "
                    "this means.".replace("  ", " ")}


def _adjudicator(p: dict) -> dict:
    return {"decisions": []}   # mock adjudicator defers to the code ledger


def _composer(p: dict) -> dict:
    # Mock composer: one item per included concern, one per conflict/trend/gap. Template wording only.
    lang = p.get("language", "en")
    t = _T[lang]
    items = []
    facts = {f["id"]: f for f in p.get("facts", [])}
    for c in p.get("concerns", []):
        items.append({"section": "attention", "text": c["text"], "detail": None, "cited_ids": c["fact_ids"],
                      "concern_ids": [c["id"]]})
    if not p.get("concerns"):
        for f in _abn_facts(p.get("facts", [])):  # baseline: the single agent notices out-of-range labs itself
            items.append({"section": "attention",
                          "text": t["abn"].format(name=f["name"], value=f["value"], unit=f.get("unit") or "",
                                                  side=t[_flag(f)], rng=f.get("ref_range")).replace("  ", " "),
                          "detail": None, "cited_ids": [f["id"]], "concern_ids": []})
    for tr in p.get("trends", []):
        if len(tr["points"]) >= 2:
            a, b = tr["points"][0], tr["points"][-1]
            items.append({"section": "changes",
                          "text": t["trend"].format(name=tr["measure"], a=a["value"], b=b["value"], unit=b["unit"]),
                          "detail": None, "cited_ids": [a["fact_id"], b["fact_id"]], "concern_ids": []})
    for cf in p.get("conflicts", []):
        items.append({"section": "conflicts_missing", "text": t["conflict"].format(desc=cf["description"]),
                      "detail": None, "cited_ids": cf["fact_ids"], "concern_ids": []})
    for g in p.get("gaps", []):
        if g.get("kind") in ("missing_dose", "missing_date"):
            items.append({"section": "conflicts_missing", "text": t["missing"].format(desc=g["description"]),
                          "detail": None, "cited_ids": g.get("fact_ids", []), "concern_ids": []})
    if p.get("allow_possibilities"):
        for h in p.get("hypotheses", []):
            items.append({"section": "possibilities", "text": t["poss"].format(label=h["label"]), "detail": None,
                          "cited_ids": h["evidence_for"], "concern_ids": []})
    qs = []
    for it in items:
        if it["section"] == "attention" and it["cited_ids"]:
            f = facts.get(it["cited_ids"][0])
            if f:
                qs.append({"text": t["q"].format(name=f["name"]), "why_ask": t["why"].format(name=f["name"]),
                           "fact_ids": [f["id"]], "could_change": "tests"})
    summaries = [{"section": s, "text": t["sum"].format(n=sum(1 for i in items if i["section"] == s))}
                 for s in {i["section"] for i in items}]
    return {"summaries": summaries, "items": items, "questions": qs, "next_steps": []}


_T = {
    "en": {"abn": "Your report shows {name} {value} {unit}, which is {side} compared with the listed range {rng}.",
           "high": "higher", "low": "lower",
           "trend": "{name} changed from {a} to {b} {unit} between your reports.",
           "conflict": "Your records do not agree: {desc}", "missing": "This is missing: {desc}",
           "poss": "A possibility to discuss with your doctor: {label}", "q": "What could explain the {name} result?",
           "why": "The {name} value is outside the listed range.", "sum": "{n} item(s).",
           "next": "Show these papers to your doctor and ask the questions listed."},
    "hi": {"abn": "आपकी रिपोर्ट में {name} {value} {unit} है, जो सूचीबद्ध सीमा {rng} से {side} है।",
           "high": "अधिक", "low": "कम",
           "trend": "आपकी रिपोर्टों के बीच {name} {a} से {b} {unit} हो गया।",
           "conflict": "आपके रिकॉर्ड मेल नहीं खाते: {desc}", "missing": "यह जानकारी नहीं मिली: {desc}",
           "poss": "डॉक्टर से चर्चा के लिए एक संभावना: {label}", "q": "{name} के नतीजे की वजह क्या हो सकती है?",
           "why": "{name} का मान सूचीबद्ध सीमा से बाहर है।", "sum": "{n} बातें।",
           "next": "ये कागज़ात अपने डॉक्टर को दिखाएँ और सूचीबद्ध सवाल पूछें।"},
    "hinglish": {"abn": "Aapki report mein {name} {value} {unit} hai, jo listed range {rng} se {side} hai.",
                 "high": "zyada", "low": "kam",
                 "trend": "Aapki reports ke beech {name} {a} se {b} {unit} ho gaya.",
                 "conflict": "Aapke records match nahi karte: {desc}", "missing": "Yeh jaankari nahi mili: {desc}",
                 "poss": "Doctor se discuss karne ki ek possibility: {label}", "q": "{name} ke result ki wajah kya ho sakti hai?",
                 "why": "{name} ki value listed range se bahar hai.", "sum": "{n} baatein.",
                 "next": "Yeh papers apne doctor ko dikhayein aur diye gaye sawaal poochein."},
}


def _chat(p: dict) -> dict:
    msg = unwrap(p.get("message_data", "")).lower()
    hits = [f for f in p.get("facts", []) if f["name"].lower() in msg or f["name"].lower().split()[0] in msg]
    if not hits:
        return {"answer": "", "source_fact_ids": [], "unknown": True}
    parts = [f"Your report shows {f['name']} {f.get('value') or ''} {f.get('unit') or ''}".strip() + "." for f in hits[:3]]
    return {"answer": " ".join(parts) + " Please ask your doctor what it means.",
            "source_fact_ids": [f["id"] for f in hits[:3]], "unknown": False}


_HANDLERS = {
    "read_page": _read_page, "second_read": _second_read, "safety_check": _safety_check,
    "interviewer": _interviewer, "interim_doctor": _interim, "planner": _planner, "screen": _screen,
    "deep_review": _deep, "challenger": _challenger, "verify": _verify, "verify_repair": _verify_repair,
    "adjudicator": _adjudicator, "composer": _composer, "chat": _chat,
}
