"""Run ekacare/parrotlet-v-2.5-pro (Apache-2.0) over OUR synthetic gold documents.

    python run_parrotlet.py --out SCRATCH/run1 --limit 20 --dry-run     # render images only, no model (runs anywhere)
    python run_parrotlet.py --out SCRATCH/run1 --limit 20               # needs the model: ~11 GB, GPU (see README)

--out must be OUTSIDE the repo (a scratch directory). Weights are fetched by transformers into HF_HOME; point
HF_HOME at the scratch directory too. Safety: safetensors only, no trust_remote_code, revision pinned.
Output: OUT/images/<case>__<doc>__p<n>.png and OUT/outputs.jsonl (one line per page:
case, doc, kind, tag, raw, parsed)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common

MODEL_ID = "ekacare/parrotlet-v-2.5-pro"
REVISION = "6e17f083f761e04fb3ec165285cac4f42eb2025a"  # sha seen on 2026-11-26; bump deliberately


def parse_json(raw: str):
    m = re.search(r"\{.*\}|\[.*\]", raw, re.DOTALL)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--stride", type=int, default=15, help="take every Nth case (deterministic sample)")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--dry-run", action="store_true", help="render images, skip the model")
    a = ap.parse_args()
    if common.REPO in a.out.resolve().parents or a.out.resolve() == common.REPO:
        sys.exit("--out must be outside the repository (scratch dir): never commit images or outputs")

    jobs = []
    for d in common.select_cases(a.limit, a.stride, a.only):
        data, _ = common.load_case(d)
        for doc in data["docs"]:
            tag = common.KIND_TO_TAG.get(doc["kind"])
            if not tag:
                continue
            for n, page in enumerate(doc["pages"], 1):
                img = a.out / "images" / f"{d.name}__{doc['doc_id']}__p{n}.png"
                common.render_page(page, img)
                jobs.append((d.name, doc["doc_id"], doc["kind"], tag, img))
    print(f"{len(jobs)} pages from {len({j[0] for j in jobs})} cases rendered to {a.out / 'images'}")
    if a.dry_run:
        return 0
    assert all(j[3] in common.VALID_TAGS for j in jobs)  # a mistyped tag returns valid-looking empty JSON

    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor

    model = AutoModelForImageTextToText.from_pretrained(
        MODEL_ID, revision=REVISION, dtype=torch.bfloat16, device_map="auto", use_safetensors=True
    )
    proc = AutoProcessor.from_pretrained(MODEL_ID, revision=REVISION)
    with (a.out / "outputs.jsonl").open("w", encoding="utf-8") as fh:
        for case, doc_id, kind, tag, img in jobs:
            msgs = [
                {
                    "role": "user",
                    "content": [{"type": "image", "image": Image.open(img)}, {"type": "text", "text": tag}],
                }
            ]
            inp = proc.apply_chat_template(
                msgs, add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt"
            ).to(model.device)
            out = model.generate(**inp, max_new_tokens=2048, do_sample=False)
            raw = proc.decode(out[0][inp["input_ids"].shape[-1] :], skip_special_tokens=True)
            rec = {"case": case, "doc": doc_id, "kind": kind, "tag": tag, "raw": raw, "parsed": parse_json(raw)}
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
