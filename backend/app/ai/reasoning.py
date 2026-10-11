"""Reasoning-effort policy: critical clinical paths never silently run with reasoning switched off.

The deployment has ONE configured effort (`ADVISORAI_AI_REASONING_EFFORT`), which suits simple
tasks. Clinical judgement is
different: every one of the 51 specialists, the Interim Doctor's independent assessment and its
comparison, the cross-review
batches, evidence verification, image analysis, the final report and the second-opinion path must
run with at least the
FLOOR below, whatever the global setting says. Raising the floor is a configuration choice for
correctness, not a claim that
a higher effort is clinically accurate: only the fixed synthetic evaluations and clinician review
can say that.

Endpoint compatibility: SevoAI sends no tools or function calls (a test pins this), only a JSON-
schema output format. So the
Chat Completions restriction on function calling with `reasoning_effort` does not apply to any path
here, and both the
Responses and Chat adapters accept a non-"none" effort alongside structured output. If a tool-using
critical path is ever
added, it must use the Responses route; `assert_endpoint_compatible` fails closed for that combination.
"""

RANK = {"none": 0, "minimal": 1, "low": 2, "medium": 3, "high": 4}

# Minimum effort by gateway task. Tasks not listed (extraction, routing_assist, questions) keep the
# configured value.
TASK_FLOOR: dict[str, str] = {
    "specialist": "medium",
    "review": "medium",
    "verification": "medium",
    "image_analysis": "medium",
    "report": "medium",
    "second_opinion": "medium",
}
# A narrower rule for one call purpose wins when it is higher: the Interim Doctor's reconciliation
# is the hardest step.
PURPOSE_FLOOR: dict[str, str] = {
    "review.interim_assessment": "high",
    "review.interim_comparison": "high",
}
# Reasoning tokens are billed and counted against the output budget, so a critical call gets
# headroom (capped by the model).
HEADROOM = {"none": 1, "minimal": 1, "low": 1, "medium": 2, "high": 3}


def critical(task: str, purpose: str = "") -> bool:
    return task in TASK_FLOOR or purpose in PURPOSE_FLOOR


def floor_for(task: str, purpose: str = "") -> str:
    return max((TASK_FLOOR.get(task, "none"), PURPOSE_FLOOR.get(purpose, "none")), key=lambda e: RANK[e])


def effective_effort(task: str, purpose: str, configured: str | None) -> str | None:
    """The effort to send for this call: the higher of the configured value and the floor. None =
    send nothing."""
    base = configured if configured in RANK else None
    floor = floor_for(task, purpose)
    best = max((base or "none", floor), key=lambda e: RANK[e])
    return None if best == "none" else best


def output_budget(requested: int, effort: str | None, model_limit: int) -> int:
    return min(model_limit, requested * HEADROOM.get(effort or "none", 1))


def assert_endpoint_compatible(*, api: str, uses_tools: bool, effort: str | None) -> None:
    """Chat Completions documents a restriction on function calling with reasoning effort other than
    "none"."""
    if api == "chat" and uses_tools and effort not in (None, "none"):
        raise ValueError("a tool-using call with reasoning must use the Responses API")
