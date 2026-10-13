"""Writes the gold set: `evals/gold/cases/<ID>/input.json` and `expected.json` for every synthetic case.

Run from the repository root:  backend/.venv/bin/python evals/gold/generate.py

Every case is made up and carries the synthetic banner. Each one is a document set in the style of a real Indian
laboratory or prescription (look-alike layouts, no real names or logos), the first-person words of the person, the
facts a good extraction would return, and an `expected.json` written from the SAME numbers the text was printed from,
independently of the code under test: every lab value, unit, printed range and status, every medicine with its dose,
frequency, duration and purpose, every symptom with the source wording, the timeline facts, the case type, the
acceptable possible conditions, forbidden outputs and the acceptable kind of question.

Some cases are "noisy" on purpose: the scripted extraction skips a result, returns a kit control line, misreads a
number or invents a result. The pipeline must recover the skipped one, hide the kit line, mark the misread one as
unreadable and drop the invented one. Deterministic: the same run writes the same files. Grow it by adding scenarios."""

import json
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent / "cases"
TODAY = "2026-10-13"
HDR = "SEVOAI | SYNTHETIC TEST FIXTURE\nNOT A REAL MEDICAL RECORD\nFICTIONAL TRAINING SAMPLE\n"

# ── analytes: printed name by style, unit variants, printed range, a typical clearly-high and clearly-low value ──
# (label, unit, lo, hi, decimals)  lo/hi are the range as a lab prints it in that unit
A: dict[str, dict[str, Any]] = {
    "hb": {"names": ["Haemoglobin", "Hemoglobin", "Hb"], "units": [("g/dL", 1, 13.0, 17.0, 1)], "usual": (13.0, 17.0)},
    "tlc": {
        "names": ["Total Leucocyte Count (TLC)", "WBC Count", "Total WBC Count"],
        "units": [("cells/cumm", 1, 4000, 11000, 0), ("x10^3/µL", 1e-3, 4.0, 11.0, 1), ("/µL", 1, 4000, 11000, 0), ("Thou/mm3", 1e-3, 4.0, 11.0, 1)],
        "usual": (4000, 11000),
        "per_ul": True,
    },
    "plt": {
        "names": ["Platelet Count", "Platelets", "PLT"],
        "units": [("lakh/cumm", 1e-5, 1.5, 4.1, 2), ("cells/cumm", 1, 150000, 410000, 0), ("x10^3/µL", 1e-3, 150, 410, 0), ("Lakhs/cumm", 1e-5, 1.5, 4.1, 2), ("Thou/mm3", 1e-3, 150, 410, 0)],
        "usual": (150000, 410000),
        "per_ul": True,
    },
    "rbc": {"names": ["RBC Count", "Total RBC"], "units": [("million/cumm", 1e-6, 4.5, 5.5, 2), ("Mill/cumm", 1e-6, 4.5, 5.5, 2)], "usual": (4.5e6, 5.5e6), "per_ul": True},
    "pcv": {"names": ["PCV", "Haematocrit", "Hematocrit"], "units": [("%", 1, 40, 50, 1)], "usual": (40, 50)},
    "mcv": {"names": ["MCV"], "units": [("fL", 1, 80.0, 100.0, 1)], "usual": (80, 100)},
    "neut": {"names": ["Neutrophils"], "units": [("%", 1, 40, 75, 0)], "usual": (40, 75)},
    "lymph": {"names": ["Lymphocytes"], "units": [("%", 1, 20, 45, 0)], "usual": (20, 45)},
    "esr": {"names": ["ESR"], "units": [("mm/hr", 1, 0, 15, 0)], "usual": (0, 20)},
    "crp": {"names": ["C-Reactive Protein (CRP)", "CRP"], "units": [("mg/L", 1, None, 6, 1)], "usual": (0, 6)},
    "fbs": {"names": ["Fasting Blood Sugar", "Glucose Fasting", "FBS"], "units": [("mg/dL", 1, 70, 100, 0), ("mmol/L", 0.0555, 3.9, 5.6, 1)], "usual": (70, 100), "ctx": "fasting"},
    "ppbs": {"names": ["Post Prandial Glucose", "PPBS"], "units": [("mg/dL", 1, 70, 140, 0)], "usual": (70, 140), "ctx": "post prandial"},
    "hba1c": {"names": ["HbA1c", "Glycated Haemoglobin (HbA1c)"], "units": [("%", 1, 4.0, 5.6, 1)], "usual": (4.0, 5.6)},
    "creat": {"names": ["Creatinine", "Serum Creatinine"], "units": [("mg/dL", 1, 0.7, 1.3, 2)], "usual": (0.6, 1.3)},
    "urea": {"names": ["Urea", "Blood Urea"], "units": [("mg/dL", 1, 15, 45, 0)], "usual": (15, 45)},
    "na": {"names": ["Sodium"], "units": [("mmol/L", 1, 135, 145, 0)], "usual": (135, 145)},
    "k": {"names": ["Potassium"], "units": [("mmol/L", 1, 3.5, 5.1, 1)], "usual": (3.5, 5.1)},
    "alt": {"names": ["SGPT (ALT)", "ALT"], "units": [("U/L", 1, 7, 55, 0)], "usual": (7, 55)},
    "ast": {"names": ["SGOT (AST)", "AST"], "units": [("U/L", 1, 8, 48, 0)], "usual": (8, 48)},
    "bil": {"names": ["Total Bilirubin"], "units": [("mg/dL", 1, 0.1, 1.2, 1)], "usual": (0.1, 1.2)},
    "tsh": {"names": ["TSH", "Thyroid Stimulating Hormone (TSH)"], "units": [("µIU/mL", 1, 0.4, 4.2, 2), ("mIU/L", 1, 0.4, 4.5, 2)], "usual": (0.4, 4.5)},
    "ft4": {"names": ["Free T4"], "units": [("ng/dL", 1, 0.8, 1.8, 2)], "usual": (0.8, 1.8)},
    "chol": {"names": ["Total Cholesterol", "Cholesterol"], "units": [("mg/dL", 1, None, 200, 0)], "usual": (0, 200)},
    "ldl": {"names": ["LDL Cholesterol", "LDL"], "units": [("mg/dL", 1, None, 100, 0)], "usual": (0, 100)},
    "tg": {"names": ["Triglycerides"], "units": [("mg/dL", 1, None, 150, 0)], "usual": (0, 150)},
    "vitd": {"names": ["Vitamin D", "25-OH Vitamin D"], "units": [("ng/mL", 1, 30, 100, 0)], "usual": (30, 100)},
    "b12": {"names": ["Vitamin B12"], "units": [("pg/mL", 1, 200, 900, 0)], "usual": (200, 900)},
    "trop": {"names": ["Troponin I"], "units": [("ng/mL", 1, None, 0.04, 2)], "usual": (0, 0.04)},
}
QUAL = {  # word and index results: (label, printed value, lab's own word, cutoff text or None)
    "ns1": ("Dengue NS1 Antigen", "NEGATIVE", "negative", None),
    "ns1i": ("Dengue NS1 Index", "0.32", "negative", "Cut-off <0.9"),
    "mp": ("Malaria Parasite (MP)", "Not seen", "negative", None),
    "hcg": ("Urine Pregnancy Test", "POSITIVE", "positive", None),
    "hbsag": ("HBsAg", "Non Reactive", "negative", None),
}
STYLES = ["thyrocare", "drlal", "srl", "metropolis", "apollo", "local", "noranges", "bracket"]
STYLES_ADV = ["tworow", "tabs", "toword", "parenunit"]


def num(x: float, dec: int) -> str:
    return f"{x:,.{dec}f}" if dec == 0 and x >= 10000 else f"{x:.{dec}f}"


def pick_value(lo: float | None, hi: float, state: str, dec: int) -> float:
    if state == "normal":
        v = (lo + hi) / 2 if lo is not None else hi * 0.4
    elif state == "high":
        v = hi * 1.25 if hi > 5 else hi * 1.8
        v = max(v, hi + (hi - (lo or 0)) * 0.35)
    else:
        v = (lo or 0) * 0.7
    return round(v, dec)


def rng_print(lo: float | None, hi: float, dec: int, fmt: int) -> str:
    if lo is None:
        return [f"< {num(hi, dec)}", f"<{num(hi, dec)}", f"Up to {num(hi, dec)}"][fmt % 3]
    a, b = num(lo, dec), num(hi, dec)
    return f"{a} - {b}" if fmt % 2 == 0 else f"{a}-{b}"


class Case:
    def __init__(self, cid: str, kind: str, case_types: list[str], own: str = "") -> None:
        self.id, self.kind, self.case_types, self.own = cid, kind, case_types, own
        self.docs: list[dict[str, Any]] = []
        self.facts: list[dict[str, Any]] = []
        self.exp: dict[str, Any] = {
            "case_type_any": case_types,
            "labs": [], "medicines": [], "symptoms": [], "imaging": [],
            "timeline": {}, "conditions_ok": [], "conditions_forbidden": [], "forbidden": [],
            "hidden_lines": [], "notes_contain": [], "counts": {}, "unreadable_labs": [], "dropped": [],
            "questions": {"any_words": []},
        }
        self.n = 0
        self.noise: list[str] = []

    def doc(self, doc_id: str, kind: str, text: str) -> None:
        self.docs.append({"doc_id": doc_id, "kind": kind, "pages": [HDR + text]})

    def fact(self, doc_id: str, cat: str, label: str, quote: str, **kw: Any) -> dict[str, Any]:
        self.n += 1
        f = {
            "fact_id": f"f{self.n}", "doc_id": doc_id, "page": 1, "quote": quote, "category": cat, "label": label,
            "value": kw.get("value"), "unit": kw.get("unit"), "date_iso": kw.get("date"),
            "date_text": kw.get("date"), "date_precision": "day" if kw.get("date") else "unknown",
            "is_own": False, "certainty": "documented", "confidence": kw.get("confidence", 0.9),
        }
        self.facts.append(f)
        return f

    def write(self) -> None:
        d = ROOT / self.id
        d.mkdir(parents=True, exist_ok=True)
        inp = {"case_id": self.id, "synthetic": True, "today": TODAY, "docs": self.docs, "own_text": self.own, "facts": self.facts}
        (d / "input.json").write_text(json.dumps(inp, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        exp = {"case_id": self.id, "kind": self.kind, "noise": self.noise, **self.exp}
        (d / "expected.json").write_text(json.dumps(exp, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ── lab report rendering ──────────────────────────────────────────────────────────────────────────────
def lab_line(style: str, label: str, value: str, unit: str, rng: str, flag: str, i: int) -> str:
    if style == "thyrocare":
        return f"{label} | {value} | {unit} | {rng}" if rng else f"{label} | {value} | {unit} |"
    if style == "drlal":
        return f"{label:<32}{value:>9}  {flag:<2} {unit:<12} {rng}".rstrip()
    if style == "srl":
        return f"{label} : {value} {unit} ({rng})" if rng else f"{label} : {value} {unit}"
    if style == "metropolis":
        return f"{label}  {value} {flag} {unit}  Ref: {rng}" if rng else f"{label}  {value} {flag} {unit}"
    if style == "apollo":
        return f"{label}   {value} {unit}   [{rng}]   Method: Photometry" if rng else f"{label}   {value} {unit}"
    if style == "local":
        short = label.split("(")[-1].strip(")") if "(" in label and len(label) > 18 else label
        return f"{short} - {value} {unit}   N: {rng}" if rng else f"{short} - {value} {unit}"
    if style == "bracket":
        return f"{label} {value} {unit} ({rng})" if rng else f"{label} {value} {unit}"
    if style == "tworow":
        return f"{label}\n{value} {unit} {rng}".rstrip()
    if style == "tabs":
        return f"{label}\t{value}\t{unit}\t{rng}".rstrip()
    if style == "toword":
        return f"{label} {value} {unit} ({rng})"
    if style == "parenunit":
        return f"{label} ({unit})  {value}  {rng}".rstrip()
    return f"{label}   {value} {unit}"  # noranges


def add_labs(
    c: Case, doc_id: str, style: str, rows: list[tuple[str, str]], when: str, *, age_sex: str = "38 Y / M",
    fasting: bool = True, extra: list[str] | None = None, qual: list[str] | None = None, skip: set[str] | None = None,
    corrupt: set[str] | None = None, kit: bool = False, comment: bool = False, rng: random.Random | None = None,
) -> None:
    """rows: (analyte key, 'normal'|'high'|'low'). Writes the lab document, the good extraction and the expected."""
    r = rng or random.Random(0)
    lines = [f"{['Prime Care Diagnostics','City Path Labs','Metro Look-alike Diagnostics','Apollo-style Clinical Lab','Sunrise Local Lab'][r.randrange(5)]}",
             f"Patient Name: Mr. TEST PATIENT", f"Age/Sex: {age_sex}", f"Sample collected: {when}", f"Report date: {when}"]
    if style == "drlal":
        lines.append("Test Name                          Result  Flag Unit         Biological Reference Interval")
    elif style in ("thyrocare", "metropolis"):
        lines.append("Test Name | Result | Unit | Biological Reference Interval")
    facts: list[tuple[dict[str, Any], str]] = []
    for i, (key, state) in enumerate(rows):
        a = A[key]
        label = a["names"][r.randrange(len(a["names"]))]
        unit, scale, lo, hi, dec = a["units"][r.randrange(len(a["units"]))]
        if style == "local":
            label = a["names"][0].split("(")[-1].strip(")") if len(a["names"][0]) > 18 else a["names"][0]
        if key in ("fbs", "ppbs") and not fasting:
            label = a["names"][0]
        v = pick_value(lo, hi, state, dec)
        shown = num(v, dec)
        printed = style != "noranges"
        rtxt = rng_print(lo, hi, dec, i) if printed else ""
        if style == "toword" and printed and lo is not None:
            rtxt = f"{num(lo, dec)} to {num(hi, dec)}"
        flag = {"high": "H", "low": "L"}.get(state, "") if style in ("drlal", "metropolis") else ""
        line = lab_line(style, label, shown, unit, rtxt, flag, i)
        lines.append(line)
        if key in (skip or set()):
            c.noise.append(f"skipped:{key}")
        else:
            val = shown if corrupt is None or key not in corrupt else num(v * 1.9 + 7, dec)
            f = c.fact(doc_id, "lab_result", label, line.strip(), value=val, unit=unit, date=when_iso(when))
            facts.append((f, key))
            if corrupt and key in corrupt:
                c.noise.append(f"misread:{key}")
                c.exp["unreadable_labs"].append(label)
        # expected: from the numbers the text was printed from
        if printed:
            elo, ehi = lo, hi
        else:
            ulo, uhi = usual_range(key, age_sex)
            if scale != 1:  # the usual range in the unit this report prints (lakh, thousands, mmol/L ...)
                ulo, uhi = round(ulo * scale, 6), round(uhi * scale, 6)
            elo, ehi = ulo, uhi
        status = "normal"
        if ehi is not None and v > ehi:
            status = "high"
        if elo is not None and v < elo:
            status = "low"
        # a fasting-dependent glucose without context is not classified
        classifiable = not (key in ("fbs", "ppbs") and not fasting and style != "noranges" and False)
        c.exp["labs"].append(
            {"name": label_display(label), "value": v, "unit": unit, "low": elo, "high": ehi, "status": status,
             "range_source": "printed" if printed else "usual", "key": key,
             "allow_unreadable": bool(corrupt and key in corrupt), "classifiable": classifiable}
        )
    for qk in qual or []:
        label, val, word, cut = QUAL[qk]
        line = f"{label} {val} ({cut}) {word.upper()}" if cut else f"{label}: {val}"
        lines.append(line)
        c.fact(doc_id, "lab_result", label, line, value=val, date=when_iso(when))
        c.exp["labs"].append({"name": label_display(label), "value": None, "value_text": val, "unit": None, "low": None, "high": 0.9 if cut else None,
                              "status": "normal" if word == "negative" else "high", "range_source": "printed" if cut else "none",
                              "key": qk, "allow_unreadable": False, "classifiable": True, "qualitative": word})
    if kit:
        lines.append("Internal control line: Valid")
        c.fact(doc_id, "lab_result", "Internal control line", "Internal control line: Valid", value="Valid", date=when_iso(when))
        c.exp["hidden_lines"].append("Internal control line")
        c.noise.append("kit_line")
    if comment:
        lines.append("Note: Results should be correlated clinically and may vary with the method used.")
    lines += extra or []
    c.doc(doc_id, "lab", "\n".join(lines) + "\n")


SEX_USUAL = {  # (male, female) usual ranges where they differ
    "hb": ((13.0, 17.0), (12.0, 15.5)), "pcv": ((40, 50), (36, 46)), "rbc": ((4.5e6, 5.5e6), (4.0e6, 5.0e6)),
    "esr": ((0, 15), (0, 20)), "creat": ((0.7, 1.3), (0.6, 1.1)), "alt": ((7, 55), (7, 45)),
}
CHILD_USUAL = {"hb": (11.0, 14.0), "tlc": (5500, 15500), "crp": (0, 6)}


def usual_range(key: str, age_sex: str) -> tuple[float, float]:
    """The reviewed usual range for this person (typed here separately from the registry, on purpose)."""
    age = float(age_sex.split()[0])
    if age < 18 and key in CHILD_USUAL:
        return CHILD_USUAL[key]
    if key in SEX_USUAL:
        return SEX_USUAL[key][0 if age_sex.rstrip().endswith("M") else 1]
    lo, hi = A[key]["usual"]
    return lo, hi


def label_display(label: str) -> str:
    """How the report names a test: the abbreviation in brackets when the name has one."""
    n = label.strip()
    if n.endswith(")") and "(" in n:
        inner = n[n.rindex("(") + 1 : -1].strip()
        if 2 <= len(inner) <= 8 and inner.replace("-", "").isalnum():
            return inner
    return n


def when_iso(when: str) -> str:
    return date.fromisoformat(when).isoformat() if "-" in when else when


# ── prescriptions ─────────────────────────────────────────────────────────────────────────────────────
MEDS: dict[str, dict[str, Any]] = {
    "paracetamol": {"forms": ["Tab", "T."], "print": ["Paracetamol", "Dolo", "Crocin"], "dose": ("650", "mg"), "purpose": "fever", "gen": "Paracetamol"},
    "azithro": {"forms": ["Tab"], "print": ["Azithromycin", "Azee"], "dose": ("500", "mg"), "purpose": "antibiotic", "gen": "Azithromycin"},
    "cetirizine": {"forms": ["Tab"], "print": ["Cetirizine", "Cetzine"], "dose": ("10", "mg"), "purpose": "runny nose", "gen": "Cetirizine"},
    "dextro": {"forms": ["Syp"], "print": ["Dextromethorphan"], "dose": ("10", "ml"), "purpose": "cough suppressant", "gen": "Dextromethorphan"},
    "povidone": {"forms": [""], "print": ["Povidone iodine gargle", "Betadine gargle"], "dose": (None, None), "purpose": "antiseptic", "gen": "Povidone-iodine"},
    "pan": {"forms": ["Tab", "T."], "print": ["Pantoprazole", "Pan"], "dose": ("40", "mg"), "purpose": "acid", "gen": "Pantoprazole"},
    "metformin": {"forms": ["Tab"], "print": ["Metformin", "Glycomet"], "dose": ("500", "mg"), "purpose": "sugar", "gen": "Metformin"},
    "amlodipine": {"forms": ["Tab"], "print": ["Amlodipine", "Amlong"], "dose": ("5", "mg"), "purpose": "blood pressure", "gen": "Amlodipine"},
    "atorva": {"forms": ["Tab"], "print": ["Atorvastatin", "Atorva"], "dose": ("10", "mg"), "purpose": "cholesterol", "gen": "Atorvastatin"},
    "levothyroxine": {"forms": ["Tab"], "print": ["Levothyroxine", "Eltroxin"], "dose": ("50", "mcg"), "purpose": "thyroid", "gen": "Levothyroxine"},
    "aspirin": {"forms": ["Tab"], "print": ["Aspirin", "Ecosprin"], "dose": ("75", "mg"), "purpose": "clot", "gen": "Aspirin"},
    "ibuprofen": {"forms": ["Tab"], "print": ["Ibuprofen", "Brufen"], "dose": ("400", "mg"), "purpose": "pain", "gen": "Ibuprofen"},
    "diclofenac": {"forms": ["Tab"], "print": ["Diclofenac", "Voveran"], "dose": ("50", "mg"), "purpose": "pain", "gen": "Diclofenac"},
    "amox": {"forms": ["Cap", "Tab"], "print": ["Amoxicillin", "Mox"], "dose": ("500", "mg"), "purpose": "antibiotic", "gen": "Amoxicillin"},
    "ors": {"forms": [""], "print": ["ORS"], "dose": (None, None), "purpose": "water and salts", "gen": "ORS"},
    "folic": {"forms": ["Tab"], "print": ["Folic acid"], "dose": ("5", "mg"), "purpose": "vitamin", "gen": "Folic acid"},
    "clobetasol": {"forms": [""], "print": ["Clobetasol cream"], "dose": (None, None), "purpose": "skin", "gen": "Clobetasol"},
    "ondansetron": {"forms": ["Tab"], "print": ["Ondansetron", "Ondem"], "dose": ("4", "mg"), "purpose": "sickness", "gen": "Ondansetron"},
}
FREQ = {  # printed form -> doses per day
    "1-0-1": 2, "1-1-1": 3, "0-0-1": 1, "1-0-0": 1, "OD": 1, "BD": 2, "TDS": 3, "HS": 1, "QID": 4,
    "twice daily": 2, "once daily": 1, "three times a day": 3,
}
DUR = [("{n} days", lambda n: n), ("x {n}d", lambda n: n), ("x {n}/7", lambda n: n), ("for {n} days", lambda n: n), ("{n} weeks", lambda n: n * 7)]


TYPOS = {"Paracetamol": "Paracetmol", "Azithromycin": "Azithromicin", "Cetirizine": "Cetrizine", "Amoxicillin": "Amoxycillin", "Pantoprazole": "Pantaprazole"}


def add_rx(
    c: Case, doc_id: str, meds: list[tuple[str, str, int | None]], when: str, layout: int, *, illegible: int = 0,
    skip: set[str] | None = None, rng: random.Random | None = None, date_text: str | None = None, typo: bool = False,
) -> None:
    """meds: (med key, frequency as printed, days or None). layout picks the printing style."""
    r = rng or random.Random(layout)
    lines = ["Prescription", "Patient name: Test Patient", f"Date: {date_text or when}", "Diagnosis: see notes"]
    for i, (mk, freq, days) in enumerate(meds, start=1):
        m = MEDS[mk]
        form = m["forms"][r.randrange(len(m["forms"]))]
        name = m["print"][r.randrange(len(m["print"]))]
        if typo:
            name = TYPOS.get(name, name)
        dn, du = m["dose"]
        if name in ("Dolo", "Pan", "Crocin") and dn:
            dose_txt, dose_exp = (f" {dn}" if name != "Pan" else " 40"), f"{dn}"
        else:
            dose_txt = (f" {dn}{du}" if typo else f" {dn} {du}") if dn else ""
            dose_exp = f"{dn} {du}" if dn else None
        dur_txt = ""
        if days:
            options = [("{n} days", days), ("x {n}d", days), ("for {n} days", days)]
            if days <= 14:
                options.append(("x {n}/7", days))
            if days % 7 == 0:
                options.append(("{n} weeks", days // 7))
            pat, shown_n = options[(layout + i) % len(options)]
            dur_txt = pat.format(n=shown_n)
        head = f"{form} " if form else ""
        if layout % 4 == 0:
            line = f"{i}) {head}{name}{dose_txt} {freq} {dur_txt}".strip()
        elif layout % 4 == 1:
            line = f"Medicine {i}: {head}{name}{dose_txt} | {freq} | {dur_txt}".strip(" |")
        elif layout % 4 == 2:
            line = f"{head}{name}{dose_txt}  {freq}  {dur_txt}".strip()
        else:
            line = f"{i}. {head}{name}{dose_txt} - {freq} - {dur_txt}".strip(" -")
        lines.append(re_space(line))
        if mk in (skip or set()):
            c.noise.append(f"skipped:{mk}")
        else:
            c.fact(doc_id, "medication", name,
                   re_space(line), value=dn if not name.endswith("gargle") else None, unit=du, date=when_iso(when))
        end = (date.fromisoformat(when_iso(when)) + timedelta(days=days - 1)).isoformat() if days and date_text is None else None
        c.exp["medicines"].append({"name": name, "generic": m["gen"], "dose": dose_exp, "per_day": FREQ.get(freq), "days": days,
                                   "purpose_contains": m["purpose"], "course_end": end, "key": mk})
    for _ in range(illegible):
        line = f"Medicine {len(meds) + 1}: Syp ........ (illegible)"
        lines.append(line)
        c.fact(doc_id, "medication", "UNREADABLE", line, confidence=0.1)
        c.exp["notes_contain"].append("could not be read clearly")
    lines.append("Follow-up: Review after 5 days if symptoms persist")
    c.doc(doc_id, "prescription", "\n".join(lines) + "\n")


def re_space(s: str) -> str:
    return " ".join(s.split())


# ── symptoms (the person's own words) ──────────────────────────────────────────────────────────────────
SYMPTOMS = {
    "fever": [("My fever comes and goes.", "comes and goes"), ("I have had an intermittent fever.", "intermittent"), ("I have fever since 5 days.", None)],
    "cough": [("My cough is persistent and it affects my sleep.", "persistent"), ("I have a dry cough since 3 days.", None)],
    "headache": [("I get a headache occasionally.", "occasional"), ("I have a headache since 2 days.", None)],
    "sleep_trouble": [("I sleep badly.", None)],
    "sore_throat": [("I have a sore throat.", None)],
    "vomiting": [("I had vomiting since yesterday.", None)],
    "diarrhoea": [("I have loose motions since 2 days.", None)],
    "burning_urine": [("I have burning while passing urine.", None)],
    "chest_pain": [("I have chest pain on exertion.", "on exertion")],
    "breathless": [("I feel breathless while climbing stairs.", None)],
    "frequent_urine": [("I pass urine frequently.", None)],
    "thirst": [("I feel very thirsty.", None)],
    "rash": [("I have an itchy rash since 4 days.", None)],
    "low_appetite": [("My appetite is low.", None)],
}


def say_symptoms(c: Case, keys: list[str], r: random.Random) -> None:
    parts = []
    for k in keys:
        sentence, how = SYMPTOMS[k][r.randrange(len(SYMPTOMS[k]))]
        parts.append(sentence)
        days = None
        import re

        m = re.search(r"since (\d+) days", sentence)
        if m:
            days = int(m.group(1))
        elif "since yesterday" in sentence:
            days = 1
        c.exp["symptoms"].append({"key": k, "how": how, "days": days})
        if "itchy" in sentence:
            c.exp["symptoms"].append({"key": "itching", "how": None, "days": None})
    c.own = " ".join(parts)


FORBIDDEN_BY_TYPE = {
    "infection": ["\\becg\\b", "chest pain", "both head", "neurolog"],
    "injury": ["\\becg\\b", "both head"],
    "long_term": ["both head"],
    "pregnancy": ["both head", "\\becg\\b"],
    "heart": ["both head"],
    "child": ["\\becg\\b", "both head"],
    "skin": ["\\becg\\b", "both head", "chest pain"],
    "post_surgery": ["both head"],
}
COND_OK = {
    "infection": ["infection", "viral", "flu", "dengue", "sinus", "throat", "bronch", "cold", "gastro", "urinary", "typhoid", "malaria"],
    "injury": ["fracture", "broken", "bone", "sprain", "injur", "healing"],
    "long_term": ["diabetes", "sugar", "blood pressure", "thyroid", "cholesterol", "kidney", "liver", "hypertension", "heart"],
    "pregnancy": ["pregnan", "anaemia", "antenatal", "diabetes", "blood pressure"],
    "heart": ["heart", "angina", "cardiac", "blood pressure", "cholesterol", "muscle", "acid", "reflux"],
    "child": ["infection", "viral", "gastro", "stomach", "cold", "fever", "dehydration", "throat", "ear"],
    "skin": ["skin", "allerg", "eczema", "dermatitis", "rash", "fungal", "urticaria", "infection"],
    "post_surgery": ["surgery", "wound", "infection", "recovery", "healing"],
}


def finish(c: Case, types: list[str]) -> Case:
    c.exp["forbidden"] = sorted({p for t in types for p in FORBIDDEN_BY_TYPE.get(t, [])})
    c.exp["conditions_ok"] = sorted({w for t in types for w in COND_OK.get(t, [])})
    labs = c.exp["labs"]
    judged = [x for x in labs if x["classifiable"]]
    c.exp["counts"] = {
        "medicines": len({m["name"] for m in c.exp["medicines"]}) or None,
        "results": len([x for x in judged if not x["allow_unreadable"]]) or None,
        "results_attention": len([x for x in judged if x["status"] != "normal" and not x["allow_unreadable"]]),
    }
    c.exp["timeline"] = {
        "course_ends": {m["name"]: m["course_end"] for m in c.exp["medicines"]},
        "symptom_days": {x["key"]: x["days"] for x in c.exp["symptoms"] if x["days"] is not None},
    }
    c.exp["questions"]["any_words"] = ["doctor", "medicine", "test", "treatment", "symptom", "result", "scan", "repeat", "course", "warning", "pain", "fever", "sugar", "pressure"]
    return c


# ── scenarios ─────────────────────────────────────────────────────────────────────────────────────────
def build() -> list[Case]:
    cases: list[Case] = []
    n = [0]

    def new(prefix: str, kind: str, types: list[str]) -> tuple[Case, random.Random]:
        n[0] += 1
        cid = f"GOLD-{prefix}-{n[0]:03d}"
        return Case(cid, kind, types), random.Random(n[0] * 7919)

    # 1. fever / infection workups in every lab layout (8 styles x 3 variants)
    fever_panels = [
        ([("hb", "normal"), ("tlc", "high"), ("plt", "low"), ("neut", "normal"), ("lymph", "normal"), ("esr", "high"), ("crp", "high")], ["ns1"]),
        ([("hb", "low"), ("tlc", "normal"), ("plt", "normal"), ("pcv", "normal"), ("mcv", "normal"), ("crp", "high")], ["ns1i"]),
        ([("hb", "normal"), ("tlc", "high"), ("plt", "normal"), ("rbc", "normal"), ("esr", "normal")], ["mp"]),
    ]
    for style in STYLES:
        for v, (rows, qual) in enumerate(fever_panels):
            c, r = new("INF", "lab_layout", ["infection"])
            add_labs(c, "lab_1", style, rows, "2026-10-08", qual=qual, comment=v == 1, kit=v == 2, rng=r)
            add_rx(c, "rx_1", [("paracetamol", "1-1-1", 5), ("cetirizine", "0-0-1", 5)] + ([("azithro", "1-0-0", 3)] if v else []), "2026-10-08", r.randrange(4), rng=r)
            say_symptoms(c, ["fever", "cough"] + (["headache"] if v == 1 else []) + (["sleep_trouble"] if v == 2 else []), r)
            cases.append(finish(c, ["infection"]))

    # 2. diabetes, mg/dL and mmol/L, HbA1c
    for i in range(10):
        c, r = new("DM", "diabetes", ["long_term"])
        style = STYLES[i % len(STYLES)]
        rows = [("fbs", ["high", "normal", "high"][i % 3]), ("ppbs", "high"), ("hba1c", ["high", "high", "normal"][i % 3]), ("creat", "normal"), ("chol", ["high", "normal"][i % 2])]
        add_labs(c, "lab_1", style, rows, "2026-10-01", age_sex="52 Y / M", comment=i % 2 == 0, rng=r)
        add_rx(c, "rx_1", [("metformin", "1-0-1", None if i % 5 == 4 else 30), ("atorva", "0-0-1", 30)], "2026-10-01", i, rng=r)
        say_symptoms(c, ["frequent_urine", "thirst"], r)
        cases.append(finish(c, ["long_term"]))

    # 3. thyroid, lipid / BP, kidney / liver
    for i in range(6):
        c, r = new("THY", "thyroid", ["long_term"])
        add_labs(c, "lab_1", STYLES[(i + 2) % len(STYLES)], [("tsh", ["high", "low", "normal"][i % 3]), ("ft4", "normal")], "2026-09-20", age_sex="34 Y / F", rng=r)
        add_rx(c, "rx_1", [("levothyroxine", "OD", 90)], "2026-09-20", i, rng=r)
        cases.append(finish(c, ["long_term"]))
    for i in range(6):
        c, r = new("BP", "bp_lipid", ["long_term", "heart"])
        add_labs(c, "lab_1", STYLES[(i + 4) % len(STYLES)], [("chol", "high"), ("ldl", "high"), ("tg", ["high", "normal"][i % 2]), ("k", "normal"), ("na", "normal")], "2026-09-25", age_sex="58 Y / M", rng=r)
        add_rx(c, "rx_1", [("amlodipine", "OD", 30), ("atorva", "HS", 30), ("aspirin", "OD", 30)], "2026-09-25", i, rng=r)
        cases.append(finish(c, ["long_term", "heart"]))
    for i in range(6):
        c, r = new("KL", "kidney_liver", ["long_term", "general"])
        add_labs(c, "lab_1", STYLES[(i + 1) % len(STYLES)], [("creat", ["high", "normal", "high"][i % 3]), ("urea", "high"), ("alt", ["high", "normal"][i % 2]), ("ast", "normal"), ("bil", "normal"), ("k", "normal")], "2026-09-18", age_sex="61 Y / M", rng=r)
        add_rx(c, "rx_1", [("pan", "OD", 14)], "2026-09-18", i, rng=r)
        cases.append(finish(c, ["long_term", "general"]))

    # 4. pregnancy
    for i in range(6):
        c, r = new("PRG", "pregnancy", ["pregnancy"])
        add_labs(c, "lab_1", STYLES[i % len(STYLES)], [("hb", ["low", "normal"][i % 2]), ("tsh", "normal"), ("fbs", "normal")], "2026-09-30", age_sex="27 Y / F", qual=["hcg"] if i < 2 else [], rng=r)
        add_rx(c, "rx_1", [("folic", "OD", 30)], "2026-09-30", i, rng=r)
        c.doc("usg_1", "imaging_report", "Obstetric ultrasound\nDate: 30 Sep 2026\nSingle live intrauterine fetus. Gestational age 12 weeks 2 days. LMP: 05 Jul 2026. EDD: 11 Apr 2027.\nImpression: Normal early pregnancy scan.\n")
        c.exp["imaging"].append({"modality": "ultrasound", "date": "2026-09-30"})
        cases.append(finish(c, ["pregnancy"]))

    # 5. heart: ECG + troponin
    for i in range(6):
        c, r = new("HRT", "heart", ["heart", "long_term"])
        add_labs(c, "lab_1", STYLES[(i + 3) % len(STYLES)], [("trop", ["normal", "high"][i % 2]), ("chol", "high"), ("ldl", "high")], "2026-10-05", age_sex="55 Y / M", rng=r)
        c.doc("ecg_1", "imaging_report", "ECG report\nDate: 05 Oct 2026\nRate 82 bpm. Sinus rhythm. Minor ST-T changes in lateral leads.\nImpression: Non-specific ST-T changes. Clinical correlation advised.\n")
        c.exp["imaging"].append({"modality": "ECG", "date": "2026-10-05"})
        add_rx(c, "rx_1", [("aspirin", "OD", 30), ("atorva", "HS", 30), ("pan", "OD", 14)], "2026-10-05", i, rng=r)
        say_symptoms(c, ["chest_pain", "breathless"], r)
        cases.append(finish(c, ["heart", "long_term"]))

    # 6. a child's illness (syrup doses in ml, ORS)
    for i in range(8):
        c, r = new("KID", "child", ["child", "infection"])
        add_labs(c, "lab_1", STYLES[i % len(STYLES)], [("hb", "normal"), ("tlc", ["high", "normal"][i % 2]), ("crp", ["high", "normal"][i % 2])], "2026-10-09", age_sex="4 Y / M", rng=r)
        add_rx(c, "rx_1", [("paracetamol", "TDS", 3), ("ors", "after each loose motion", None)] + ([("ondansetron", "BD", 2)] if i % 2 else []), "2026-10-09", i, rng=r)
        say_symptoms(c, ["fever", "diarrhoea"] + (["vomiting"] if i % 2 else []), r)
        cases.append(finish(c, ["child", "infection"]))

    # 7. skin (no labs)
    for i in range(6):
        c, r = new("SKN", "skin", ["skin"])
        add_rx(c, "rx_1", [("clobetasol", "BD", 7), ("cetirizine", "HS", 7)], "2026-10-07", i, rng=r)
        say_symptoms(c, ["rash"], r)
        cases.append(finish(c, ["skin"]))

    # 8. injury with an X-ray report
    for i in range(8):
        c, r = new("INJ", "injury", ["injury"])
        side = ["right", "left"][i % 2]
        part = ["wrist", "ankle", "finger", "forearm"][i % 4]
        c.doc("xr_1", "imaging_report", f"X-ray {side} {part}\nDate: 0{(i % 5) + 1} Oct 2026\nTwo views.\nFindings: Undisplaced fracture of the {part}, {side} side. No dislocation.\nImpression: Fracture of the {side} {part}.\n")
        c.exp["imaging"].append({"modality": "X-ray", "date": f"2026-10-0{(i % 5) + 1}"})
        c.fact("xr_1", "diagnosis", f"Fracture of the {side} {part}", f"Impression: Fracture of the {side} {part}.", date=f"2026-10-0{(i % 5) + 1}")
        add_rx(c, "rx_1", [("diclofenac", "BD", 5), ("pan", "OD", 5)], f"2026-10-0{(i % 5) + 1}", i, rng=r)
        c.own = f"I fell and hurt my {side} {part} five days ago."
        cases.append(finish(c, ["injury"]))

    # 9. post-surgery discharge summaries
    for i in range(6):
        c, r = new("DIS", "discharge", ["post_surgery"])
        c.doc("dis_1", "discharge", f"Discharge Summary\nPatient Name: Test Patient\nDate of admission: 0{i + 1} Oct 2026\nDate of discharge: 0{i + 3} Oct 2026\nDiagnosis: Acute appendicitis\nProcedure: Laparoscopic appendectomy done on 0{i + 1} Oct 2026\nCondition at discharge: Stable. Wound clean and dry.\nAdvice: Keep the wound dry. Review in 7 days for suture removal.\n")
        c.fact("dis_1", "diagnosis", "Acute appendicitis", "Diagnosis: Acute appendicitis", date=f"2026-10-0{i + 1}")
        c.fact("dis_1", "procedure", "Laparoscopic appendectomy", f"Procedure: Laparoscopic appendectomy done on 0{i + 1} Oct 2026", date=f"2026-10-0{i + 1}")
        add_rx(c, "rx_1", [("amox", "BD", 5), ("diclofenac", "BD", 3), ("pan", "OD", 5)], f"2026-10-0{i + 3}", i, rng=r)
        cases.append(finish(c, ["post_surgery"]))

    # 10. urinary infection with urine tests
    for i in range(5):
        c, r = new("UTI", "urine", ["infection"])
        add_labs(c, "lab_1", STYLES[i % len(STYLES)], [("tlc", "high"), ("crp", "high")], "2026-10-06", age_sex="31 Y / F", rng=r)
        add_rx(c, "rx_1", [("amox", "BD", 5), ("paracetamol", "TDS", 3)], "2026-10-06", i, rng=r)
        say_symptoms(c, ["burning_urine", "fever"], r)
        cases.append(finish(c, ["infection"]))

    # 11. prescription shorthand only
    shorthand = [("OD", 1), ("BD", 2), ("TDS", 3), ("HS", 1), ("QID", 4), ("1-0-1", 2), ("0-0-1", 1), ("1-1-1", 3), ("twice daily", 2), ("once daily", 1), ("three times a day", 3), ("BD", 2)]
    for i, (f, _) in enumerate(shorthand):
        c, r = new("RX", "rx_shorthand", ["infection"])
        add_rx(c, "rx_1", [("paracetamol", f, 3 + i % 5), ("amox", "BD", 5), ("pan", "OD", 7 if i % 2 else 5)], "2026-10-09", i, rng=r)
        say_symptoms(c, ["fever", "sore_throat"], r)
        cases.append(finish(c, ["infection"]))

    # 12. the five-medicine fever case, the dextromethorphan and povidone cases
    for i in range(4):
        c, r = new("FIVE", "rx_five", ["infection"])
        add_labs(c, "lab_1", STYLES[i], [("hb", "normal"), ("tlc", "high"), ("crp", "high")], "2026-10-10", kit=True, comment=True, rng=r)
        add_rx(c, "rx_1", [("paracetamol", "1-1-1", 5), ("dextro", "TDS", 5), ("povidone", "TDS", 5), ("cetirizine", "0-0-1", 5), ("azithro", "OD", 3)], "2026-10-10", i, rng=r)
        say_symptoms(c, ["fever", "cough", "headache", "sleep_trouble"], r)
        cases.append(finish(c, ["infection"]))

    # 13. noisy extraction: a skipped result, a misread number, a kit line, an invented result
    for i, mode in enumerate(["skip", "skip", "misread", "misread", "kit", "kit", "invent", "invent", "skip_rx", "mixed", "mixed", "mixed"]):
        c, r = new("NZ", "noisy_" + mode, ["infection"])
        rows = [("hb", "normal"), ("tlc", "high"), ("plt", "low"), ("crp", "high"), ("esr", "high")]
        add_labs(c, "lab_1", STYLES[i % len(STYLES)], rows, "2026-10-08",
                 skip={"crp"} if mode in ("skip", "mixed") else None,
                 corrupt={"tlc"} if mode in ("misread", "mixed") else None, kit=mode in ("kit", "mixed"), rng=r)
        if mode in ("invent", "mixed"):
            c.fact("lab_1", "lab_result", "Ferritin", "Ferritin 999 ng/mL", value="999", unit="ng/mL", date="2026-10-08")
            c.exp["dropped"].append("Ferritin")
            c.noise.append("invented:ferritin")
        add_rx(c, "rx_1", [("paracetamol", "1-1-1", 5), ("azithro", "OD", 3), ("cetirizine", "HS", 5)], "2026-10-08", i, skip={"azithro"} if mode in ("skip_rx", "mixed") else None, rng=r)
        say_symptoms(c, ["fever", "cough"], r)
        cases.append(finish(c, ["infection"]))

    # 13b. layouts and spellings that are harder to read: two-row, tab-separated, "to" ranges, unit in brackets, typos
    for i, style in enumerate(STYLES_ADV * 3):
        c, r = new("ADV", "adversarial_" + style, ["infection"])
        rows = [("hb", "low"), ("tlc", "high"), ("plt", "normal"), ("crp", "high"), ("esr", "normal")]
        add_labs(c, "lab_1", style, rows, "2026-10-08", comment=i % 2 == 0, rng=r)
        add_rx(c, "rx_1", [("paracetamol", "1-0-1", 5), ("azithro", "OD", 3), ("pan", "BD", 5)], "2026-10-08", i, typo=i % 3 == 0, rng=r)
        say_symptoms(c, ["fever", "sore_throat"], r)
        cases.append(finish(c, ["infection"]))
    for i in range(6):
        c, r = new("TYP", "adversarial_typo", ["infection"])
        add_rx(c, "rx_1", [("paracetamol", "TDS", 5), ("azithro", "OD", 3), ("cetirizine", "HS", 5), ("amox", "BD", 5)], "2026-10-08", i, typo=True, rng=r)
        say_symptoms(c, ["fever", "cough"], r)
        cases.append(finish(c, ["infection"]))

    # 14. poor quality and missing information
    for i in range(4):  # an illegible line, a blurred photo
        c, r = new("PQ", "poor_quality", ["infection"])
        add_rx(c, "rx_1", [("paracetamol", "TDS", 5), ("cetirizine", "HS", 5)], "2026-10-09", i, illegible=1, rng=r)
        say_symptoms(c, ["fever"], r)
        cases.append(finish(c, ["infection"]))
    for i in range(4):  # missing duration, no range printed, ambiguous date, no unit
        c, r = new("MISS", "missing_info", ["infection"])
        rows = [("hb", "low"), ("tlc", "normal"), ("crp", "high")]
        add_labs(c, "lab_1", "noranges", rows, "2026-10-09", rng=r)
        add_rx(c, "rx_1", [("paracetamol", "TDS", None), ("azithro", "OD", None)], "2026-10-09", i, date_text="05/04/2026" if i % 2 else None, rng=r)
        say_symptoms(c, ["fever", "low_appetite"], r)
        cases.append(finish(c, ["infection"]))
    return cases


def main() -> None:
    if ROOT.exists():
        for p in ROOT.glob("*/*.json"):
            p.unlink()
        for d in ROOT.iterdir():
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
    cases = build()
    for c in cases:
        c.write()
    print(len(cases), "gold cases written to", ROOT)


if __name__ == "__main__":
    main()
