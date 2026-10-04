"""The minimal synthetic structured-output probe: a harmless contract used to exercise the gateway path
(adapter, schema validation, usage, ledger, budget) without any clinical content.

It is NOT a medical task. The prompt is a fixed, fictional, non-identifying sentence; the answer is a tiny
JSON document. Nothing here reads a case, a document or a person."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.ai.gateway import AIGateway, GatewayRequest, GatewayResult, PromptSegment
from app.ai.types import CallContext

PROBE_SYSTEM = (
    "SYNTHETIC CONNECTIVITY TEST. There is no patient and no medical content. Reply with one JSON object "
    'with exactly the keys "status" (the string "ok"), "summary" (one short sentence) and "facts" '
    '(a list of objects with "text" and "source", where source is the string "synthetic").'
)
PROBE_USER = "Synthetic fictional case SYN-0001: a made-up widget was inspected and found fine."


class ProbeFact(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    text: str
    source: Literal["synthetic"]


class SyntheticProbeOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["ok"]
    summary: str
    facts: list[ProbeFact]


async def run_probe(
    gateway: AIGateway, context: CallContext | None = None, *, max_output_tokens: int = 200
) -> GatewayResult[SyntheticProbeOutput]:
    """One tiny call through the gateway. The caller decides which provider is configured; never this."""
    return await gateway.invoke(
        GatewayRequest(
            schema=SyntheticProbeOutput,
            system=PROBE_SYSTEM,
            segments=[PromptSegment(PROBE_USER, "template")],
            tier=1,
            task="synthetic_probe",
            max_output_tokens=max_output_tokens,
            context=context or CallContext(purpose="synthetic.probe", node_id="synthetic_probe"),
        )
    )
