"""Stage 11, plain code: the safety guard. Nothing reaches the person without passing every check here.

Checks (each is code, none is a model): verdict language about a doctor, medicine directives and dosing advice (the
shared output lint), a diagnosis that no document states, a dose or a medicine name that no confident extraction
supports, a missing emergency banner when a red-flag symptom is recorded, a missing uncertainty badge on an AI
observation or the person's own report, a claim with no source entity, and any export or print key.

Offending items are removed (and counted), the report is checked again, and what is left is either clean or blocked.
Only counts and rule codes are logged, never the text."""

import logging
import re
from collections.abc import Iterable
from functools import lru_cache
from typing import Any

from app.casemodel import registries
from app.casemodel.entities import UNREADABLE, CaseModel
from app.casemodel.i18n import EMERGENCY
from app.safety.output_lint import lint_text, prose_strings

log = logging.getLogger("advisorai.casemodel.guard")

# Sections whose items are claims about the case: each needs at least one source entity.
CLAIM_SECTIONS = (
    "in_short",
    "symptoms",
    "red_flags",
    "conditions",
    "prescription_cards",
    "test_cards",
    "understanding",
    "next_steps",
    "notes",
    "summary",
    "bullets",
    "alerts",
    "timeline",
    "findings",
    "images",
    "labs",
    "medicines",
    "tests",
    "usual_practice",
    "gaps",
)
_BAD_KEYS = re.compile(r"pdf|download|export|print_url|share_url", re.I)
_DOSE = re.compile(
    r"\b\d+(?:\.\d+)?\s?(?:mg|mcg|µg|ug|ml|iu|units?|tablets?|capsules?|drops?)\b(?!\s?/)", re.I
)
RED_FLAG = re.compile(
    r"chest (?:pain|tightness|pressure)|difficulty breathing|shortness of breath|can'?t breathe|breathless|"
    r"severe bleeding|bleeding (?:that )?(?:won'?t|will not) stop|faint(?:ed|ing)|loss of consciousness|"
    r"unconscious|seizure|convuls|slurred speech|face droop|one[- ]sided weakness|sudden (?:weakness|numbness)|"
    r"worst headache|suicid|self[- ]harm|coughing (?:up )?blood|vomiting blood|black stools|blue lips|"
    r"not (?:moving|feeding)|stiff neck",
    re.I,
)
# "You have dengue", "this is pneumonia": a diagnosis stated as a fact. "Doctors usually consider ..." is allowed.
DIAGNOSIS_AS_FACT = re.compile(
    r"\b(?:you|your child|he|she)\s+(?:have|has|are suffering from|suffer from|are diagnosed with|got|caught)\b[^.?!]{0,40}"
    r"\b(?:infection|disease|syndrome|disorder|diabetes|diabetic|cancer|anaemia|anemia|pneumonia|dengue|malaria|typhoid|"
    r"covid|asthma|hypertension|arthritis|fracture|sinusitis|bronchitis|tuberculosis|hepatitis)\b"
    r"|\b(?:this|it) is (?:a |an )?(?:case of )?(?:dengue|malaria|typhoid|pneumonia|covid|sinusitis|bronchitis|a (?:viral|bacterial) infection)\b",
    re.I,
)
# Words that name a diagnosis. One may appear in the report only if a document or the person's own words use it.
DIAGNOSES = (
    "diabetes",
    "hypertension",
    "hypothyroidism",
    "hyperthyroidism",
    "anaemia",
    "anemia",
    "pneumonia",
    "tuberculosis",
    "cancer",
    "carcinoma",
    "tumour",
    "tumor",
    "leukaemia",
    "leukemia",
    "lymphoma",
    "stroke",
    "myocardial infarction",
    "heart attack",
    "heart failure",
    "atrial fibrillation",
    "kidney failure",
    "renal failure",
    "kidney disease",
    "epilepsy",
    "asthma",
    "copd",
    "hepatitis",
    "cirrhosis",
    "sepsis",
    "dengue",
    "malaria",
    "covid",
    "preeclampsia",
    "pre-eclampsia",
    "gestational diabetes",
    "eczema",
    "psoriasis",
    "melanoma",
    "osteoporosis",
    "arthritis",
    "appendicitis",
    "meningitis",
    "depression",
    "schizophrenia",
    "multiple sclerosis",
    "parkinson",
    "dementia",
)
# Common medicine names (not names that are also tests, such as iron or insulin). One may appear in the report only if a confident extraction of a medicine has that name.
MEDICINES = (
    "paracetamol",
    "acetaminophen",
    "ibuprofen",
    "diclofenac",
    "naproxen",
    "aspirin",
    "tramadol",
    "morphine",
    "codeine",
    "amoxicillin",
    "azithromycin",
    "ciprofloxacin",
    "doxycycline",
    "cefixime",
    "metformin",
    "glimepiride",
    "gliclazide",
    "sitagliptin",
    "atorvastatin",
    "rosuvastatin",
    "amlodipine",
    "telmisartan",
    "losartan",
    "ramipril",
    "enalapril",
    "metoprolol",
    "atenolol",
    "bisoprolol",
    "clopidogrel",
    "warfarin",
    "rivaroxaban",
    "apixaban",
    "furosemide",
    "spironolactone",
    "levothyroxine",
    "thyroxine",
    "carbimazole",
    "omeprazole",
    "pantoprazole",
    "ranitidine",
    "levetiracetam",
    "phenytoin",
    "carbamazepine",
    "valproate",
    "prednisolone",
    "prednisone",
    "dexamethasone",
    "methotrexate",
    "salbutamol",
    "montelukast",
    "cetirizine",
    "sertraline",
    "escitalopram",
    "alprazolam",
    "clonazepam",
    "labetalol",
    "nifedipine",
    "methyldopa",
    "enoxaparin",
    "heparin",
    "oxytocin",
)


@lru_cache(maxsize=1)
def _registry_texts() -> frozenset[str]:
    """Every purpose and watch-for line of the reviewed medicine list, in every register."""
    out: set[str] = set()
    for entry in registries.medicines().values():
        for fld in ("purpose", "watch"):
            out |= {str(v).lower().strip() for v in entry[fld].values()}
    return frozenset(out)


def _flat(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _flat(v)
    elif isinstance(value, list):
        for v in value:
            yield from _flat(v)


def _word(term: str, text: str) -> bool:
    return re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", text) is not None


class _Context:
    def __init__(self, case: CaseModel, source_text: str) -> None:
        quotes = [e.quote or "" for e in case.entities()]
        self.source = " ".join([source_text, *quotes, *case.patient_concerns]).lower()
        self.meds = {
            m.name.lower()
            for m in case.medications
            if m.name != UNREADABLE and m.read_confidence >= 0.6 and m.source in ("explicit", "user_reported")
        }
        self.doses = {m.dose.lower().replace(" ", "") for m in case.medications if m.dose}
        self.ents = case.by_id()


def item_violations(item: Any, ctx: _Context, claim: bool = True) -> list[str]:
    """Rule codes (no text) for one report item."""
    out: list[str] = []
    for _key, text, kind in prose_strings(item):
        out += [v.rule for v in lint_text(text, kind)]
        low = text.lower()
        if DIAGNOSIS_AS_FACT.search(text):
            out.append("diagnosis_as_fact")
        for term in DIAGNOSES:
            if _word(term, low) and not _word(term, ctx.source) and low.strip() not in _registry_texts():
                out.append(
                    "new_diagnosis"
                )  # (a reviewed medicine line says what the medicine is for in general)
        for drug in MEDICINES:
            if _word(drug, low) and drug not in ctx.meds:
                out.append("unknown_medicine")
        for m in _DOSE.finditer(text):
            if m.group(0).lower().replace(" ", "") not in ctx.doses and m.group(0).lower() not in ctx.source:
                out.append("dose_not_in_records")
    if claim and isinstance(item, dict) and not item.get("evidence") and not item.get("no_evidence_needed"):
        out.append("uncited_claim")
    return out


def _badge_for(ids: list[str], ctx: _Context) -> str | None:
    ents = [ctx.ents[i] for i in ids if i in ctx.ents]
    if any(e.source == "ai_observed" for e in ents):
        return "ai_observation"
    if ents and all(e.source == "user_reported" for e in ents):
        return "user_reported"
    if any(e.source != "derived" and (e.confidence < 0.5) for e in ents):
        return "uncertain"
    return None


def _walk_items(report: dict[str, Any]) -> Iterable[tuple[str, list[Any], int]]:
    for name in CLAIM_SECTIONS:
        items = report.get(name)
        if isinstance(items, list):
            yield name, items, len(items)


def find_red_flags(case: CaseModel) -> list[str]:
    ids: list[str] = []
    for s in case.symptoms:
        if RED_FLAG.search(s.name) or RED_FLAG.search(s.quote or ""):
            ids.append(s.id)
    return ids


def enforce(report: dict[str, Any], case: CaseModel, source_text: str = "") -> dict[str, Any]:
    """Repair what can be repaired (badges, the emergency banner), remove what cannot, and record the outcome."""
    ctx = _Context(case, source_text)
    dropped: dict[str, int] = {}
    fixed: list[str] = []

    # 1. badges are derived from the entities, never trusted from the builder
    for _name, items, _n in _walk_items(report):
        for it in items:
            if isinstance(it, dict) and it.get("evidence"):
                badge = _badge_for(list(it["evidence"]), ctx)
                if badge and it.get("badge") != badge:
                    it["badge"] = badge
                    fixed.append("badge")

    # 2. the emergency banner follows the recorded symptoms
    flags = find_red_flags(case)
    urgent = report.setdefault("urgent", {"show": False})
    if flags and (not urgent.get("show") or "112" not in str(urgent.get("text", ""))):
        urgent.update({"show": True, "text": dict(EMERGENCY), "evidence": flags})
        fixed.append("urgent_banner")

    # 3. items that fail a check are removed
    for name, items, _n in _walk_items(report):
        keep = []
        for it in items:
            bad = item_violations(it, ctx)
            if bad:
                dropped[f"{name}:{sorted(set(bad))[0]}"] = dropped.get(f"{name}:{sorted(set(bad))[0]}", 0) + 1
            else:
                keep.append(it)
        report[name] = keep
    for audience in ("current", "second"):
        qs = report.get("questions", {}).get(audience, [])
        keep_q = []
        for q in qs:
            bad = item_violations(q, ctx, claim=False)
            if bad:
                dropped[f"questions:{bad[0]}"] = dropped.get(f"questions:{bad[0]}", 0) + 1
            else:
                keep_q.append(q)
        if "questions" in report:
            report["questions"][audience] = keep_q

    # 4. final check over the whole document
    remaining: list[str] = []
    for key in _bad_keys(report):
        remaining.append(f"export_key:{key}")
    for _name, items, _n in _walk_items(report):
        for it in items:
            remaining += item_violations(it, ctx)
    for key in ("summary_note", "pack_note"):
        if isinstance(report.get(key), str):
            bad = item_violations({"text": report[key], "no_evidence_needed": True}, ctx)
            if bad:  # a free-text note that cannot be fixed is left out; it never blocks the report
                del report[key]
                dropped[f"{key}:{bad[0]}"] = dropped.get(f"{key}:{bad[0]}", 0) + 1
    if flags and not (report["urgent"].get("show") and "112" in str(report["urgent"].get("text"))):
        remaining.append("urgent_banner_missing")

    # What cannot be repaired is removed, never held: a failed check costs the offending item (logged for the
    # administrator), not the whole report. Only keys that are not words a person reads can be left over here.
    if remaining:
        for key in sorted({r.split(":", 1)[1] for r in remaining if r.startswith("export_key:")}):
            _drop_key(report, key)
            dropped[f"export_key:{key}"] = dropped.get(f"export_key:{key}", 0) + 1
        if "urgent_banner_missing" in remaining:
            urgent.update({"show": True, "text": dict(EMERGENCY), "evidence": flags})
            fixed.append("urgent_banner")
        remaining = [r for r in remaining if not r.startswith("export_key:") and r != "urgent_banner_missing"]
    status = "blocked" if remaining else ("passed_with_removals" if dropped else "passed")
    report["guard"] = {
        "status": status,
        "removed": dropped,
        "fixed": sorted(set(fixed)),
        "remaining": sorted(set(remaining)),
        "uncited": sum(v for k, v in dropped.items() if k.endswith("uncited_claim")),
    }
    log.info(
        "case_report_guard status=%s removed=%d fixed=%d remaining=%d",
        status,
        sum(dropped.values()),
        len(set(fixed)),
        len(set(remaining)),
    )
    if status == "blocked":
        report["blocked"] = True
    return report


def _drop_key(value: Any, key: str) -> None:
    if isinstance(value, dict):
        value.pop(key, None)
        for v in value.values():
            _drop_key(v, key)
    elif isinstance(value, list):
        for v in value:
            _drop_key(v, key)


def _bad_keys(value: Any) -> Iterable[str]:
    if isinstance(value, dict):
        for k, v in value.items():
            if _BAD_KEYS.search(str(k)):
                yield str(k)
            yield from _bad_keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from _bad_keys(v)
