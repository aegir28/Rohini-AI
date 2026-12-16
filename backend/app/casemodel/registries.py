"""Reviewed fact registries read by code: medicines (registry/medicines.yaml). Lab ranges, units, red flags and case
types live in their own loaders below. The model never decides what a medicine is for or what a range is."""

import difflib
import re
from functools import lru_cache
from typing import Any

from app.casemodel.glossary import RegistryError, _load, say
from app.casemodel.i18n import Say


def _alias_rx(name: str) -> re.Pattern[str]:
    """A written name matches with a space, a hyphen or nothing between its words ("povidone-iodine")."""
    words = [re.escape(w) for w in re.split(r"[\s\-]+", name.lower()) if w]
    return re.compile(r"(?<![a-z0-9])" + r"[\s\-]?".join(words) + r"(?![a-z])", re.I)


@lru_cache(maxsize=1)
def medicines() -> dict[str, Any]:
    data = _load("medicines.yaml")
    meds = data.get("medicines")
    if not isinstance(meds, dict) or not meds:
        raise RegistryError("registry_invalid:medicines.yaml")
    for key, entry in meds.items():
        try:
            names = [entry["generic"], *entry["brands"]]
            entry["_rx"] = [(_alias_rx(n), len(n)) for n in names]
            entry["purpose"]["en"], entry["watch"]["en"]
        except (KeyError, TypeError, re.error) as exc:
            raise RegistryError(f"registry_invalid:medicines.{key}") from exc
    return meds


@lru_cache(maxsize=1)
def _single_words() -> dict[str, dict[str, Any]]:
    """Every one-word generic or brand name (5+ letters) for matching a misspelt word read from a photo."""
    words: dict[str, dict[str, Any]] = {}
    for entry in medicines().values():
        for n in [entry["generic"], *entry["brands"]]:
            w = n.lower()
            if w.isalpha() and len(w) >= 5:
                words.setdefault(w, entry)
    return words


def medicine(name: str) -> dict[str, Any] | None:
    """The registry entry for a written medicine name (generic or brand): the longest alias that matches wins. A
    word that is one letter off a known name ("Paracetmol", a common photo-reading slip) matches too."""
    best: tuple[int, dict[str, Any]] | None = None
    text = name.lower()
    for entry in medicines().values():
        for rx, size in entry["_rx"]:
            if rx.search(text) and (best is None or size > best[0]):
                best = (size, entry)
    if best is not None:
        return best[1]
    words = _single_words()
    for token in re.findall(r"[a-z]{5,}", text):
        close = difflib.get_close_matches(token, list(words), n=1, cutoff=0.88)
        if close:
            return words[close[0]]
    return None


def medicine_purpose(entry: dict[str, Any]) -> Say:
    return say(entry["purpose"])


def medicine_watch(entry: dict[str, Any]) -> Say:
    return say(entry["watch"])


# ── urgent-help text and case-type rules ──────────────────────────────────────────────────────────────────
@lru_cache(maxsize=1)
def red_flags() -> dict[str, Any]:
    data = _load("red_flags.yaml")
    if not isinstance(data.get("default"), dict) or not isinstance(data.get("types"), dict):
        raise RegistryError("registry_invalid:red_flags.yaml")
    return data


@lru_cache(maxsize=1)
def case_types() -> dict[str, Any]:
    data = _load("case_types.yaml")
    types = data.get("types")
    if not isinstance(types, dict) or "general" not in types:
        raise RegistryError("registry_invalid:case_types.yaml")
    for key, entry in types.items():
        try:
            entry["_never_gap"] = [re.compile(p, re.I) for p in entry["never_gap"]]
        except (KeyError, TypeError, re.error) as exc:
            raise RegistryError(f"registry_invalid:case_types.{key}") from exc
    return types


def case_type(name: str) -> dict[str, Any]:
    found: dict[str, Any] = case_types().get(name) or case_types()["general"]
    return found


def urgent_signs(types: list[str]) -> list[str]:
    """The warning signs for these case types (the first type leads), without repeats; the default set otherwise."""
    flags = red_flags()
    signs: list[str] = []
    for t in types:
        key = case_type(t)["urgent"]
        entry = flags["types"].get(key) if key != "default" else flags["default"]
        for s in (entry or {}).get("signs", []):
            if s not in signs:
                signs.append(s)
    return signs or list(flags["default"]["signs"])


def urgent_extras(types: list[str]) -> list[str]:
    """Extra urgent-help sentences for these case types (for example the self-harm line for a mental-health case).

    Kept apart from `urgent_signs` so the report's cap on listed signs can never cut it off."""
    flags = red_flags()
    extras: list[str] = []
    for t in types:
        key = case_type(t)["urgent"]
        entry = flags["types"].get(key) if key != "default" else flags["default"]
        extra = (entry or {}).get("extra")
        if isinstance(extra, str) and extra and extra not in extras:
            extras.append(extra)
    return extras


def gap_is_relevant(types: list[str], text: str) -> bool:
    """False when the check is one this kind of case never raises (every type must block it to drop it)."""
    return not all(any(rx.search(text) for rx in case_type(t)["_never_gap"]) for t in (types or ["general"]))


# ── lab ranges and units ──────────────────────────────────────────────────────────────────────────────
@lru_cache(maxsize=1)
def lab_ranges() -> dict[str, Any]:
    data = _load("lab_ranges.yaml")
    an = data.get("analytes")
    if not isinstance(an, dict) or not an:
        raise RegistryError("registry_invalid:lab_ranges.yaml")
    for key, e in an.items():
        try:
            e["_rx"] = [
                (
                    re.compile(
                        r"(?<![a-z0-9])" + re.escape(s.lower()).replace(r"\ ", r"[\s\-]*") + r"(?![a-z0-9])",
                        re.I,
                    ),
                    len(s),
                )
                for s in e["synonyms"]
            ]
            float(
                e["adult"][next(iter(e["adult"]))][0]
                if e["adult"][next(iter(e["adult"]))][0] is not None
                else 0
            )
        except (KeyError, TypeError, ValueError, StopIteration, re.error) as exc:
            raise RegistryError(f"registry_invalid:lab_ranges.{key}") from exc
    return data


def lab_analyte(name: str) -> str | None:
    """The registry key of a written test name ("Hb", "Total Leucocyte Count (TLC)"): the longest synonym wins."""
    best: tuple[int, str] | None = None
    text = name.lower().replace(".", " ")  # "Abs. Lymphocytes"
    for key, e in lab_ranges()["analytes"].items():
        for rx, size in e["_rx"]:
            if rx.search(text) and (best is None or size > best[0]):
                best = (size, key)
    return best[1] if best else None


def usual_range(
    key: str, age_years: float | None = None, sex: str | None = None
) -> tuple[float | None, float | None, str, str] | None:
    """(low, high, unit, status) of the usual range. A child band is used under 18 when the age is known; with an
    unknown sex the widest adult range is used (never call a value abnormal because the wrong sex was assumed)."""
    e = lab_ranges()["analytes"].get(key)
    if e is None:
        return None
    if age_years is not None and age_years < 18:
        for band in e.get("child") or []:
            lo_age, hi_age = band["age"]
            if lo_age <= age_years < hi_age:
                lo, hi = band["range"]
                return lo, hi, e["unit"], e["status"]
        return None  # a child with no band for this test: no guessing with an adult range
    adult = e["adult"]
    s = (sex or "").lower()[:1]
    pick = adult.get({"m": "male", "f": "female"}.get(s, "all")) or adult.get("all")
    if pick is None:
        los = [r[0] for r in adult.values() if r[0] is not None]
        his = [r[1] for r in adult.values() if r[1] is not None]
        pick = [min(los) if len(los) == len(adult) else None, max(his) if len(his) == len(adult) else None]
    return pick[0], pick[1], e["unit"], e["status"]


@lru_cache(maxsize=1)
def units() -> dict[str, Any]:
    return _load("units.yaml")


def canonical_unit(unit: str | None) -> str | None:
    if not unit:
        return None
    key = re.sub(r"\s+", "", unit.lower().replace("μ", "µ"))
    return str(units()["aliases"].get(key, unit.strip()))


def convert(analyte: str, value: float, unit: str | None) -> float | None:
    """The value in the registry's unit for this analyte, or None when the unit is not one we convert."""
    e = lab_ranges()["analytes"].get(analyte)
    if e is None:
        return None
    u = canonical_unit(unit) or ""
    if not u or u.lower() == str(e["unit"]).lower():
        return value
    factor = (units()["conversions"].get(analyte) or {}).get(u)
    return value * float(factor) if factor else None


# ── the review area: every reviewable item and the status written in the repository ───────────────────────
def review_items() -> dict[str, list[dict[str, Any]]]:
    """Registry -> its items as {key, name, status, group, text}. `status` is what the committed YAML says; a doctor's
    decision made in the admin area overlays it until `apply_reviews.py` writes it back into the file."""
    out: dict[str, list[dict[str, Any]]] = {
        "medicines": [
            {
                "key": k,
                "name": e["generic"],
                "group": e.get("group", ""),
                "status": e.get("status", "draft"),
                "text": e["purpose"]["en"],
                "watch": e["watch"]["en"],
                "class": (e.get("clinical") or {}).get("class", ""),
                "sources": (e.get("clinical") or {}).get("src", []),
            }
            for k, e in medicines().items()
        ],
        "lab_ranges": [],
        "red_flags": [],
        "case_types": [],
        "specialist_packs": [],
        "must_not_miss": [],
    }
    from app.casemodel import knowledge  # imports this module, so only here

    out["specialist_packs"] = knowledge.review_items()
    for k, e in lab_ranges()["analytes"].items():
        adult = ", ".join(f"{who}: {r[0]}-{r[1]}" for who, r in e["adult"].items())
        out["lab_ranges"].append(
            {
                "key": k,
                "name": e["name"],
                "group": e["unit"],
                "status": e.get("status", "draft"),
                "text": adult,
                "watch": "",
            }
        )
    flags = red_flags()
    for k, e in {"default": flags["default"], **flags["types"]}.items():
        out["red_flags"].append(
            {
                "key": k,
                "name": k,
                "group": "",
                "status": e.get("status", "draft"),
                "text": "; ".join(e["signs"]),
                "watch": str(e.get("reviewer_note", "")),
            }
        )
    mnm = must_not_miss()
    for k, e in mnm["rules"].items():
        out["must_not_miss"].append(
            {
                "key": k,
                "name": k.replace("_", " "),
                "group": "warning signs",
                "status": e["status"],
                "text": "; ".join(f"{c['medical']} (check: {c['check']})" for c in e["conditions"]),
                "watch": "Signs: " + " AND ".join(rx.pattern for rx in e["all"]),
            }
        )
    for lab in mnm["labs"]:
        out["must_not_miss"].append(
            {
                "key": "lab_" + re.sub(r"\W+", "_", lab["match"].pattern.split("|")[0]).strip("_"),
                "name": "critical " + lab["match"].pattern.split("|")[0],
                "group": "critical result",
                "status": mnm["labs_status"],
                "text": "; ".join(f"{d}: {lab[d]['medical']}" for d in ("high", "low") if d in lab),
                "watch": "",
            }
        )
    for k, e in case_types().items():
        out["case_types"].append(
            {
                "key": k,
                "name": k,
                "group": "",
                "status": e.get("status", "draft"),
                "text": f"urgent: {e['urgent']}; never raised as a gap: {', '.join(e['never_gap']) or 'nothing'}",
                "watch": "",
            }
        )
    return out


def critical_limits(key: str) -> tuple[float | None, float | None] | None:
    """(low, high) beyond which a result is critical, in the registry's unit; None when none is recorded."""
    e = lab_ranges()["analytes"].get(key)
    c = e.get("critical") if e else None
    return (c[0], c[1]) if c else None


# ── clinical medicine facts (for checking only; every finding becomes a question for the doctor) ────────────
@lru_cache(maxsize=1)
def brand_contains() -> dict[str, list[str]]:
    """A brand that holds more than one medicine -> the registry keys it contains."""
    data = _load("medicines.yaml")
    meds = medicines()
    out: dict[str, list[str]] = {}
    for brand, members in (data.get("brand_contains") or {}).items():
        if not all(m in meds for m in members):
            raise RegistryError(f"registry_invalid:medicines.brand_contains.{brand}")
        out[str(brand).lower()] = list(members)
    return out


@lru_cache(maxsize=1)
def interactions() -> list[dict[str, Any]]:
    pairs = _load("interactions.yaml").get("pairs")
    if not isinstance(pairs, list):
        raise RegistryError("registry_invalid:interactions.yaml")
    known = sources()
    for p in pairs:
        if not {"a", "b", "why", "src"} <= set(p) or any(s not in known for s in p["src"]):
            raise RegistryError("registry_invalid:interactions.yaml")
    return pairs


@lru_cache(maxsize=1)
def sources() -> dict[str, Any]:
    src = _load("sources.yaml").get("sources")
    if not isinstance(src, dict) or not src:
        raise RegistryError("registry_invalid:sources.yaml")
    return src


# ── must-not-miss: warning signs -> the dangerous conditions a doctor must rule out (registry/must_not_miss.yaml) ───
@lru_cache(maxsize=1)
def must_not_miss() -> dict[str, Any]:
    """{"rules": {key: {all, none, conditions, status}}, "labs": [{match, high, low}]}, with every pattern compiled.
    A malformed rule, an unknown source or a condition without a name, medical name or check is refused."""
    data = _load("must_not_miss.yaml")
    known = sources()
    rules: dict[str, Any] = {}
    try:
        for key, r in (data.get("rules") or {}).items():
            conds = list(r["conditions"])
            if not conds or any(
                not (
                    c.get("name")
                    and c.get("medical")
                    and c.get("check")
                    and _hi_ok(c.get("hi"), ("name", "check"))
                )
                for c in conds
            ):
                raise RegistryError(f"registry_invalid:must_not_miss.{key}")
            if any(s not in known for s in r.get("src") or []) or not r.get("src"):
                raise RegistryError(f"registry_invalid:must_not_miss.{key}.src")
            for c in conds:
                c["requires_rx"] = [re.compile(p, re.I) for p in c.get("requires") or []]
            rules[str(key)] = {
                "all": [re.compile(p, re.I) for p in r["all"]],
                "none": [re.compile(p, re.I) for p in r.get("none") or []],
                "conditions": conds,
                "status": r.get("status", "draft"),
            }
        labs = [
            {"match": re.compile(e["match"], re.I), **{d: e[d] for d in ("high", "low") if d in e}}
            for e in data.get("labs") or []
        ]
        if any(
            not _hi_ok(e[d].get("hi"), ("name", "check")) for e in labs for d in ("high", "low") if d in e
        ):
            raise RegistryError("registry_invalid:must_not_miss.labs.hi")
    except (KeyError, TypeError, re.error) as exc:
        raise RegistryError("registry_invalid:must_not_miss.yaml") from exc
    if not rules:
        raise RegistryError("registry_invalid:must_not_miss.yaml")
    return {"rules": rules, "labs": labs, "labs_status": data.get("labs_status", "draft")}


_DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def _hi_ok(hi: Any, keys: tuple[str, ...] = ()) -> bool:
    """A Hindi line (or a dict of them) is present and written in Devanagari."""
    if keys:
        return isinstance(hi, dict) and all(_hi_ok(hi.get(k)) for k in keys)
    return isinstance(hi, str) and bool(_DEVANAGARI.search(hi))


# ── suggested tests: signs and findings -> tests to discuss with a doctor (registry/suggested_tests.yaml) ──────────
@lru_cache(maxsize=1)
def suggested_tests() -> dict[str, Any]:
    """{key: {all, none, tests, example, src}} with every pattern compiled. The file is checked against its schema:
    every rule needs at least one `all` pattern, a known source, an example, and tests that each carry an English
    name and question (worded "Ask your doctor whether ...") and a Hindi line (`hi`, Devanagari) and name."""
    data = _load("suggested_tests.yaml")
    known = sources()
    out: dict[str, Any] = {}
    if data.get("version") != 1 or not isinstance(data.get("rules"), dict) or not data["rules"]:
        raise RegistryError("registry_invalid:suggested_tests.yaml")
    for key, r in data["rules"].items():
        bad = f"registry_invalid:suggested_tests.{key}"
        if not isinstance(r, dict) or set(r) - {"all", "none", "tests", "example", "src", "reviewed"}:
            raise RegistryError(bad)
        if (
            not r.get("all")
            or not r.get("tests")
            or not isinstance(r.get("example"), str)
            or not r["example"].strip()
        ):
            raise RegistryError(bad)
        if not r.get("src") or any(s not in known for s in r["src"]):
            raise RegistryError(bad + ".src")
        for t in r["tests"]:
            if not (
                isinstance(t, dict)
                and set(t) == {"name", "hi_name", "question", "hi"}
                and str(t["question"]).startswith("Ask your doctor whether ")
                and str(t["question"]).endswith(" needed.")
                and _hi_ok(t["hi"])
                and _hi_ok(t["hi_name"])
            ):
                raise RegistryError(bad + ".tests")
        try:
            out[str(key)] = {
                "all": [re.compile(p, re.I) for p in r["all"]],
                "none": [re.compile(p, re.I) for p in r.get("none") or []],
                "tests": list(r["tests"]),
                "example": r["example"],
                "reviewed": bool(r.get("reviewed", False)),
            }
        except (re.error, TypeError) as exc:
            raise RegistryError(bad) from exc
    return out


def medicine_key(name: str) -> str | None:
    entry = medicine(name)
    if entry is None:
        return None
    return next((k for k, v in medicines().items() if v is entry), None)
