"""A specialist that needs longer than the rest (Medication Safety) gets its own item time; nobody else does.

Medication Safety writes the largest strict answer and is the one most likely to need its validation re-ask, so the
shared 50 s of work was not enough (`item_deadline_exceeded` at about 51 s). The override changes only its time.
"""

import pytest

from app.orchestration.policy import OrchestrationPolicy, Specialists
from app.orchestration.runner import RunnerConfig
from tests.orch_support import make_rig

pytestmark = pytest.mark.anyio

POLICY = OrchestrationPolicy.from_file()
SP = POLICY.specialists


def test_the_shipped_configuration_gives_only_medication_safety_a_longer_item_time() -> None:
    assert SP.item_timeout_overrides == {"medication_safety": 120}
    assert SP.item_timeout_seconds == 60  # everyone else is unchanged


async def test_the_override_is_what_the_item_waits_for_and_what_the_backend_works_for() -> None:
    rig = await make_rig()
    service = rig.service
    assert service._item_timeout("medication_safety") == 120
    assert service._item_budget("medication_safety") == 120 - SP.item_deadline_margin_seconds
    for other in ("cardiology", "family_medicine", "general_medicine", "orthopedics"):
        assert service._item_timeout(other) == 60
        assert service._item_budget(other) == 60 - SP.item_deadline_margin_seconds


def test_the_longer_item_still_fits_inside_the_run_deadline_with_the_protected_stages_kept() -> None:
    runner = RunnerConfig()
    longest = max(SP.item_timeout_overrides.values())
    # specialists are cut off `protected_reserve_seconds` before the hard deadline; one item must fit in that window
    assert longest < runner.hard_deadline_seconds - runner.protected_reserve_seconds
    # and the fan-out as a whole (its budget plus the item that started last) stays inside its 900 s allowance
    assert SP.stage_time_budget_seconds + longest <= 900
    # a first attempt, the longest pause and one more attempt still fit in the longer budget
    assert (
        SP.transient_backoff_seconds + SP.min_attempt_window_seconds
        < longest - SP.item_deadline_margin_seconds
    )


def test_an_override_with_no_room_for_one_attempt_is_refused() -> None:
    with pytest.raises(ValueError, match="no room for one attempt"):
        Specialists.model_validate(
            {
                "item_deadline_margin_seconds": 20,
                "min_attempt_window_seconds": 45,
                "item_timeout_overrides": {"x": 60},
            }
        )


async def test_an_override_never_shortens_a_larger_shared_item_time() -> None:
    rig = await make_rig()
    rig.service._policy = rig.service._policy.model_copy(
        update={
            "specialists": rig.service._policy.specialists.model_copy(update={"item_timeout_seconds": 300})
        }
    )
    assert rig.service._item_timeout("medication_safety") == 300  # the larger value wins
    assert rig.service._item_timeout("cardiology") == 300
