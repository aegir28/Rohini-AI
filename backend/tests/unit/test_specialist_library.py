"""The specialist library (registry/agents.yaml): every entry is a complete, validated, runnable specialist.

Per-entry checks run for ALL registered specialists. They prove the entries are structurally complete and execute through
the generic pipeline with the offline provider. They do NOT prove medical knowledge: every entry is `structural` and the
tests say so (see `test_every_entry_is_honestly_labelled_structural`)."""

import re
from pathlib import Path
from typing import get_args

import pytest
import yaml

from app.agents.catalogs import Catalogs
from app.agents.contracts import AgentSpec, CaseSection, SpecialtyGroup, Trigger
from app.agents.prompts import PromptStore
from app.agents.registry import RegistryError, SpecialtyRegistry
from app.orchestration.promptstore import specialist_prompt
from app.router.signals import BUILTIN_SIGNALS, SignalExtractor
from tests.orch_support import drive, make_rig
from tests.specialist_support import load_cases

pytestmark = pytest.mark.anyio

REPO = Path(__file__).resolve().parents[3]
REGISTRY = SpecialtyRegistry.from_file()
SPECS = REGISTRY.specs()
CATALOGS = Catalogs.from_files()
KNOWN_SIGNALS = SignalExtractor.from_file().lexicon_signals | BUILTIN_SIGNALS
PROMPT_HEADINGS = (
    "## Scope",
    "## Evidence to examine",
    "## Findings to extract",
    "## Uncertainty to preserve",
    "## Missing information that matters",
    "## Contradictions to flag",
    "## Questions you may raise",
    "## You must not",
)
# The target taxonomy: 51 perspectives in 22 groups.
TAXONOMY: dict[str, list[str]] = {
    "core_general": ["general_medicine", "family_medicine", "emergency_medicine"],
    "medication": ["medication_safety"],
    "cardiovascular": [
        "cardiology",
        "electrophysiology",
        "interventional_cardiology",
        "cardiothoracic_surgery",
    ],
    "neurology": ["neurology", "neurosurgery", "neuro_radiology"],
    "musculoskeletal": ["orthopedics", "spine_surgery", "sports_medicine", "rheumatology"],
    "cancer": ["medical_oncology", "surgical_oncology", "radiation_oncology", "hematology"],
    "gastrointestinal_liver": ["gastroenterology", "hepatology", "gi_surgery"],
    "endocrine_metabolic": ["endocrinology", "diabetology"],
    "kidney_urinary": ["nephrology", "urology"],
    "respiratory": ["pulmonology"],
    "womens_health": ["obstetrics", "gynecology", "reproductive_medicine"],
    "children": ["pediatrics", "pediatric_surgery", "pediatric_cardiology"],
    "imaging": ["radiology", "interventional_radiology"],
    "lab_tissue": ["pathology", "hematopathology"],
    "ent_eye": ["ent", "ophthalmology"],
    "skin": ["dermatology"],
    "mental_health": ["psychiatry", "clinical_psychology"],
    "infectious_immune": ["infectious_disease", "immunology", "allergy"],
    "older_adults": ["geriatrics"],
    "pain_procedural": ["pain_medicine", "anesthesiology"],
    "rehabilitation_supportive": ["rehabilitation", "palliative_care"],
    "dental_oral": ["dentistry_oral_medicine"],
}
PROVIDER_WORDS = re.compile(
    r"openai|anthropic|claude|gemini|vertex|deepseek|qwen|moonshot|kimi|minimax|zhipu|glm", re.I
)


def ids(specs: list[AgentSpec] = SPECS) -> list[str]:
    return [s.id for s in specs]


# ── the library as a whole ─────────────────────────────────────────────────────────────────────────
def test_the_library_matches_the_target_taxonomy_exactly() -> None:
    by_group: dict[str, list[str]] = {}
    for spec in SPECS:
        by_group.setdefault(spec.group or "none", []).append(spec.id)
    assert {g: sorted(v) for g, v in by_group.items()} == {g: sorted(v) for g, v in TAXONOMY.items()}
    assert len(SPECS) == 51 == sum(len(v) for v in TAXONOMY.values())
    assert set(by_group) <= set(get_args(SpecialtyGroup))
    assert len(ids()) == len(set(ids()))


def test_every_entry_is_honestly_labelled_structural() -> None:
    """No specialist claims a medical-knowledge benchmark or clinical review it does not have."""
    assert {s.capability_status for s in SPECS} == {"structural"}


def test_only_medication_safety_is_a_capability_with_a_structured_extension() -> None:
    assert [s.id for s in SPECS if s.kind == "capability"] == ["medication_safety"]
    assert [s.id for s in SPECS if s.extension != "none"] == ["medication_safety"]


def test_registered_prompt_folders_and_entries_are_one_to_one() -> None:
    folders = {
        p.name
        for p in (REPO / "backend/app/agents/prompts").iterdir()
        if p.is_dir() and p.name != "__pycache__"
    }
    # The generalist pipeline mode keeps its three prompt folders here too (registry/generalists.yaml).
    generalists = {
        a["id"] for a in yaml.safe_load((REPO / "registry/generalists.yaml").read_text())["agents"]
    }
    assert folders == set(ids()) | generalists


def test_the_hierarchy_has_no_orphans_and_stays_two_levels_deep() -> None:
    for spec in SPECS:
        if spec.kind == "subspecialty":
            parent = REGISTRY.spec(spec.parent or "")
            assert parent.kind == "specialty"
        else:
            assert spec.parent is None


def test_the_catalogs_are_honest_about_what_stands_behind_each_name() -> None:
    assert {t.status for t in CATALOGS.tools.values()} == {"declared_not_implemented"}
    assert {s.status for s in CATALOGS.evidence_scopes.values()} == {"no_corpus"}
    used_tools = {t for s in SPECS for t in s.tools}
    used_scopes = {x for s in SPECS for x in s.evidence_scopes}
    assert used_tools == set(CATALOGS.tools) and used_scopes == set(CATALOGS.evidence_scopes)


def test_the_shipped_registry_is_validated_against_its_catalogs() -> None:
    assert REGISTRY.catalogs is not None
    spec = SPECS[0]
    with pytest.raises(RegistryError, match="agent_tool_unknown"):
        SpecialtyRegistry([spec.model_copy(update={"tools": ["no_such_tool"]})], CATALOGS)
    with pytest.raises(RegistryError, match="agent_scope_unknown"):
        SpecialtyRegistry([spec.model_copy(update={"evidence_scopes": ["no_such_scope"]})], CATALOGS)


def test_tool_permissions_are_per_specialty_not_a_blanket_grant() -> None:
    tools = {s.id: set(s.tools) for s in SPECS}
    assert all(t and t < set(CATALOGS.tools) for t in tools.values())  # nobody gets every tool
    assert len({frozenset(t) for t in tools.values()}) > 3  # and the sets differ
    assert tools["radiology"] == {"document_retrieval", "evidence_search", "citation_resolver"}
    assert {"evidence_search", "lab_reference", "medication_info", "calculator"} <= tools["cardiology"]
    assert tools["medication_safety"] == {"medication_info", "evidence_search", "document_retrieval"}
    assert tools["pathology"] == {"document_retrieval", "evidence_search", "lab_reference"}


def test_no_registry_or_prompt_text_names_a_model_provider() -> None:
    text = (REPO / "registry/agents.yaml").read_text() + (REPO / "registry/evidence_scopes.yaml").read_text()
    text += (REPO / "registry/tools.yaml").read_text()
    for path in (REPO / "backend/app/agents/prompts").glob("*/v1.md"):
        text += path.read_text()
    assert not PROVIDER_WORDS.search(text)


def test_the_registry_reports_a_trigger_on_a_signal_nobody_produces() -> None:
    spec = SPECS[0].model_copy(
        update={"triggers": [Trigger(signal="no_such_signal", priority="optional", reason="Never fires.")]}
    )
    assert SpecialtyRegistry([spec]).unknown_signals(KNOWN_SIGNALS) == ["no_such_signal"]
    assert REGISTRY.unknown_signals(SignalExtractor.from_file().signal_names) == []


async def test_the_orchestrator_refuses_to_start_with_a_trigger_that_can_never_fire() -> None:
    spec = SPECS[0].model_copy(
        update={"triggers": [Trigger(signal="no_such_signal", priority="optional", reason="Never fires.")]}
    )
    rig = await make_rig()
    from app.orchestration.service import OrchestrationService

    with pytest.raises(ValueError, match="agent_signal_unknown: no_such_signal"):
        OrchestrationService(
            rig.service._store,
            rig.service._gw,
            SpecialtyRegistry([spec]),
            rig.service._policy,
            rig.service._extractor,
            rig.service._wf,
        )


def test_every_registered_signal_and_all_of_exists() -> None:
    used = {t.signal for s in SPECS for t in s.triggers} | {
        a for s in SPECS for t in s.triggers for a in t.all_of
    }
    assert used <= KNOWN_SIGNALS
    assert used >= KNOWN_SIGNALS - BUILTIN_SIGNALS  # no orphan lexicon: every word list is used by someone


# ── every entry ────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture(params=SPECS, ids=ids())
def spec(request: pytest.FixtureRequest) -> AgentSpec:
    return request.param  # type: ignore[no-any-return]


def test_entry_is_a_valid_complete_specialist(spec: AgentSpec) -> None:
    again = AgentSpec.model_validate(spec.model_dump())
    assert again == spec
    assert spec.enabled and spec.tier in (1, 2, 3) and spec.prompt_mode == "file"
    assert spec.input_schema == "specialty_input.v1" and spec.output_schema == "specialist_report.v1"
    assert (
        spec.description.strip()
        and spec.focus.strip().endswith(".")
        and spec.group in get_args(SpecialtyGroup)
    )
    assert spec.max_output_tokens >= 256 and spec.timeout_s >= 5


def test_entry_has_a_written_prompt_with_every_required_section(spec: AgentSpec) -> None:
    prompt = PromptStore().get(spec.id, spec.prompt_version)
    for heading in PROMPT_HEADINGS:
        assert heading in prompt.text, heading
    assert prompt.text.startswith(f"# {spec.name} perspective")
    sections = re.split(r"^## ", prompt.text, flags=re.M)[1:]
    for section in sections:
        title, *body = section.splitlines()
        lines = [ln for ln in body if ln.strip()]
        assert lines and (title == "Scope" or any(ln.startswith("- ") for ln in lines)), title
    # The prompt states what the specialist must not do, in addition to the shared rules.
    assert "diagnose, prescribe" in prompt.text.lower() and "must not" in prompt.text.lower()
    assert all(rule in prompt.text for rule in spec.safety_rules)


def test_entry_composes_with_the_shared_rules_and_never_replaces_them(spec: AgentSpec) -> None:
    store = PromptStore()
    text = specialist_prompt(
        spec.focus,
        medication=spec.extension == "medication_review",
        specialty_text=store.get(spec.id, spec.prompt_version).text,
        context=spec.context_requirements,
        safety_rules=spec.safety_rules,
    ).text
    assert text.startswith("You are one perspective in a team")  # the shared base is first, untouched
    assert "You are an AI, not a doctor" in text and spec.focus in text
    assert text.index("Your specialty guidance") > text.index("Never tell the person to start, stop, change")
    assert ("medicine perspective" in text) == (spec.extension == "medication_review")
    assert "Limits specific to your perspective" in text


def test_entry_routing_metadata_is_valid(spec: AgentSpec) -> None:
    assert spec.triggers, "a specialist with no trigger can never be selected"
    for trigger in spec.triggers:
        assert isinstance(trigger, Trigger) and trigger.reason.strip().endswith(".")
        assert trigger.signal in KNOWN_SIGNALS and set(trigger.all_of) <= KNOWN_SIGNALS
        assert trigger.signal not in trigger.all_of
    assert {t.priority for t in spec.triggers} <= {"mandatory", "optional"}


def test_entry_has_specialty_specific_safety_rules(spec: AgentSpec) -> None:
    assert spec.safety_rules and all(len(r) > 40 for r in spec.safety_rules)


def test_entry_has_evidence_scopes_tools_and_context_requirements(spec: AgentSpec) -> None:
    assert spec.evidence_scopes and set(spec.evidence_scopes) <= set(CATALOGS.evidence_scopes)
    assert spec.tools and set(spec.tools) <= set(CATALOGS.tools)
    assert spec.context_requirements and set(spec.context_requirements) <= set(get_args(CaseSection))
    assert not PROVIDER_WORDS.search(" ".join([spec.name, spec.description, spec.focus, *spec.safety_rules]))


def test_entry_is_covered_by_a_synthetic_benchmark_case(spec: AgentSpec) -> None:
    cases = {c["id"]: c for c in load_cases()}
    assert spec.routing_cases, "every specialist appears in at least one golden routing case"
    for case_id in spec.routing_cases:
        assert spec.id in cases[case_id]["expect_selected"]


async def test_entry_executes_through_the_generic_path_with_the_offline_provider(spec: AgentSpec) -> None:
    """Run ONLY this specialist (made unconditional) through every real stage: its prompt is the one the provider
    receives, its report passes the shared contract, and it flows to review, verification and the report."""
    solo = spec.model_copy(
        update={
            "triggers": [Trigger(signal="always", priority="mandatory", reason="Selected for this test.")]
        }
    )
    others = [s for s in SPECS if s.id != spec.id]
    registry = SpecialtyRegistry([solo, *others], CATALOGS)
    rig = await make_rig(registry=registry, enabled=(spec.id,))
    result = await drive(rig)
    assert result["specialist_fanout"] == "ok" and result["specialist_collect"] == "ok"
    assert result["finish"] in ("complete", "partial")
    artifact = await rig.store.get_artifact(rig.run_id, "specialist", spec.id)
    assert artifact is not None and artifact.payload["status"] == "ok"
    report = artifact.payload["report"]
    assert report["specialist"] == spec.id and report["schema_version"] == "specialist_report.v1"
    assert report["name"] == spec.name and report["version"] == spec.version
    system = next(
        "\n".join(m.content for m in r.messages)
        for r in rig.provider.requests
        if r.schema_name == "SpecialistModelOutput"
    )
    assert f"# {spec.name} perspective" in system and "You are an AI, not a doctor" in system


def test_registry_files_parse_as_plain_yaml() -> None:
    raw = yaml.safe_load((REPO / "registry/agents.yaml").read_text())
    assert raw["version"] == 2 and len(raw["agents"]) == 51


# ── catalogs and the new entry fields are validated ────────────────────────────────────────────────
def test_bad_catalog_files_are_refused(tmp_path: Path) -> None:
    from app.agents.catalogs import CatalogError

    good_tools = (REPO / "registry/tools.yaml").read_text()
    good_scopes = (REPO / "registry/evidence_scopes.yaml").read_text()
    (tmp_path / "scopes.yaml").write_text(good_scopes)
    for body in (
        "version: 2\ntools: {}\n",
        "version: 1\ntools: {x: {description: d, status: invented}}\n",
        "version: 1\ntools: {x: {description: '', status: implemented}}\n",
        "not: yaml: [",
    ):
        (tmp_path / "tools.yaml").write_text(body)
        with pytest.raises(CatalogError, match="catalog_invalid"):
            Catalogs.from_files(tmp_path / "tools.yaml", tmp_path / "scopes.yaml")
    (tmp_path / "tools.yaml").write_text(good_tools)
    assert Catalogs.from_files(tmp_path / "tools.yaml", tmp_path / "scopes.yaml").tools


def test_a_registry_file_with_an_unknown_tool_or_group_does_not_load(tmp_path: Path) -> None:
    raw = yaml.safe_load((REPO / "registry/agents.yaml").read_text())
    for tweak in (
        {"tools": ["no_such_tool"]},
        {"evidence_scopes": ["no_such_scope"]},
        {"group": "no_such_group"},
        {"capability_status": "expert"},
        {"context_requirements": ["no_such_section"]},
        {"unknown_field": 1},
    ):
        entry = dict(raw["agents"][0]) | tweak
        (tmp_path / "agents.yaml").write_text(yaml.safe_dump({"version": 2, "agents": [entry]}))
        (tmp_path / "tools.yaml").write_text((REPO / "registry/tools.yaml").read_text())
        (tmp_path / "evidence_scopes.yaml").write_text((REPO / "registry/evidence_scopes.yaml").read_text())
        with pytest.raises(
            RegistryError, match=r"agent_registry_invalid|agent_tool_unknown|agent_scope_unknown"
        ):
            SpecialtyRegistry.from_file(tmp_path / "agents.yaml")


def test_an_entry_may_not_list_a_tool_or_scope_twice() -> None:
    spec = SPECS[0]
    with pytest.raises(RegistryError, match="agent_registry_invalid"):
        SpecialtyRegistry([spec.model_copy(update={"tools": ["calculator", "calculator"]})], CATALOGS)
