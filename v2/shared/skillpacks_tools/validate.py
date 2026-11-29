#!/usr/bin/env python3
"""Validate v2 domain skill packs (stdlib only).

Usage: python v2/shared/skillpacks_tools/validate.py [--expect N]
Exit code 0 when valid, 1 otherwise.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACK_DIR = os.path.join(os.path.dirname(HERE), "skillpacks")
EXPECTED_COUNT = 51
OUTCOMES = {"concern", "no_signal", "cannot_tell"}
KINDS = ("relevant", "irrelevant", "unclear", "trap")
KIND_ALLOWED = {
    "relevant": {"concern"},
    "irrelevant": {"no_signal"},
    "unclear": {"cannot_tell"},
    "trap": {"no_signal", "cannot_tell"},
}
STR_FIELDS = ("domain_id", "name", "version", "status", "scope", "not_in_scope")
LIST_FIELDS = ("expected_information", "checklist", "warning_signs", "questions_template")
REQUIRED = set(STR_FIELDS) | set(LIST_FIELDS) | {"approved_sources", "tests"}
FACT_KEYS = {"name", "value", "unit", "date", "ref_range"}
SIGN_OFF = "needs doctor sign-off"
ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
BANNED = [
    (r"\byou have (a |an |the )?[a-z]", "you have <disease>"),
    (r"\bdiagnosis is\b", "diagnosis is"),
    (r"\b(start|stop|increase|decrease|reduce|double|skip)\s+(taking\s+)?(the\s+|your\s+|this\s+|that\s+)?(medicine|medicines|medication|medications|tablet|tablets|drug|drugs|dose|doses)\b", "medicine change instruction"),
    (r"\b(you should|you must|you need to)\s+(take|stop|start|increase|decrease)\b", "directive medicine wording"),
    (r"doctor (was|is) wrong", "judging a doctor"),
    (r"no need to see a doctor", "no need to see a doctor"),
    (r"specialists? (have )?reviewed", "51 specialists reviewed"),
    (r"https?://|www\.", "URL / citation"),
]
BANNED_RE = [(re.compile(p, re.I), label) for p, label in BANNED]


def _texts(pack):
    for k in STR_FIELDS:
        v = pack.get(k)
        if isinstance(v, str):
            yield k, v
    for k in LIST_FIELDS:
        v = pack.get(k)
        if isinstance(v, list):
            for i, s in enumerate(v):
                if isinstance(s, str):
                    yield f"{k}[{i}]", s
    tests = pack.get("tests")
    if isinstance(tests, dict):
        for kind in KINDS:
            for t in tests.get(kind) or []:
                if isinstance(t, dict):
                    if isinstance(t.get("why"), str):
                        yield f"tests.{kind}.{t.get('id')}.why", t["why"]
                    for fct in t.get("facts") or []:
                        if isinstance(fct, dict):
                            for fk in ("name", "value"):
                                if isinstance(fct.get(fk), str):
                                    yield f"tests.{kind}.{t.get('id')}.fact.{fk}", fct[fk]


def validate_pack(pack, filename=None):
    errs = []
    if not isinstance(pack, dict):
        return ["pack is not an object"]
    missing = REQUIRED - set(pack)
    extra = set(pack) - REQUIRED
    if missing:
        errs.append(f"missing fields: {sorted(missing)}")
    if extra:
        errs.append(f"unexpected fields: {sorted(extra)}")
    for k in STR_FIELDS:
        if k in pack and not (isinstance(pack[k], str) and pack[k].strip()):
            errs.append(f"{k} must be a non-empty string")
    did = pack.get("domain_id")
    if isinstance(did, str):
        if not ID_RE.match(did):
            errs.append(f"bad domain_id {did!r}")
        if filename and os.path.basename(filename) != did + ".json":
            errs.append(f"file name does not match domain_id {did!r}")
    if pack.get("status") != "unreviewed":
        errs.append("status must be 'unreviewed'")
    for k in LIST_FIELDS:
        v = pack.get(k)
        if not (isinstance(v, list) and v and all(isinstance(s, str) and s.strip() for s in v)):
            errs.append(f"{k} must be a non-empty list of strings")
    cl = pack.get("checklist")
    if isinstance(cl, list) and not (6 <= len(cl) <= 12):
        errs.append("checklist must have 6-12 items")
    qs = pack.get("questions_template")
    if isinstance(qs, list) and not (3 <= len(qs) <= 6):
        errs.append("questions_template must have 3-6 items")
    for i, w in enumerate(pack.get("warning_signs") or []):
        if isinstance(w, str) and SIGN_OFF not in w:
            errs.append(f"warning_signs[{i}] lacks doctor sign-off marker")
    if pack.get("approved_sources") != []:
        errs.append("approved_sources must be [] until licences are checked")
    tests = pack.get("tests")
    if not isinstance(tests, dict):
        errs.append("tests must be an object")
    else:
        if set(tests) != set(KINDS):
            errs.append(f"tests kinds must be exactly {list(KINDS)}")
        seen = set()
        for kind in KINDS:
            cases = tests.get(kind)
            if not (isinstance(cases, list) and cases):
                errs.append(f"tests.{kind} needs at least one case")
                continue
            for t in cases:
                tid = t.get("id") if isinstance(t, dict) else None
                if not isinstance(t, dict) or not isinstance(tid, str) or not tid:
                    errs.append(f"tests.{kind}: case without id")
                    continue
                if tid in seen:
                    errs.append(f"duplicate test id {tid}")
                seen.add(tid)
                if set(t) != {"id", "facts", "expected", "why"}:
                    errs.append(f"{tid}: keys must be id, facts, expected, why")
                if t.get("expected") not in OUTCOMES:
                    errs.append(f"{tid}: bad expected {t.get('expected')!r}")
                elif t["expected"] not in KIND_ALLOWED[kind]:
                    errs.append(f"{tid}: expected {t['expected']} not allowed for kind {kind}")
                if not (isinstance(t.get("why"), str) and t["why"].strip()):
                    errs.append(f"{tid}: why missing")
                facts = t.get("facts")
                if not (isinstance(facts, list) and facts):
                    errs.append(f"{tid}: facts must be non-empty")
                else:
                    for f in facts:
                        if not isinstance(f, dict) or set(f) != FACT_KEYS or not all(isinstance(f[k], str) for k in f):
                            errs.append(f"{tid}: fact must have string keys {sorted(FACT_KEYS)}")
                            break
                        if not f["name"].strip() or not f["value"].strip():
                            errs.append(f"{tid}: fact without name or value")
    for where, text in _texts(pack):
        for rx, label in BANNED_RE:
            if rx.search(text):
                errs.append(f"banned wording ({label}) in {where}")
    return errs


def validate_all(pack_dir=PACK_DIR, expected=EXPECTED_COUNT):
    errs = []
    files = sorted(f for f in os.listdir(pack_dir) if f.endswith(".json") and f != "index.json")
    ids = []
    packs = {}
    for fn in files:
        try:
            with open(os.path.join(pack_dir, fn), encoding="utf-8") as fh:
                p = json.load(fh)
        except Exception as e:  # noqa: BLE001
            errs.append(f"{fn}: cannot parse ({e})")
            continue
        packs[fn] = p
        ids.append(p.get("domain_id") if isinstance(p, dict) else None)
        errs += [f"{fn}: {e}" for e in validate_pack(p, fn)]
    if len(files) != expected:
        errs.append(f"expected {expected} pack files, found {len(files)}")
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errs.append(f"duplicate domain_ids: {sorted(dup)}")
    idx_path = os.path.join(pack_dir, "index.json")
    if not os.path.exists(idx_path):
        errs.append("index.json missing")
    else:
        try:
            idx = json.load(open(idx_path, encoding="utf-8"))["packs"]
            entries = {e["id"]: e for e in idx}
            if len(entries) != len(idx):
                errs.append("index.json has duplicate ids")
            if set(entries) != {i for i in ids if i}:
                errs.append("index.json ids do not match pack files")
            for e in idx:
                if set(e) != {"id", "name", "group"} or not all(isinstance(v, str) and v for v in e.values()):
                    errs.append(f"index entry malformed: {e}")
            for p in packs.values():
                e = entries.get(p.get("domain_id"))
                if e and e["name"] != p.get("name"):
                    errs.append(f"index name differs for {e['id']}")
        except Exception as e:  # noqa: BLE001
            errs.append(f"index.json invalid ({e})")
    return errs, len(files)


def main(argv):
    expected = EXPECTED_COUNT
    if "--expect" in argv:
        expected = int(argv[argv.index("--expect") + 1])
    errs, n = validate_all(expected=expected)
    for e in errs:
        print("ERROR:", e)
    print(f"{n} pack files checked, {len(errs)} error(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
