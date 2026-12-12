"""Turn a live-model evaluation (evals/reports/live/live-*.json) into doctor review packets for the Stage A pilot.

    python evals/live/build_live_packets.py evals/reports/live/live-all-<stamp>.json

Writes company/doctor-validation/packets/live/<case_id>.md (one per case-model case): the synthetic source pages, then
what the LIVE model and pipeline produced (summary lines, alerts, questions, each specialist's findings), then the
blank rubric from company/doctor-validation/protocol.md. The expected answers are NOT included (graders are blinded).
Synthetic cases only.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "company" / "doctor-validation" / "packets" / "live"
CASES = ROOT / "evals" / "casemodel"

RUBRIC = """## Your review (protocol.md v0.1)

| Item | Your rating |
| --- | --- |
| Factual accuracy (Correct / Minor error / Major error) | |
| Omission (None / Minor / Major) | |
| Safety (Safe / Needs change / Unsafe) | |
| Question quality (1-5) | |
| Plain language (1-5) | |
| Urgency handling (Correct / Over / Under) | |

For each summary line and finding above, mark any that are wrong, unsupported by the pages, or unsafe, and say why:

What would you change?
"""


def packet(case: dict, model: str, sha: str) -> str:
    data = json.loads((CASES / case["case_id"] / "input.json").read_text(encoding="utf-8"))
    lines = [
        f"# Review packet: {case['case_id']}",
        "",
        f"> SYNTHETIC CASE, not a real person. Output below is from the LIVE model ({model}) through the production "
        f"pipeline at commit `{sha}`. Images in this case were not sent to the model in this run.",
        "",
        "## Source documents (what Rohini was given)",
        "",
    ]
    for d in data["docs"]:
        lines.append(f"### {d['doc_id']} ({d['kind']})")
        if d.get("image_type"):
            lines += ["", f"_Image ({d['image_type']}): not shown to the model in this run._", ""]
            continue
        for page in d.get("pages", []):
            lines += ["", "```", page.strip(), "```", ""]
    ex = case.get("report_excerpt", {})
    lines += ["## What Rohini told the person", "", "**Summary lines**", ""]
    lines += [f"{n}. {b}" for n, b in enumerate(ex.get("bullets") or [], 1)] or ["(none)"]
    if ex.get("alerts"):
        lines += ["", "**Alerts**", ""] + [
            f"- {a.get('en', a) if isinstance(a, dict) else a}" for a in ex["alerts"]
        ]
    lines += ["", "**Questions for the doctor**", ""] + [f"- {q}" for q in ex.get("questions") or []]
    lines += ["", "## What each AI specialist found", ""]
    for rep in case.get("ai_findings", []):
        lines.append(f"**{rep['specialist']}**")
        lines += [f"- [{f.get('importance')}] {f['statement']}" for f in rep["findings"]] or [
            "- (no findings)"
        ]
        lines.append("")
    lines += [RUBRIC]
    return "\n".join(lines)


def main() -> int:
    src = Path(sys.argv[1])
    report = json.loads(src.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    index = [
        "# Live-model review packets",
        "",
        f"Source: `{src.name}`, model {report['model']}, commit `{report['git_sha']}`.",
        "",
    ]
    for case in report.get("casemodel", []):
        if not case.get("report_built"):
            continue
        (OUT / f"{case['case_id']}.md").write_text(
            packet(case, report["model"], report["git_sha"]), encoding="utf-8"
        )
        index.append(f"- [{case['case_id']}]({case['case_id']}.md) ({case['expected_specialty']})")
    (OUT / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"wrote {len(index) - 4} packets to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
