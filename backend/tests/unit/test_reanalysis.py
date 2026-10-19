"""Re-analysis: quick (reuse the cached reading of documents and images) versus full (read everything again), the
person's note reaching the case, versions, and the "what changed" list."""

import json
from typing import Any

import pytest

from app.agents.registry import SpecialtyRegistry
from app.ai.providers.fake import FakeProvider
from app.casemodel.changes import what_changed
from app.orchestration.service import OrchestrationService
from app.orchestration.starter import REUSED_KINDS
from app.orchestration.workflows import WorkflowRegistry
from tests.ai_support import make_gateway
from tests.docs_support import make_pdf
from tests.orch_support import (
    CASE,
    DOC,
    OWNER,
    PAGE,
    FakeStorage,
    Rig,
    default_responder,
    drive,
    make_rig,
    test_policy,
)

pytestmark = pytest.mark.anyio


async def again(first: Rig, mode: str, note: str | None, *, key: str) -> Rig:
    """A second `case_analysis` run on the SAME store, started the way the starter does it."""
    store = first.store
    workflows = WorkflowRegistry.from_file()
    definition = workflows.get("case_analysis")
    run_id, _ = await store.create_run(
        OWNER, CASE, key, definition.id, definition.stage_ids, definition.version, first.run_id, mode, note
    )
    if mode == "quick":
        await store.copy_artifacts(first.run_id, run_id, REUSED_KINDS, skip_keys=("own_description",))
    provider = FakeProvider(responder=default_responder(None))
    gateway, provider, sink, _ = make_gateway(provider)
    service = OrchestrationService(
        store,
        gateway,
        SpecialtyRegistry.from_file().with_enabled({"general_medicine", "medication_safety"}),
        test_policy(),
        first.service._extractor,
        workflows,
        storage=FakeStorage({DOC: make_pdf([PAGE])}),
    )
    rig = Rig(service, store, provider, run_id, sink)
    await drive(rig)
    return rig


def stages(rig: Rig, purpose: str) -> int:
    return sum(1 for r in rig.usage.records if getattr(r, "stage", None) == purpose or purpose in str(r))


def artifact(rig: Rig, kind: str, key: str = "-") -> Any:
    return rig.store.artifacts.get((rig.run_id, kind, key))


async def test_quick_reuses_the_reading_and_full_reads_everything_again() -> None:
    first = await make_rig()
    await drive(first)
    quick = await again(first, "quick", None, key="reanalysis-quick-1")
    full = await again(first, "full", None, key="reanalysis-full-01")
    # the document's text and facts exist in the quick run without any extraction call being made for them
    assert (
        artifact(quick, "document_text", str(DOC)) is not None
        and artifact(quick, "facts", str(DOC)) is not None
    )
    q_calls = [c for c in quick.provider.requests]
    f_calls = [c for c in full.provider.requests]
    assert len(q_calls) < len(f_calls), "a quick re-analysis makes fewer model calls than a full one"
    assert not any("docintel.facts" in json.dumps(str(c)) for c in q_calls if "[page 1]" in str(c)), (
        "no re-extraction"
    )


async def test_the_note_reaches_the_case_the_specialists_and_the_report() -> None:
    first = await make_rig()
    await drive(first)
    note = "I forgot to mention I travelled last week. Please focus on my cough."
    rig = await again(first, "quick", note, key="reanalysis-note-01")
    ctx = artifact(rig, "case_context")
    assert ctx is not None and ctx.payload["reanalysis_note"] == note
    own = artifact(rig, "document_text", "own_description")
    assert own is not None and "travelled last week" in json.dumps(own.payload), (
        "added as the person's own words"
    )
    seen = [json.dumps(str(c)) for c in rig.provider.requests]
    assert any("NOTE FROM THE PERSON" in s and "travelled last week" in s for s in seen), (
        "passed to the specialists"
    )


async def test_a_reanalysis_says_what_changed_and_applies_the_newest_checks() -> None:
    first = await make_rig()
    await drive(first)
    rig = await again(first, "quick", None, key="reanalysis-diff-01")
    changed = artifact(rig, "what_changed")
    assert changed is not None and changed.payload["baseline_run_id"] == str(first.run_id)
    assert changed.payload["lines"], "at least the line saying nothing important changed"
    assert artifact(rig, "quality_log") is not None, "the final quality checker ran on the new review too"
    record = rig.store.runs[rig.run_id].record
    assert (record.reanalysis_mode, record.user_note, record.baseline_run_id) == ("quick", None, first.run_id)


def test_what_changed_in_simple_words_in_each_language() -> None:
    old = {
        "bullets": [{"text": {"simple": "A document is dated before the injury."}}],
        "next_steps": [],
        "alerts": [],
        "gaps": [],
        "questions": {"current": [{"text": "Which tests next?"}], "second": []},
        "cards": [{"id": "discuss", "label": {"en": "Items to discuss"}, "value": "3"}],
    }
    new = {
        "bullets": [{"text": {"simple": "Today is day 17 of your illness."}}],
        "next_steps": [],
        "alerts": [],
        "gaps": [],
        "questions": {"current": [{"text": "Do I need a chest X-ray?"}], "second": []},
        "cards": [{"id": "discuss", "label": {"en": "Items to discuss"}, "value": "5"}],
    }
    lines = what_changed(old, new, "en")
    assert "New: Today is day 17 of your illness." in lines
    assert "No longer shown: A document is dated before the injury." in lines
    assert "New question for your current doctor: Do I need a chest X-ray?" in lines
    assert any("changed from 3 to 5" in x for x in lines)
    assert what_changed(new, new, "en") == ["Nothing important changed."]
    assert what_changed(new, new, "hi") != ["Nothing important changed."]
