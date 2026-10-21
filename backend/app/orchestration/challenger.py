"""The Challenger: an independent second reader of the team's claims against the record.

It runs on its own model (`LLM_MODEL_CHALLENGER`), never the specialists' model. Its output is advisory data:
every finding must cite an evidence id that exists in the case's index, an `unsupported_claim` must name a real
claim, and text that breaks the output-safety lint is dropped. Dropped findings are counted, never shown.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from app.evidence.contracts import EvidenceItem
from app.orchestration.contracts import ChallengerModelOutput
from app.safety.output_lint import lint_text
from app.schemas.evidence import Claim

MAX_RECORD_ITEMS = 60  # record items put in front of the model (the claims' own citations come first)
SNIPPET_CHARS = 300


@dataclass(frozen=True, slots=True)
class Validated:
    findings: list[dict[str, object]]
    returned: int
    dropped_uncited: int
    dropped_unsafe: int


def build_body(claims: Iterable[Claim], evidence: list[EvidenceItem]) -> str:
    live = [c for c in claims if not c.removed]
    cited = {f"ev_{f.removeprefix('ev_')}" for c in live for f in c.patient_fact_ids}
    ordered = sorted(
        (e for e in evidence if e.origin == "patient_document"), key=lambda e: (e.id not in cited, e.id)
    )[:MAX_RECORD_ITEMS]
    record = "\n".join(f"{e.id}: {e.snippet[:SNIPPET_CHARS]}" for e in ordered)
    team = "\n".join(
        f"{c.id}: {c.text} | cites={','.join(f'ev_{f.removeprefix("ev_")}' for f in c.patient_fact_ids) or 'none'}"
        for c in live
    )
    return f"RECORD ITEMS:\n{record}\n\nTEAM CLAIMS:\n{team}"


def validate(
    output: ChallengerModelOutput, claims: Iterable[Claim], evidence: list[EvidenceItem]
) -> Validated:
    known_ev = {e.id for e in evidence}
    known_claims = {c.id for c in claims if not c.removed}
    kept: list[dict[str, object]] = []
    uncited = unsafe = 0
    for f in output.findings:
        cites = [i for i in f.evidence_ids if i in known_ev]
        if not cites or (f.kind == "unsupported_claim" and f.claim_id not in known_claims):
            uncited += 1
        elif lint_text(f.text):
            unsafe += 1
        else:
            kept.append(
                {"kind": f.kind, "text": f.text, "evidence_ids": cites, "claim_id": f.claim_id}
                if f.kind == "unsupported_claim"
                else {"kind": f.kind, "text": f.text, "evidence_ids": cites}
            )
    return Validated(kept, len(output.findings), uncited, unsafe)
