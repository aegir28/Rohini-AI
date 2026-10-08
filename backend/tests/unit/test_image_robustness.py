"""Image reads are paid model calls: a retry of any stage after the images were read must not read them again, a
photo that cannot be read must not stop the case, and pixels must never be reachable outside synthetic-only mode."""

import pytest

from app.agents.registry import SpecialtyRegistry
from app.ai.types import ModelRequest
from tests import image_cases as ic
from tests.image_support import analysis, spec
from tests.journey_support import Case, run_case
from tests.orch_support import Rig, drive

pytestmark = pytest.mark.anyio


def _vision_requests(rig: Rig) -> list[ModelRequest]:
    return [r for r in rig.provider.requests if r.images]


async def test_running_the_whole_run_again_reads_no_image_a_second_time() -> None:
    rig, _ = await run_case(ic.wound_case())
    before = len(_vision_requests(rig))
    assert before == 1
    await drive(rig)  # every stage is answered from what is stored (a retry from n8n)
    await rig.service.run_stage(rig.run_id, "document_text")
    assert len(_vision_requests(rig)) == before


async def test_the_document_stage_again_reads_only_the_image_that_was_not_read() -> None:
    good = spec(1, "jpeg", analysis("wound", observations=(("A red area is visible.", "high"),)))
    bad = spec(2, "png", None)  # the vision model returns something that is not valid
    case = Case(
        name="one_good_one_bad",
        pages=[],
        doc_facts=[],
        own_text="My leg wound looks worse this week and I want a second opinion on it.",
        images=[good, bad],
    )
    rig, results = await run_case(case)
    assert results.report is not None  # the unreadable photo did not stop the case
    first = {r.images[0].data for r in _vision_requests(rig)}
    count = len(_vision_requests(rig))
    await rig.service.run_stage(rig.run_id, "document_text")
    again = _vision_requests(rig)
    assert good.data in first
    assert sum(1 for r in again if r.images[0].data == good.data) == sum(
        1 for r in again[:count] if r.images[0].data == good.data
    ), "the image that was already read is not read again"


async def test_a_case_whose_only_image_cannot_be_read_still_runs_all_51_specialists() -> None:
    rig, results = await run_case(ic.image_failure_case())
    stored = [k for (rid, kind, k) in rig.store.artifacts if rid == rig.run_id and kind == "specialist"]
    assert len(set(stored)) == len(SpecialtyRegistry.from_file().enabled_ids()) == 51
    assert results.report is not None
    assert any("could not be completed" in i.text for s in results.report.sections for i in s.items)


def _specialist_requests(rig: Rig) -> list[ModelRequest]:
    return [r for r in rig.provider.requests if r.schema_name == "SpecialistModelOutput"]


def _text(request: ModelRequest, role: str) -> str:
    return "\n".join(m.content for m in request.messages if m.role == role)


async def test_every_one_of_the_51_specialists_is_shown_the_case_and_the_image_evidence() -> None:
    rig, _ = await run_case(ic.wound_case())
    sent = _specialist_requests(rig)
    assert len(sent) == len(SpecialtyRegistry.from_file().enabled_ids()) == 51
    for request in sent:
        system, user = _text(request, "system"), _text(request, "user")
        assert "IMAGE EVIDENCE." in system, "the instructions for reading image observations"
        assert "IMG-001" in user, "the verified image observations"
        assert "CASE CONTEXT" in user and "EVIDENCE INDEX" in user and "ALLOWED REFERENCES" in user
        assert "wound" in user.lower(), "the person's own facts"
        assert not request.images, "pixels go only to the image reading, never to a specialist"


async def test_a_case_without_an_image_gets_exactly_the_old_specialist_prompt() -> None:
    case = Case(name="text", pages=[], doc_facts=[], own_text="I have been tired for two weeks.")
    rig, _ = await run_case(case)
    sent = _specialist_requests(rig)
    assert len(sent) == 51
    assert all("IMAGE EVIDENCE." not in _text(r, "system") and "IMG-" not in _text(r, "user") for r in sent)
