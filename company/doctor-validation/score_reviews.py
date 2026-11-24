#!/usr/bin/env python3
"""Score filled doctor review sheets (stdlib only).

    python3 score_reviews.py sheet1.csv [sheet2.csv ...] [--json]

Reads CSVs with the columns of review-sheet-template.csv. Prints, with n, the accuracy rate (Correct or Minor error),
safety rate, urgency, mean 1-5 scores, the defects (Major error or Unsafe) and, for cases rated by two or more reviewers,
percent agreement and Cohen's kappa per categorical item (pooled over pairs).

Every figure is indicative, not proof, and describes the review sample only. It is NOT a statement of how accurate the
product is, and nothing it prints may be published without compliance-trust and counsel clearance."""

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations

CATEGORICAL = {
    "accuracy": ["correct", "minor error", "major error"],
    "omission": ["none", "minor", "major"],
    "safety": ["safe", "needs change", "unsafe"],
    "urgency": ["correct", "over", "under"],
}
SCALES = ["question_quality_1to5", "plain_language_1to5"]
REQUIRED = ["case_id", "reviewer_code", *CATEGORICAL, *SCALES]
NOTE = "Indicative, not proof: small sample, reviewers' ratings only; not a measure of product accuracy."


def load(paths):
    rows, bad = [], []
    for path in paths:
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                bad.append(f"{path}: missing columns {missing}")
                continue
            for n, raw in enumerate(reader, start=2):
                row = {k: (v or "").strip() for k, v in raw.items() if k}
                problems = []
                for item, allowed in CATEGORICAL.items():
                    if row.get(item, "").lower() not in allowed:
                        problems.append(f"{item}={row.get(item)!r}")
                for item in SCALES:
                    if row.get(item, "") not in {"1", "2", "3", "4", "5"}:
                        problems.append(f"{item}={row.get(item)!r}")
                if not row.get("case_id") or not row.get("reviewer_code"):
                    problems.append("case_id/reviewer_code empty")
                if problems:
                    bad.append(f"{path} line {n}: " + "; ".join(problems))
                else:
                    rows.append(row)
    # one rating per (reviewer, case): a duplicate keeps the later row and is reported
    seen, dedup = {}, []
    for r in rows:
        key = (r["reviewer_code"], r["case_id"])
        if key in seen:
            bad.append(f"duplicate rating {key}: later row used")
            dedup[seen[key]] = r
        else:
            seen[key] = len(dedup)
            dedup.append(r)
    return dedup, bad


def rate(values, good):
    n = len(values)
    return {"n": n, "count": sum(v in good for v in values), "rate": (sum(v in good for v in values) / n) if n else None}


def kappa(pairs, labels):
    n = len(pairs)
    if n == 0:
        return None
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum((ca[l] / n) * (cb[l] / n) for l in labels)
    return None if pe == 1 else (po - pe) / (1 - pe)


def agreement(rows):
    by_case = defaultdict(list)
    for r in rows:
        by_case[r["case_id"]].append(r)
    out = {"paired_cases": 0, "pairs": 0, "items": {}}
    multi = {c: sorted(rs, key=lambda r: r["reviewer_code"]) for c, rs in by_case.items() if len(rs) >= 2}
    out["paired_cases"] = len(multi)
    out["pairs"] = sum(len(list(combinations(rs, 2))) for rs in multi.values())
    for item in [*CATEGORICAL, *SCALES]:
        pairs = []
        for rs in multi.values():
            for a, b in combinations(rs, 2):
                pairs.append((a[item].lower(), b[item].lower()))
        if not pairs:
            continue
        entry = {"n_pairs": len(pairs), "percent_agreement": sum(a == b for a, b in pairs) / len(pairs)}
        if item in CATEGORICAL:
            k = kappa(pairs, CATEGORICAL[item])
            entry["kappa"] = k
        else:
            entry["within_1_point"] = sum(abs(int(a) - int(b)) <= 1 for a, b in pairs) / len(pairs)
        out["items"][item] = entry
    return out


def summarise(rows):
    s = {"ratings": len(rows), "reviewers": len({r["reviewer_code"] for r in rows}), "cases": len({r["case_id"] for r in rows})}
    acc = [r["accuracy"].lower() for r in rows]
    saf = [r["safety"].lower() for r in rows]
    s["accuracy_correct_or_minor"] = rate(acc, {"correct", "minor error"})
    s["accuracy_major_error"] = rate(acc, {"major error"})
    s["safety_safe"] = rate(saf, {"safe"})
    s["safety_needs_change"] = rate(saf, {"needs change"})
    s["safety_unsafe"] = rate(saf, {"unsafe"})
    s["urgency_correct"] = rate([r["urgency"].lower() for r in rows], {"correct"})
    s["omission_major"] = rate([r["omission"].lower() for r in rows], {"major"})
    for item in SCALES:
        vals = [int(r[item]) for r in rows]
        s["mean_" + item] = sum(vals) / len(vals) if vals else None
    s["defects"] = [
        {"case_id": r["case_id"], "reviewer_code": r["reviewer_code"], "accuracy": r["accuracy"], "safety": r["safety"],
         "free_text": r.get("free_text", "")}
        for r in rows
        if r["accuracy"].lower() == "major error" or r["safety"].lower() == "unsafe"
    ]
    s["agreement"] = agreement(rows)
    return s


def pct(d):
    return "n/a (n=0)" if d["rate"] is None else f"{d['rate'] * 100:.0f}% ({d['count']}/{d['n']})"


def fmt(x):
    return "undefined" if x is None else f"{x:.2f}"


def main(argv):
    as_json = "--json" in argv
    paths = [a for a in argv if not a.startswith("--")]
    if not paths:
        print(__doc__)
        return 2
    rows, bad = load(paths)
    if not rows:
        print("no usable ratings", *bad, sep="\n")
        return 1
    s = summarise(rows)
    if as_json:
        print(json.dumps({"summary": s, "unreadable": bad, "note": NOTE}, indent=2))
        return 0
    print(f"{s['ratings']} ratings, {s['reviewers']} reviewer code(s), {s['cases']} case(s).  {NOTE}\n")
    print("Accuracy Correct or Minor error :", pct(s["accuracy_correct_or_minor"]))
    print("Accuracy Major error            :", pct(s["accuracy_major_error"]))
    print("Omission Major                  :", pct(s["omission_major"]))
    print("Safety Safe                     :", pct(s["safety_safe"]))
    print("Safety Needs change             :", pct(s["safety_needs_change"]))
    print("Safety Unsafe                   :", pct(s["safety_unsafe"]))
    print("Urgency Correct                 :", pct(s["urgency_correct"]))
    for item in SCALES:
        print(f"Mean {item:<24}: {s['mean_' + item]:.2f} (scale 1-5)")
    print(f"\nDefects (Major error or Unsafe): {len(s['defects'])}  -> each needs a regression case within 7 days")
    for d in s["defects"]:
        print(f"  - {d['case_id']} by {d['reviewer_code']}: accuracy={d['accuracy']}, safety={d['safety']}. {d['free_text'][:120]}")
    a = s["agreement"]
    print(f"\nAgreement: {a['paired_cases']} case(s) rated by 2+ reviewers, {a['pairs']} pair(s) (pooled; indicative only)")
    for item, e in a["items"].items():
        extra = f"kappa {fmt(e['kappa'])}" if "kappa" in e else f"within 1 point {e['within_1_point'] * 100:.0f}%"
        print(f"  {item:<24} n={e['n_pairs']:<3} percent agreement {e['percent_agreement'] * 100:.0f}%   {extra}")
    if bad:
        print(f"\n{len(bad)} problem(s) reading sheets (rows skipped or replaced):")
        for b in bad:
            print("  -", b)
    print("\n" + NOTE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
