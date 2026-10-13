"""Builds registry/medicines.yaml from registry/_src/medicines.txt (generic|brands|purpose|watch|group).

The Hindi and Hinglish lines of the older glossary entries are carried over when the English line is the same.
Every entry starts as `draft` until a doctor approves it in the admin Clinical review area."""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "registry" / "_src" / "medicines.txt"
OUT = ROOT / "registry" / "medicines.yaml"


def main() -> int:
    old = yaml.safe_load((ROOT / "registry" / "explanations.yaml").read_text(encoding="utf-8"))["medicines"]
    entries = {}
    for raw in SRC.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        generic, brands, purpose, watch, group = (p.strip() for p in raw.split("|"))
        key = re.sub(r"[^a-z0-9]+", "_", generic.lower()).strip("_")
        p: dict[str, str] = {"en": purpose}
        w: dict[str, str] = {"en": watch}
        for spec in old.values():
            if any(re.search(rx, generic, re.I) for rx in spec["patterns"]):
                if spec["purpose"]["en"] == purpose:
                    p.update({"hi": spec["purpose"]["hi"], "hinglish": spec["purpose"]["hinglish"]})
                if spec["side_effects"]["en"] == watch:
                    w.update({"hi": spec["side_effects"]["hi"], "hinglish": spec["side_effects"]["hinglish"]})
                break
        entries[key] = {
            "generic": generic,
            "brands": [b.strip() for b in brands.split(",") if b.strip()],
            "group": group,
            "purpose": p,
            "watch": w,
            "status": "draft",
        }
    doc = {
        "version": 1,
        "note": "Reviewed plain-language medicine facts. Generated from registry/_src/medicines.txt by "
        "backend/scripts/build_medicines_registry.py. status: draft until a doctor approves it.",
        "medicines": entries,
    }
    OUT.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    print(len(entries), "medicines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
