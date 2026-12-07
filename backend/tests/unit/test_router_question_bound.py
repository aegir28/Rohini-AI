"""The procedure a person asks a second opinion about must survive the active-agent cap."""

from app.router.contracts import Candidate
from app.router.router import Router


def test_question_bound_optional_beats_better_supported_optional_ones_at_the_cap() -> None:
    router = Router.__new__(Router)
    router._max_active = 3
    cands = [
        Candidate("general_medicine", "mandatory", "always", "rules", 1),
        Candidate("radiology", "optional", "scan", "rules", 9),
        Candidate("nephrology", "optional", "kidney", "rules", 5),
        Candidate("interventional_cardiology", "optional", "stent proposed", "rules", 1, True),
    ]
    kept, dropped = router._cap(cands)
    kept_ids = [c.specialty for c in kept]
    assert "interventional_cardiology" in kept_ids
    assert kept_ids == ["general_medicine", "radiology", "interventional_cardiology"]
    assert [c.specialty for c in dropped] == ["nephrology"]
