"""The embedder, the synthetic reference library and in-memory vector retrieval (offline, no provider)."""

import math
from pathlib import Path

import pytest

from app.evidence.contracts import RetrievalQuery
from app.evidence.embedding import DIMENSION, HashingEmbedder, cosine, is_zero
from app.evidence.library import Library, load_library, passages
from app.evidence.vector import InMemoryVectorRetriever

pytestmark = pytest.mark.anyio


def test_embeddings_are_deterministic_unit_vectors_of_the_fixed_dimension() -> None:
    e = HashingEmbedder()
    (a,) = e.embed(["Hemoglobin is low on the blood count"])
    (b,) = e.embed(["Hemoglobin is low on the blood count"])
    assert a == b and len(a) == DIMENSION
    assert math.isclose(math.sqrt(sum(x * x for x in a)), 1.0, rel_tol=1e-9)


def test_texts_that_share_words_are_closer_than_unrelated_texts() -> None:
    e = HashingEmbedder()
    q, near, far = e.embed(["kidney creatinine result", "creatinine and kidney function", "knee x-ray tear"])
    assert cosine(q, near) > cosine(q, far)


def test_a_text_with_no_usable_words_is_the_zero_vector() -> None:
    (v,) = HashingEmbedder().embed(["!!! ?? a"])
    assert is_zero(v)


def lib() -> Library:
    return load_library()


def test_the_library_is_synthetic_and_every_passage_is_citable() -> None:
    library = lib()
    chunks = passages(library)
    assert len(chunks) >= 10
    assert len({p.external.id for p in chunks}) == len(chunks)
    assert "synthetic" in library.library_version and library.licence == "synthetic-demo"
    assert all("synthetic" in p.external.title.lower() for p in chunks)


def test_the_library_never_gives_treatment_instructions() -> None:
    banned = ("stop taking", "start taking", "change your dose", "you have ", "you definitely", "better than")
    for p in passages(lib()):
        low = p.external.snippet.casefold()
        assert not any(b in low for b in banned), p.external.id


async def test_a_kidney_query_retrieves_the_kidney_passage_first() -> None:
    r = InMemoryVectorRetriever(HashingEmbedder(), lib())
    out = await r.retrieve(RetrievalQuery(text="creatinine eGFR kidney function result"))
    assert out and out[0].item.external_source is not None
    assert out[0].item.external_source.id.startswith("ref_kidney_function_basics")
    assert [x.rank for x in out] == list(range(1, len(out) + 1))
    assert all(x.item.origin == "external_reference" for x in out)


async def test_k_and_scopes_are_respected() -> None:
    r = InMemoryVectorRetriever(HashingEmbedder(), lib())
    out = await r.retrieve(
        RetrievalQuery(text="medicine list interaction kidney", k=2, scopes=["medication_basics"])
    )
    assert len(out) <= 2
    assert out
    assert all(x.item.external_source and x.item.external_source.id.startswith("ref_") for x in out)
    ids = {x.item.external_source.id.split("#")[0] for x in out if x.item.external_source}
    assert ids <= {s.id for s in lib().sources if s.scope == "medication_basics"}


async def test_nothing_unrelated_is_returned_as_evidence() -> None:
    r = InMemoryVectorRetriever(HashingEmbedder(), lib())
    assert await r.retrieve(RetrievalQuery(text="zzzz qqqq xxxx")) == []
    assert await r.retrieve(RetrievalQuery(text="!!!")) == []


async def test_patient_documents_are_never_served_from_the_reference_library() -> None:
    r = InMemoryVectorRetriever(HashingEmbedder(), lib())
    assert await r.retrieve(RetrievalQuery(text="kidney", origin="patient_document")) == []


def test_a_duplicate_source_id_in_a_library_is_refused(tmp_path: pytest.TempPathFactory) -> None:
    import yaml

    raw = yaml.safe_load(Path("../registry/evidence_library.yaml").read_text(encoding="utf-8"))
    raw["sources"].append(raw["sources"][0])
    path = tmp_path / "lib.yaml"  # type: ignore[operator]
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_library(path)
