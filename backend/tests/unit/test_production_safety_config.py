"""The production-safety configuration for the 51-specialist canary, checked as configuration.

The numbers are not claims about the provider: they are explicit, adjustable values in `render.yaml` and the
`registry/` files, and these tests pin the RELATIONSHIPS that keep a run bounded (an item answers before n8n gives up,
the model-heavy stages fit inside n8n's 3600 s, the per-run budget covers the realistic cost scenarios without being a
blank cheque, the limiter stays under the provider limit that was reported)."""

from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from app.ai.registry import ModelRegistry
from app.core.config import Settings
from app.orchestration.policy import OrchestrationPolicy
from app.orchestration.workflows import WorkflowRegistry, resolved
from tests.ai_support import REGISTRY_FILE

REPO = Path(__file__).resolve().parents[3]
N8N_EXECUTION_LIMIT_S = 3600  # advisorai-00-master.json settings.executionTimeout
REPORTED_PROVIDER_RPM = (
    500  # NOT verified from the repository: the OpenAI account's tier must be checked; 60 is a modest share
)
POLICY = OrchestrationPolicy.from_file()


def render_env() -> dict[str, str]:
    raw = yaml.safe_load((REPO / "render.yaml").read_text(encoding="utf-8"))
    return {e["key"]: str(e["value"]) for e in raw["services"][0]["envVars"] if "value" in e}


def the_master_workflow_limit() -> int:
    import json

    master = json.loads((REPO / "n8n/workflows/advisorai-00-master.json").read_text(encoding="utf-8"))
    return int(master["settings"]["executionTimeout"])


# ── the canary configuration is explicit ────────────────────────────────────────────────────────────
def test_the_canary_limits_are_set_explicitly_in_the_deployment_blueprint() -> None:
    env = render_env()
    for key in (
        "ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE",
        "ADVISORAI_AI_MAX_CONCURRENT_REQUESTS",
        "ADVISORAI_AI_REQUEST_TIMEOUT_SECONDS",
        "ADVISORAI_AI_RUN_BUDGET_USD",
        "ADVISORAI_AI_DAILY_BUDGET_INR",
    ):
        assert key in env, f"{key} must not rely on an in-code default"


def test_the_request_rate_stays_under_the_reported_provider_limit_and_matches_the_parallelism() -> None:
    env = render_env()
    rpm, concurrent = (
        int(env["ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE"]),
        int(env["ADVISORAI_AI_MAX_CONCURRENT_REQUESTS"]),
    )
    assert 0 < rpm < REPORTED_PROVIDER_RPM, "a conservative share, never the whole reported limit"
    assert POLICY.limits.max_parallel_agents <= concurrent, (
        "n8n never starts more items than requests may fly"
    )
    assert POLICY.limits.max_parallel_agents == 51  # all 51 specialists in one batch


def test_the_canary_environment_is_a_valid_configuration() -> None:
    env = render_env()
    s = Settings(
        _env_file=None,
        ai_provider_requests_per_minute=int(env["ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE"]),
        ai_max_concurrent_requests=int(env["ADVISORAI_AI_MAX_CONCURRENT_REQUESTS"]),
        ai_request_timeout_seconds=float(env["ADVISORAI_AI_REQUEST_TIMEOUT_SECONDS"]),
        ai_run_budget_usd=Decimal(env["ADVISORAI_AI_RUN_BUDGET_USD"]),
        ai_daily_budget_inr=Decimal(env["ADVISORAI_AI_DAILY_BUDGET_INR"]),
    )
    worst_call = s.ai_request_timeout_seconds * s.ai_max_attempts * (s.ai_schema_retries + 1)
    assert s.ai_budget_reservation_ttl_seconds > worst_call


# ── time: an item answers before n8n gives up; the model-heavy stages fit inside n8n's limit ──────────
def test_the_outer_n8n_limit_is_the_one_this_configuration_was_checked_against() -> None:
    assert the_master_workflow_limit() == N8N_EXECUTION_LIMIT_S


def test_every_item_is_answered_by_the_backend_before_n8n_would_give_up() -> None:
    sp = POLICY.specialists
    assert sp.item_timeout_seconds == 60
    backend_budget = sp.item_timeout_seconds - sp.item_deadline_margin_seconds
    assert backend_budget >= sp.min_attempt_window_seconds, "room for at least one whole attempt"
    assert backend_budget < sp.item_timeout_seconds
    # a first attempt, then the longest allowed pause and one more attempt, still fit (the retry rule checks exactly this)
    assert sp.transient_backoff_seconds + sp.min_attempt_window_seconds < backend_budget


def stage_ceilings() -> dict[str, int]:
    wf = WorkflowRegistry.from_file().get("case_analysis")
    out = {}
    for stage in wf.stages:
        _, _, timeout = resolved(stage, POLICY)
        out[stage.id] = timeout
    return out


def test_the_fan_out_stage_outlasts_its_budget_plus_the_last_item_that_starts() -> None:
    """The fan-out stage must end by itself when its time budget is used up (plus the item that started just before
    it), never by its stage timeout: a critical stage that times out stops the run before the report is built. The
    timeout is read from the real workflow file, so a missing `timeout_seconds` (the 90 s default) fails here."""
    sp = POLICY.specialists
    longest_item = max([sp.item_timeout_seconds or 0, *sp.item_timeout_overrides.values()])
    wf = WorkflowRegistry.from_file().get("case_analysis")
    stage = next(s for s in wf.stages if s.id == "specialist_fanout")
    assert stage.timeout_seconds is not None, "the fan-out stage needs its own timeout_seconds"
    assert stage.timeout_seconds >= sp.stage_time_budget_seconds + longest_item


def test_interim_review_and_final_report_have_their_own_bounded_timeouts() -> None:
    wf = WorkflowRegistry.from_file().get("case_analysis")
    own = {s.id: s.timeout_seconds for s in wf.stages if s.timeout_seconds is not None}
    assert set(own) >= {"interim_review", "final_report"}
    assert own["interim_review"] > POLICY.timeouts.interim_review_seconds + 15, (
        "the stage outlasts its budget"
    )
    assert own["final_report"] > POLICY.timeouts.report_simplify_seconds + 15
    assert all(30 < t <= 900 for t in own.values()), "bounded, never open-ended"
    assert POLICY.timeouts.interim_review_seconds > 0 and POLICY.timeouts.report_simplify_seconds > 0


def test_reading_images_has_its_own_bounded_time_inside_the_stage_timeout() -> None:
    wf = WorkflowRegistry.from_file().get("case_analysis")
    own = {s.id: s.timeout_seconds for s in wf.stages if s.timeout_seconds is not None}
    assert POLICY.timeouts.image_analysis_seconds > 0
    assert own["document_text"] > POLICY.timeouts.image_analysis_seconds + 15, (
        "the stage outlasts the image budget"
    )
    second = WorkflowRegistry.from_file().get("second_opinion")
    assert {s.id: s.timeout_seconds for s in second.stages}["document_text"] == own["document_text"]


def test_the_model_heavy_stages_fit_inside_the_n8n_execution_limit_with_room_to_spare() -> None:
    wf = WorkflowRegistry.from_file().get("case_analysis")
    ceilings = stage_ceilings()
    heavy = sum(ceilings[s.id] for s in wf.stages if s.uses_model)
    assert heavy <= N8N_EXECUTION_LIMIT_S - 600, f"{heavy} s of model stages leaves too little for the rest"
    # the fan-out budget (90 s) plus the longest item that can start just before it (Medication Safety, 120 s)
    assert ceilings["specialist_fanout"] == 210


def test_a_fan_out_budget_is_long_enough_for_every_specialist_at_the_configured_rate() -> None:
    """51 specialists at 12 requests/minute need about 4.3 minutes of request slots; the budget is far above that."""
    rpm = int(render_env()["ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE"])
    minutes_needed = 51 / rpm * 1.5  # one request per specialist plus 50% for retries and re-asks
    assert POLICY.specialists.stage_time_budget_seconds >= minutes_needed * 60 * 2


# ── cost: the explicit per-run budget covers the realistic scenarios and is not a blank cheque ────────
def scenario_costs() -> dict[str, Decimal]:
    spec = ModelRegistry.from_file(REGISTRY_FILE).resolve("gemini", 2)
    price_in, price_out = (
        spec.input_per_mtok_usd / Decimal(1_000_000),
        spec.output_per_mtok_usd / Decimal(1_000_000),
    )

    def case(facts: int, *, rounds: Decimal = Decimal(1), out_tokens: int = 450) -> Decimal:
        per_in = 1_900 + 170 * facts  # measured 2.1-2.3k for a 2-fact case; about 170 tokens per further fact
        specialists = 51 * rounds * (per_in * price_in + out_tokens * price_out)
        others = (
            Decimal("0.03") if facts >= 60 else Decimal("0.014")
        )  # extraction, review batches, questions, rewrite
        return specialists + others

    return {
        "normal": case(20),
        "large": case(60),
        "every specialist re-asked once (large)": case(60, rounds=Decimal(2)),
        "transient retries re-billing 20% of specialists (large)": case(60, rounds=Decimal("1.2")),
        "stress: every call twice, long answers (large)": case(60, rounds=Decimal(2), out_tokens=900),
    }


def test_the_run_budget_covers_every_realistic_scenario() -> None:
    budget = Decimal(render_env()["ADVISORAI_AI_RUN_BUDGET_USD"])
    for name, cost in scenario_costs().items():
        assert budget >= cost, f"{name}: ${cost:.2f} exceeds the ${budget} per-run budget"


def test_the_run_budget_is_not_a_blank_cheque() -> None:
    budget = Decimal(render_env()["ADVISORAI_AI_RUN_BUDGET_USD"])
    costs = scenario_costs()
    assert budget <= 5 * costs["large"], "a runaway loop must hit the cap within a few times a large case"
    assert budget < Decimal("1.50")


def test_the_gemini_price_used_for_the_estimate_is_the_registry_price() -> None:
    spec = ModelRegistry.from_file(REGISTRY_FILE).resolve("gemini", 2)
    assert (spec.input_per_mtok_usd, spec.output_per_mtok_usd) == (Decimal("0.25"), Decimal("1.50"))


@pytest.mark.parametrize("name", ["interim_review", "final_report"])
def test_the_stage_timeout_is_a_valid_per_stage_override(name: str) -> None:
    wf = WorkflowRegistry.from_file().get("case_analysis")
    stage = next(s for s in wf.stages if s.id == name)
    assert resolved(stage, POLICY)[2] == stage.timeout_seconds
