"""Score Parrotlet structured output against OUR ground truth, field by field.

    python score.py --run SCRATCH/run1 [--out report.json]       # score a real run (outputs.jsonl from run_parrotlet.py)
    python score.py --selftest                                   # check the scorer itself on fabricated outputs

Field definitions follow backend/app/casemodel/goldscore.py (kept in step by hand, no backend import so this runs
stand-alone): a SHOWN fact is one the model output states and it is correct or not (precision); a PRESENT fact is one the
document contains and it is found or not (recall). Fields:

  lab_name   lab_value   lab_unit   med_name   med_dose   med_frequency   med_duration   doc_date

Labs our own reader may legitimately drop as unreadable (allow_unreadable) ARE scored here: a plain reader should read them.
doc_date is recall-only (the model is not asked for a date, so there is no "shown" count).

Not scored (no honest equivalent in a pure extraction model): lab status, medicine purpose, course end, symptoms, case
type, conditions, questions. Reference ranges are not scored here (the model's schema for them is unknown until a first
live run). Every figure is printed with its n. n is small by design and these are CLEAN RENDERINGS of synthetic text.

ASSUMPTION TO VERIFY ON THE FIRST LIVE RUN: the model's JSON key names. The card documents only
`{"lab_report_elements": {"tests": [...]}}`. The extractor below accepts several likely key spellings (ALIASES); if the first
real output uses other keys, unmatched items will show up as "unparsed" in the report and ALIASES must be extended
before any number is read. Do not read a score while `unparsed_pages` is non-zero without looking at the raw output."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

FIELDS = ("lab_name", "lab_value", "lab_unit", "med_name", "med_dose", "med_frequency", "med_duration", "doc_date")
ALIASES = {
    "name": ("test_name", "name", "test", "analyte", "parameter", "medicine_name", "drug_name", "medication", "drug", "medicine", "brand_name"),
    "value": ("value", "result", "observed_value", "test_value", "result_value"),
    "unit": ("unit", "units", "result_unit"),
    "dose": ("dose", "dosage", "strength", "dose_value"),
    "frequency": ("frequency", "freq", "schedule", "timing", "dosage_frequency"),
    "duration": ("duration", "days", "course_duration", "duration_days"),
    "date": ("date", "report_date", "collection_date", "sample_date", "prescription_date", "visit_date", "issue_date"),
}


# ---- normalisation: same rules as goldscore ---------------------------------------------------------------------
def norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def num(text) -> float | None:
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(text if text is not None else ""))
    return float(m.group(0).replace(",", "")) if m else None


def close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 0.006 * max(abs(a), abs(b), 1e-9)


def times_per_day(text) -> int | None:
    t = str(text or "").lower()
    m = re.search(r"(\d)\s*-\s*(\d)\s*-\s*(\d)(?:\s*-\s*(\d))?", t)
    if m:
        return sum(int(x) for x in m.groups() if x)
    for pat, n in ((r"\b(od|once|qd|hs|bedtime|at night)\b", 1), (r"\b(bd|bid|twice)\b", 2), (r"\b(tds|tid|thrice)\b", 3), (r"\b(qid)\b", 4)):
        if re.search(pat, t):
            return n
    m = re.search(r"(\d)\s*(?:times|x)\b", t)
    return int(m.group(1)) if m else None


def days_of(text) -> int | None:
    t = str(text or "").lower()
    m = re.search(r"(\d+)\s*(?:days?|d)\b", t) or re.search(r"x\s*(\d+)", t)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*weeks?", t)
    return int(m.group(1)) * 7 if m else None


def iso(text) -> str | None:
    t = str(text or "").strip()
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(t[:11].strip() if fmt == "%d-%b-%Y" else t, fmt).date().isoformat()  # noqa: DTZ007
        except ValueError:
            continue
    m = re.search(r"\d{4}-\d{2}-\d{2}", t)
    return m.group(0) if m else None


# ---- extraction from the model's JSON ---------------------------------------------------------------------------
def pick(d: dict, field: str):
    low = {str(k).lower(): v for k, v in d.items()}
    for k in ALIASES[field]:
        if k in low and low[k] not in (None, "", []):
            return low[k]
    return None


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def extract(parsed, kind: str) -> tuple[list[dict], list[str]]:
    """Return (items, dates). Lab items have name/value/unit; medicine items have name/dose/frequency/duration."""
    items, dates = [], []
    for d in walk(parsed):
        dt = pick(d, "date")
        if dt and iso(dt):
            dates.append(iso(dt))
        name = pick(d, "name")
        if not name or isinstance(name, (dict, list)):
            continue
        if kind == "lab" and pick(d, "value") is not None:
            v = pick(d, "value")
            if isinstance(v, (dict, list)):
                continue
            items.append({"name": str(name), "value": v, "unit": pick(d, "unit")})
        elif kind == "prescription" and any(pick(d, f) is not None for f in ("dose", "frequency", "duration")):
            items.append({"name": str(name), "dose": pick(d, "dose"), "frequency": pick(d, "frequency"), "duration": pick(d, "duration")})
    return items, dates


# ---- scoring ----------------------------------------------------------------------------------------------------
class Tally:
    def __init__(self):
        self.shown, self.correct, self.present, self.found = (Counter() for _ in range(4))
        self.failures: list[str] = []

    def s(self, f, ok, detail=""):
        self.shown[f] += 1
        self.correct[f] += bool(ok)
        if not ok:
            self.failures.append(f"{f}: {detail}")

    def p(self, f, ok, detail=""):
        self.present[f] += 1
        self.found[f] += bool(ok)
        if not ok:
            self.failures.append(f"missing_{f}: {detail}")


def locate(doc_text: str, *names) -> bool:
    t = norm(doc_text)
    return any(norm(n) and norm(n) in t for n in names)


def match_name(model_name: str, aliases: list[str]) -> bool:
    m = norm(model_name)
    return bool(m) and any(a and (m == a or (len(a) >= 3 and a in m) or (len(m) >= 4 and m in a)) for a in map(norm, aliases))


def score_case(tally: Tally, case_id: str, data: dict, exp: dict, outputs: list[dict]) -> dict:
    """outputs: records for this case. Returns small per-case info (pages without parseable output)."""
    docs = {d["doc_id"]: d for d in data["docs"]}
    by_kind = defaultdict(list)
    unparsed = 0
    dates_by_doc = defaultdict(list)
    for rec in outputs:
        if rec.get("parsed") is None:
            unparsed += 1
            continue
        items, dates = extract(rec["parsed"], rec["kind"])
        if not items and rec["kind"] in ("lab", "prescription"):
            unparsed += 0  # empty is a legitimate (bad) answer; it shows up as missing facts, not as unparsed
        by_kind[rec["kind"]].extend(items)
        dates_by_doc[rec["doc"]].extend(dates)
    texts = {k: " ".join(" ".join(d["pages"]) for d in docs.values() if d["kind"] == k) for k in ("lab", "prescription")}
    aliases_lab = defaultdict(list)
    for f in data["facts"]:
        if f["category"] == "lab_result":
            aliases_lab[norm(f["label"])].append(f["label"])

    # labs
    exp_labs = [x for x in exp["labs"] if not x.get("qualitative") and locate(texts["lab"], x["name"], *aliases_lab.get(norm(x["name"]), []))]
    matched = set()
    for it in by_kind["lab"]:
        idx = next((i for i, x in enumerate(exp_labs) if i not in matched and match_name(it["name"], [x["name"], *aliases_lab.get(norm(x["name"]), [])])), None)
        if idx is None:
            tally.s("lab_name", False, f"{case_id}: unexpected test {it['name']!r}")
            continue
        matched.add(idx)
        x = exp_labs[idx]
        tally.s("lab_name", True)
        tally.s("lab_value", close(num(it["value"]), x["value"]), f"{case_id} {x['name']}: {it['value']!r} vs {x['value']}")
        unit = it["unit"] if it["unit"] is not None else re.sub(r"^\s*-?[\d,]*\.?\d+\s*", "", str(it["value"]))
        tally.s("lab_unit", norm(unit) == norm(x["unit"] or ""), f"{case_id} {x['name']}: unit {unit!r} vs {x['unit']!r}")
    for i, x in enumerate(exp_labs):
        for f in ("lab_name", "lab_value", "lab_unit"):
            tally.p(f, i in matched, f"{case_id} {x['name']}")

    # medicines
    exp_meds = [m for m in exp["medicines"] if locate(texts["prescription"], m["name"], m.get("generic") or "")]
    matched = set()
    for it in by_kind["prescription"]:
        idx = next((i for i, m in enumerate(exp_meds) if i not in matched and match_name(it["name"], [m["name"], m.get("generic") or ""])), None)
        if idx is None:
            tally.s("med_name", False, f"{case_id}: unexpected medicine {it['name']!r}")
            continue
        matched.add(idx)
        m = exp_meds[idx]
        tally.s("med_name", True)
        got = str(it["dose"] or "").lower().replace(" ", "")
        want = str(m["dose"] or "").lower().replace(" ", "")
        if m["dose"] is not None:
            tally.s("med_dose", got == want, f"{case_id} {m['name']}: dose {it['dose']!r} vs {m['dose']!r}")
        if m["per_day"] is not None:
            tally.s("med_frequency", times_per_day(it["frequency"]) == m["per_day"], f"{case_id} {m['name']}: {it['frequency']!r} vs {m['per_day']}/day")
        if m["days"] is not None:
            dur = days_of(it["duration"]) if it["duration"] is not None else days_of(it["frequency"])
            tally.s("med_duration", dur == m["days"], f"{case_id} {m['name']}: {it['duration']!r} vs {m['days']} days")
    for i, m in enumerate(exp_meds):
        found = i in matched
        tally.p("med_name", found, f"{case_id} {m['name']}")
        for f, k in (("med_dose", "dose"), ("med_frequency", "per_day"), ("med_duration", "days")):
            if m[k] is not None:
                tally.p(f, found, f"{case_id} {m['name']}")

    # document date (one fact per scored document): expected = the date of the document's own facts
    for doc_id, doc in docs.items():
        if doc["kind"] not in ("lab", "prescription") or not any(r["doc"] == doc_id and r.get("parsed") is not None for r in outputs):
            continue
        want = Counter(f["date_iso"] for f in data["facts"] if f["doc_id"] == doc_id and f.get("date_iso")).most_common(1)
        if want:
            tally.p("doc_date", want[0][0] in dates_by_doc[doc_id], f"{case_id}/{doc_id}: expected {want[0][0]}, model gave {sorted(set(dates_by_doc[doc_id]))}")
    return {"unparsed_pages": unparsed}


def summarize(t: Tally, cases: int, pages: int, unparsed: int) -> dict:
    def r(a, b):
        return round(a / b, 4) if b else None

    return {
        "n_cases": cases,
        "n_pages": pages,
        "unparsed_pages": unparsed,
        "fields": {
            f: {
                "shown_n": t.shown[f], "precision": r(t.correct[f], t.shown[f]),
                "present_n": t.present[f], "recall": r(t.found[f], t.present[f]),
            }
            for f in FIELDS
        },
        "failures": t.failures,
    }


def print_report(res: dict, label: str) -> None:
    print(f"{label}\ncases n={res['n_cases']}  pages n={res['n_pages']}  unparsed pages={res['unparsed_pages']}")
    print(f"{'field':<14}{'precision':>10}{'(n)':>7}{'recall':>9}{'(n)':>7}")
    for f, v in res["fields"].items():
        p = "n/a" if v["precision"] is None else f"{v['precision']:.3f}"
        rc = "n/a" if v["recall"] is None else f"{v['recall']:.3f}"
        print(f"{f:<14}{p:>10}{v['shown_n']:>7}{rc:>9}{v['present_n']:>7}")
    print(f"failures: {len(res['failures'])}")
    for x in res["failures"][:40]:
        print("  -", x)


def score_run(records: list[dict]) -> dict:
    by_case = defaultdict(list)
    for r in records:
        by_case[r["case"]].append(r)
    t, unparsed = Tally(), 0
    for case_id, recs in sorted(by_case.items()):
        data, exp = common.load_case(common.GOLD / case_id)
        unparsed += score_case(t, case_id, data, exp, recs)["unparsed_pages"]
    return summarize(t, len(by_case), len(records), unparsed)


def fabricate(case_id: str, corrupt: bool) -> list[dict]:
    """SELFTEST ONLY: build model-shaped output from the ground truth (perfect, or with planted errors)."""
    data, exp = common.load_case(common.GOLD / case_id)
    recs = []
    for doc in data["docs"]:
        date = next((f["date_iso"] for f in data["facts"] if f["doc_id"] == doc["doc_id"] and f.get("date_iso")), None)
        if doc["kind"] == "lab":
            tests = []
            for i, x in enumerate(exp["labs"]):
                if x.get("qualitative"):
                    continue
                v = x["value"] * (1.5 if corrupt and i == 0 else 1)
                tests.append({"test_name": x["name"], "result": str(v), "unit": x["unit"]})
            if corrupt:
                tests.append({"test_name": "Invented Test", "result": "1", "unit": "x"})
            parsed = {"lab_report_elements": {"report_date": date, "tests": tests}}
        elif doc["kind"] == "prescription":
            meds = [
                {"medicine_name": m["name"], "dosage": m["dose"], "frequency": {1: "0-0-1", 2: "1-0-1", 3: "1-1-1", 4: "1-1-1-1"}.get(m["per_day"] or 0), "duration": f"{m['days']} days" if m["days"] else None}
                for i, m in enumerate(exp["medicines"]) if not (corrupt and i == 0)
            ]
            parsed = {"prescription_elements": {"date": date, "medicines": meds}}
        else:
            continue
        recs.append({"case": case_id, "doc": doc["doc_id"], "kind": doc["kind"], "parsed": parsed})
    return recs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        ids = [d.name for d in common.select_cases(20, 15)]
        for corrupt in (False, True):
            recs = [r for c in ids for r in fabricate(c, corrupt)]
            print_report(score_run(recs), f"SELFTEST ({'planted errors' if corrupt else 'perfect fabricated output'}). NOT model output; checks the scorer only")
            print()
        return 0
    if not a.run:
        ap.error("give --run DIR or --selftest")
    recs = [json.loads(line) for line in (a.run / "outputs.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    res = score_run(recs)
    print_report(res, f"Parrotlet-v-2.5-pro on OUR synthetic gold cases (clean renderings). Not medical accuracy; not a head-to-head. Run dir: {a.run.name}")
    if a.out:
        a.out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
