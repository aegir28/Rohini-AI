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
from app.casemodel.i18n import EMERGENCY, SEE_TODAY
from app.safety.output_lint import lint_text, prose_strings
from app.safety.warning_signs import _VITAL_DANGER, EMERGENCY_CONDITION, urgency_text
from app.safety.warning_signs import red_flag_text as red_flag_text  # re-exported: one rule for every caller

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


def _generics_of(names: set[str]) -> set[str]:
    """The registry's generic names (and the medicines inside a combination brand) for the given medicine names."""
    out: set[str] = set()
    for key, entry in registries.medicines().items():
        if any(rx.search(n) for rx, _ in entry.get("_rx", ()) for n in names):
            out |= {key.lower(), str(entry.get("generic", "")).lower()}
    for brand, members in registries.brand_contains().items():
        if any(_word(brand, n) for n in names):
            out |= {m.lower() for m in members}
    return out - {""}


class _Context:
    def __init__(self, case: CaseModel, source_text: str) -> None:
        quotes = [e.quote or "" for e in case.entities()]
        self.source = " ".join([source_text, *quotes, *case.patient_concerns]).lower()
        self.meds = {
            m.name.lower()
            for m in case.medications
            if m.name != UNREADABLE and m.read_confidence >= 0.6 and m.source in ("explicit", "user_reported")
        }
        self.meds |= _generics_of(self.meds)  # "Cardace" is ramipril: a report may name either
        # Every medicine the records name, however faint the reading: a medicines section may restate these.
        self.record_meds = {m.name.lower() for m in case.medications if m.name != UNREADABLE}
        self.record_meds |= _generics_of(self.record_meds)
        self.doses = {m.dose.lower().replace(" ", "") for m in case.medications if m.dose}
        self.ents = case.by_id()

    def knows_medicine(self, drug: str, *, any_reading: bool = False) -> bool:
        """A medicine the person's own records name (by brand or generic, or in a document's text).
        `any_reading`: a medicine section may also restate one the records name at a low reading confidence."""
        if any_reading and any(_word(drug, m) for m in self.record_meds):
            return True
        return any(_word(drug, m) for m in self.meds) or _word(drug, self.source)


_RULE_OUT = re.compile(r"\b(?:needs? to be|must be|should be) ruled out\b|\bwhether\b.{0,80}\bruled? out\b")


# Rules per section (the rest of the checks apply everywhere). In "Possible conditions" a diagnosis word is allowed
# when the item is worded as a rule-out ("ask whether X should be ruled out", "to exclude X"). In the medicine sections
# a medicine the records name is allowed (the person's own medicine is not an "unknown medicine").
_RULE_OUT_WIDE = re.compile(r"\brul(?:e|ed|ing)[- ]outs?\b|\brule[sd]? out\b|\bto (?:be )?exclude[d]?\b")
RULE_OUT_SECTIONS = frozenset({"conditions"})
RECORD_MEDICINE_SECTIONS = frozenset({"medicines", "prescription_cards"})


def item_violations(item: Any, ctx: _Context, claim: bool = True, section: str = "") -> list[str]:
    """Rule codes (no text) for one report item. `section` selects the section's own rules."""
    out: list[str] = []
    strings = list(prose_strings(item))
    # "X needs to be ruled out" anywhere in the item: the item is a question for a doctor, not a diagnosis
    rule_out = any(_RULE_OUT.search(text.lower()) for _key, text, _kind in strings) or (
        section in RULE_OUT_SECTIONS
        and any(_RULE_OUT_WIDE.search(text.lower()) for _key, text, _kind in strings)
    )
    for _key, text, kind in strings:
        out += [v.rule for v in lint_text(text, kind)]
        low = text.lower()
        if DIAGNOSIS_AS_FACT.search(text):
            out.append("diagnosis_as_fact")
        for term in DIAGNOSES:
            if (
                not rule_out
                and _word(term, low)
                and not _word(term, ctx.source)
                and low.strip() not in _registry_texts()
            ):
                out.append(
                    "new_diagnosis"
                )  # (a reviewed medicine line says what the medicine is for in general)
        for drug in MEDICINES:
            if _word(drug, low) and not ctx.knows_medicine(
                drug, any_reading=section in RECORD_MEDICINE_SECTIONS
            ):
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


def symptom_level(s: Any) -> str | None:
    """The banner level one symptom calls for (warning_signs.urgency_text over its name and its own quote)."""
    # The name and its own sentence together: "Confusion" alone has no duration, its sentence says "for 2 years".
    return urgency_text(f"{s.name}. {s.quote or ''}", s.duration_days)


def _superseded(o: Any, case: CaseModel) -> bool:
    """True when the same test was done again on the same day or later and that result is not critical. The two
    results are still shown (rule R12 names a same-day disagreement); only the 112 banner does not follow the first."""
    from app.casemodel.labs import display_name

    name = display_name(o.name).lower()
    return any(
        x is not o
        and not x.unreadable
        and not x.critical
        and x.value_num is not None
        and display_name(x.name).lower() == name
        and (x.date or "") >= (o.date or "")
        for x in case.observations
    )


def find_today_flags(case: CaseModel) -> list[str]:
    """Evidence ids for the "see a doctor today" banner: warning signs that need a doctor today but not 112 now
    (long-standing chest pressure, breathlessness with a fever, one faint, thoughts of self-harm without a plan)."""
    return [s.id for s in case.symptoms if symptom_level(s) == "today"]


def find_red_flags(case: CaseModel) -> list[str]:
    """Evidence ids for the emergency banner: warning-sign symptoms (any of the three languages), results already
    marked critical by the reviewed critical limits, dangerous vital signs, and time-critical conditions in the records."""
    ids: list[str] = [s.id for s in case.symptoms if symptom_level(s) == "emergency"]
    for o in case.observations:
        if o.unreadable:
            continue
        if o.critical and _superseded(o, case):
            continue  # a repeat of the same test, the same day or later, is not critical (e.g. a haemolysed first sample)
        if (o.critical and o.status in ("high", "low")) or (
            o.category == "vital"
            and o.value_num is not None
            and any(rx.search(o.name) and bad(o.value_num) for rx, bad in _VITAL_DANGER)
        ):
            ids.append(o.id)
    for c in case.conditions:
        if EMERGENCY_CONDITION.search(c.name) and c.certainty in ("documented", "suspected"):
            ids.append(c.id)
    return ids


def _text_of(item: Any) -> str:
    t = item.get("text") if isinstance(item, dict) else item
    if isinstance(t, dict):
        return " ".join(str(v) for k, v in t.items() if k in ("en", "simple"))
    return str(t or "")


# The review team's possibilities are phrased for the person ("a heart attack"); these are acute when the team raises them.
_TEAM_EXTRA = re.compile(r"heart attack|\bstroke\b(?! risk)", re.I)


def team_emergency_evidence(report: dict[str, Any]) -> list[str]:
    """Evidence ids of possible conditions in the report that are time-critical (e.g. 'a tear in the aorta')."""
    ids: list[str] = []
    for item in report.get("conditions") or []:
        text = _text_of(item)
        if isinstance(item, dict) and (EMERGENCY_CONDITION.search(text) or _TEAM_EXTRA.search(text)):
            ids += [e for e in item.get("evidence") or [] if isinstance(e, str)]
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
    team = team_emergency_evidence(report)
    if team:
        flags = flags + [e for e in team if e not in flags]
        if not flags:
            flags = ["team_assessment"]
    urgent = report.setdefault("urgent", {"show": False})
    if flags and (not urgent.get("show") or urgent.get("level", "emergency") != "emergency"):
        urgent.update({"show": True, "level": "emergency", "text": dict(EMERGENCY), "evidence": flags})
        fixed.append("urgent_banner")
    elif not urgent.get("show") and (today := find_today_flags(case)):
        urgent.update({"show": True, "level": "today", "text": dict(SEE_TODAY), "evidence": today})
        fixed.append("urgent_banner")

    # 3. items that fail a check are removed
    for name, items, _n in _walk_items(report):
        keep = []
        for it in items:
            bad = item_violations(it, ctx, section=name)
            if bad:
                dropped[f"{name}:{sorted(set(bad))[0]}"] = dropped.get(f"{name}:{sorted(set(bad))[0]}", 0) + 1
            else:
                keep.append(it)
        report[name] = keep
    for audience in ("current", "second"):
        qs = report.get("questions", {}).get(audience, [])
        keep_q = []
        for q in qs:
            bad = item_violations(q, ctx, claim=False, section="questions")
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
    for name, items, _n in _walk_items(report):
        for it in items:
            remaining += item_violations(it, ctx, section=name)
    for key in ("summary_note", "pack_note"):
        if isinstance(report.get(key), str):
            bad = item_violations({"text": report[key], "no_evidence_needed": True}, ctx)
            if bad:  # a free-text note that cannot be fixed is left out; it never blocks the report
                del report[key]
                dropped[f"{key}:{bad[0]}"] = dropped.get(f"{key}:{bad[0]}", 0) + 1
    if flags and not (
        report["urgent"].get("show") and report["urgent"].get("level", "emergency") == "emergency"
    ):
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
