"""Analyte names and unit normalisation (code only, no model)."""
from __future__ import annotations

import re

# canonical key -> (synonyms, canonical unit, {unit_key: (factor, offset)} converting TO canonical)
_ANALYTES: dict[str, tuple[list[str], str, dict[str, tuple[float, float]]]] = {
    "hemoglobin": (["hemoglobin", "haemoglobin", "hb", "hgb"], "g/dL", {"g/l": (0.1, 0.0)}),
    "glucose": (
        ["glucose", "blood sugar", "blood glucose", "fasting glucose", "fasting blood sugar", "fbs",
         "random blood sugar", "rbs", "ppbs", "random glucose", "plasma glucose", "grbs", "cbg", "hgt", "dextro"],
        "mg/dL", {"mmol/l": (18.016, 0.0)}),
    "creatinine": (["creatinine", "serum creatinine", "s. creatinine"], "mg/dL", {"umol/l": (1 / 88.4, 0.0)}),
    "potassium": (["potassium", "serum potassium", "k+", "s. potassium"], "mmol/L", {"meq/l": (1.0, 0.0)}),
    "sodium": (["sodium", "serum sodium", "na+", "s. sodium"], "mmol/L", {"meq/l": (1.0, 0.0)}),
    "hba1c": (["hba1c", "glycated hemoglobin", "glycosylated hemoglobin", "a1c"], "%",
              {"mmol/mol": (1 / 10.929, 2.15)}),
    "cholesterol_total": (["total cholesterol", "cholesterol total", "cholesterol"], "mg/dL",
                          {"mmol/l": (38.67, 0.0)}),
    "ldl": (["ldl", "ldl cholesterol", "ldl-c"], "mg/dL", {"mmol/l": (38.67, 0.0)}),
    "tsh": (["tsh", "thyroid stimulating hormone"], "mIU/L", {"uiu/ml": (1.0, 0.0), "miu/l": (1.0, 0.0)}),
    "platelets": (["platelets", "platelet count", "plt"], "10^3/uL",
                  {"lakh/cumm": (100.0, 0.0), "lakhs/cumm": (100.0, 0.0), "/cumm": (0.001, 0.0)}),
    "wbc": (["wbc", "white blood cells", "total leucocyte count", "tlc", "leukocytes"], "10^3/uL",
            {"/cumm": (0.001, 0.0)}),
    "urea": (["urea", "blood urea", "serum urea"], "mg/dL", {"mmol/l": (6.006, 0.0)}),
    "egfr": (["egfr", "estimated gfr"], "mL/min/1.73m2", {}),
    "alt": (["alt", "sgpt", "alanine aminotransferase"], "U/L", {"iu/l": (1.0, 0.0)}),
    "ast": (["ast", "sgot", "aspartate aminotransferase"], "U/L", {"iu/l": (1.0, 0.0)}),
    "bilirubin_total": (["total bilirubin", "bilirubin total", "bilirubin"], "mg/dL", {"umol/l": (1 / 17.1, 0.0)}),
    "calcium": (["calcium", "serum calcium"], "mg/dL", {"mmol/l": (4.008, 0.0)}),
}

_SYN: dict[str, str] = {}
for _k, (_syns, _u, _c) in _ANALYTES.items():
    for _s in _syns:
        _SYN[_s] = _k
_SYN.update({"k": "potassium", "na": "sodium"})

_UNIT_CANON = {
    "mg/dl": "mg/dL", "g/dl": "g/dL", "gm/dl": "g/dL", "mg%": "mg/dL", "g/l": "g/L", "mmol/l": "mmol/L", "meq/l": "mEq/L", "umol/l": "umol/L",
    "%": "%", "iu/l": "IU/L", "u/l": "U/L", "miu/l": "mIU/L", "uiu/ml": "uIU/mL", "mmol/mol": "mmol/mol",
    "/cumm": "/cumm", "lakh/cumm": "lakh/cumm", "lakhs/cumm": "lakhs/cumm", "10^3/ul": "10^3/uL",
    "x10^3/ul": "10^3/uL", "10^9/l": "10^3/uL", "k/ul": "10^3/uL", "ng/ml": "ng/mL", "pg/ml": "pg/mL",
    "ml/min/1.73m2": "mL/min/1.73m2", "mmhg": "mmHg", "bpm": "bpm", "kg": "kg", "mg": "mg", "g": "g", "mcg": "mcg",
}

KNOWN_UNIT_TOKENS = sorted(set(_UNIT_CANON.values()) | {"mg/dl", "g/dl", "mmol/l"}, key=len, reverse=True)


def norm_unit_key(unit: str | None) -> str:
    if not unit:
        return ""
    return unit.strip().lower().replace("µ", "u").replace("μ", "u").replace(" ", "")


def normalise_unit(unit: str | None) -> str:
    if not unit:
        return ""
    k = norm_unit_key(unit)
    return _UNIT_CANON.get(k, unit.strip())


def canonical_name(name: str) -> str:
    n = re.sub(r"\s+", " ", name.strip().lower().rstrip(":"))
    n = re.sub(r"\s*\(.*?\)\s*", " ", n).strip()
    if n in _SYN:
        return _SYN[n]
    stripped = re.sub(r"\b(serum|plasma|fasting|random|level|s\.|p\.)\b", " ", n.replace(",", " "))
    stripped = re.sub(r"\s+", " ", stripped).strip()
    if stripped in _SYN:
        return _SYN[stripped]
    return re.sub(r"[^a-z0-9]+", "_", n).strip("_")


def canonical_unit(name: str) -> str | None:
    key = canonical_name(name)
    return _ANALYTES[key][1] if key in _ANALYTES else None


def to_float(s: str | float | int | None) -> float | None:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    m = re.search(r"-?\d+(?:\.\d+)?", str(s).replace(",", ""))
    return float(m.group()) if m else None


def convert(name: str, value: float, unit: str | None) -> tuple[float, str, bool]:
    """Return (value, unit, ok). ok False when the unit is unknown for a known analyte (not converted)."""
    key = canonical_name(name)
    if key not in _ANALYTES:
        return value, normalise_unit(unit), True
    _, cu, table = _ANALYTES[key]
    uk = norm_unit_key(unit)
    if not uk or _UNIT_CANON.get(uk, unit) == cu:
        return value, cu, True
    if uk in table:
        f, off = table[uk]
        return value * f + off, cu, True
    return value, normalise_unit(unit), False


def parse_range(rng: str | None) -> tuple[float | None, float | None]:
    if not rng:
        return None, None
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(-?\d+(?:\.\d+)?)", rng)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"<\s*=?\s*(\d+(?:\.\d+)?)", rng)
    if m:
        return None, float(m.group(1))
    m = re.search(r">\s*=?\s*(\d+(?:\.\d+)?)", rng)
    if m:
        return float(m.group(1)), None
    return None, None


def out_of_range(value: float | None, rng: str | None) -> str | None:
    """'high' / 'low' / None."""
    lo, hi = parse_range(rng)
    if value is None:
        return None
    if hi is not None and value > hi:
        return "high"
    if lo is not None and value < lo:
        return "low"
    return None
