"""The final claim check: one last, independent look at the claims before they reach the person.

It does not reuse the verification judge. It re-reads each surviving claim against the record on three plain
tests: (1) every citation resolves to an item in the case's evidence index (or a registered reference source),
(2) a measurement written in the claim (a number of two or more digits) appears in the cited record text, and
(3) the Challenger, when it ran, did not mark the claim unsupported with a valid citation. A claim failing a test is
removed from what the person sees; it is counted by reason, never silently dropped, and nothing is ever added.
"""

import re
from collections import Counter
from collections.abc import Iterable

from app.evidence.contracts import EvidenceItem
from app.orchestration.contracts import ClaimCheckArtifact
from app.schemas.evidence import Claim

# A measurement, not a digit inside a name: "vitamin B12", "COVID19" and "Marker10a" are not numbers.
_NUMBER = re.compile(r"(?<![A-Za-z\d.])\d+(?:\.\d+)?(?![A-Za-z\d])")
UNKNOWN_CITATION, NUMBER_NOT_IN_RECORD, CHALLENGED = "unknown_citation", "number_not_in_record", "challenged"


def _numbers(text: str) -> set[str]:
    found = {n.rstrip("0").rstrip(".") if "." in n else n for n in _NUMBER.findall(text)}
    return {n for n in found if len(n) > 1}


def check(
    claims: Iterable[Claim],
    evidence: list[EvidenceItem],
    challenged: Iterable[str] = (),
    reference_ids: Iterable[str] = (),
) -> ClaimCheckArtifact:
    by_id = {e.id: e.snippet for e in evidence}
    refs, challenged_ids = set(reference_ids), set(challenged)
    removed: dict[str, str] = {}
    for c in claims:
        if c.removed:
            continue
        cited = [by_id.get(f"ev_{f.removeprefix('ev_')}") for f in c.patient_fact_ids]
        external_ok = [s for s in c.external_source_ids if s in refs or f"ev_{s}" in by_id]
        if (c.patient_fact_ids and any(t is None for t in cited)) or (
            not c.patient_fact_ids and not external_ok
        ):
            removed[c.id] = UNKNOWN_CITATION
        elif c.patient_fact_ids and not c.external_source_ids:
            record = " ".join(t for t in cited if t)
            if _numbers(c.text) - _numbers(record):
                removed[c.id] = NUMBER_NOT_IN_RECORD
        if c.id not in removed and c.id in challenged_ids:
            removed[c.id] = CHALLENGED
    return ClaimCheckArtifact(
        schema_version="claim_check.v1",
        checked=sum(1 for c in claims if not c.removed),
        removed=removed,
        by_reason=dict(Counter(removed.values())),
    )


def apply(claims: list[Claim], result: ClaimCheckArtifact) -> list[Claim]:
    """The claims with the check's removals applied. Never revives a claim that was already removed."""
    return [
        c.model_copy(update={"removed": True, "removal_reason": f"claim_check:{result.removed[c.id]}"})
        if c.id in result.removed and not c.removed
        else c
        for c in claims
    ]
