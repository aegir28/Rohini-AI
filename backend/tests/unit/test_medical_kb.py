"""The medical knowledge base (knowledge/medical) is connected to retrieval: parsed, cited, draft, scoped per
specialist, and kept out of anything that tells a person to start, stop or change a medicine."""

import re

import pytest

from app.agents.registry import SpecialtyRegistry
from app.evidence import kb_scopes, markdown_kb
from app.evidence.contracts import RetrievalQuery
from app.evidence.embedding import HashingEmbedder
from app.evidence.library import Library, load_library, passages
from app.evidence.vector import InMemoryVectorRetriever

pytestmark = pytest.mark.anyio

ENTRIES = markdown_kb.parse_all()
# Wording that would address the person ("you should start/stop ...") rather than describe background.
DIRECTIVE = re.compile(
    r"\b(you should (?:start|stop|take|increase|decrease)|you must (?:start|stop|take)|"
    r"(?:please )?(?:start|stop|increase|decrease|double) (?:taking )?your (?:medicine|tablet|dose|dosage))\b",
    re.I,
)


def test_every_entry_is_parsed_with_passages_and_valid_source_keys() -> None:
    assert len(ENTRIES) >= 200
    known = markdown_kb.known_source_keys()
    for e in ENTRIES:
        assert e["passages"], e["id"]
        assert e["keys"], f"{e['id']} cites no source"
        assert all(k in known for k in e["keys"]), (e["id"], [k for k in e["keys"] if k not in known])


def test_ids_are_unique_and_become_valid_library_sources() -> None:
    ids = [e["id"] for e in ENTRIES]
    assert len(ids) == len(set(ids))
    lib = load_library(packs=True)
    assert isinstance(lib, Library)
    kb = [s for s in lib.sources if s.id.startswith("kb.")]
    assert len(kb) == len(ENTRIES)
    assert all(s.scope.startswith("kb_") and s.licence == "sevoai-authored-summary" for s in kb)
    assert all("draft" in s.title and "draft" in (s.publisher or "") for s in kb), "everything stays draft"
    assert lib.library_version.endswith(f"+kb{markdown_kb.kb_version()}")


def test_no_passage_tells_a_person_to_start_stop_or_change_a_medicine() -> None:
    bad = [(e["id"], p[:80]) for e in ENTRIES for p in e["passages"] if DIRECTIVE.search(p)]
    assert not bad, bad


def test_every_specialist_has_knowledge_base_scopes_that_exist() -> None:
    enabled = set(SpecialtyRegistry.from_file().enabled_ids())
    assert enabled <= kb_scopes.specialists(), enabled - kb_scopes.specialists()
    existing = {s["scope"] for s in markdown_kb.library_sources()}
    for agent in kb_scopes.specialists():
        scopes = kb_scopes.scopes_for(agent)
        assert scopes and set(scopes) <= existing, (agent, set(scopes) - existing)


async def test_a_specialist_finds_the_entries_of_its_own_area_first() -> None:
    retriever = InMemoryVectorRetriever(HashingEmbedder(), load_library(packs=True))

    async def ids(text: str, agent: str) -> list[str]:
        hits = await retriever.retrieve(
            RetrievalQuery(text=text, k=5, origin="external_reference", scopes=kb_scopes.scopes_for(agent))
        )
        return [h.item.id.split("#")[0] for h in hits]

    dengue = await ids(
        "fever for 6 days with rash, platelet count falling, diclofenac prescribed", "infectious_disease"
    )
    assert "kb.inf-dengue" in dengue
    tb = await ids("cough for 3 weeks, weight loss, night sweats", "pulmonology")
    assert "kb.inf-tb-pulm" in tb
    # a specialist never gets passages from a part of the knowledge base outside its scopes
    assert all(i.split(".")[1].split("-")[0] in ("inf", "med", "lab", "syn") for i in dengue)


def test_the_passages_are_citable_with_a_stable_id() -> None:
    lib = load_library(packs=True)
    ids = {p.external.id for p in passages(lib)}
    assert "kb.inf-dengue#0" in ids and "kb.cvs-acs#0" in ids
