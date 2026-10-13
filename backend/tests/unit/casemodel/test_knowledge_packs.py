"""The specialist knowledge packs: complete, sourced, linked to the lab registry, retrievable and cited."""

from pathlib import Path

import pytest
import yaml

from app.casemodel import knowledge, registries, specialist_gold
from app.evidence.library import load_library, passages

REGISTRY = Path(__file__).resolve().parents[4] / "registry"


def test_every_specialist_has_a_pack_and_so_does_the_interim_doctor() -> None:
    ids = [a["id"] for a in yaml.safe_load((REGISTRY / "agents.yaml").read_text())["agents"]]
    packs = knowledge.packs()
    assert set(ids) <= set(packs) and knowledge.INTERIM in packs
    assert len(ids) == 51


def test_every_pack_has_all_sections_and_every_item_a_known_source() -> None:
    for p in knowledge.packs().values():
        assert p.status in ("draft", "approved") and p.scope
        for section in knowledge.SECTIONS:
            assert p.section(section), (p.specialty, section)
        for i in p.items:
            assert i.sources and all(s in registries.sources() for s in i.sources), i.id
            assert i.lab is None or i.lab in registries.lab_ranges()["analytes"], i.id


def test_packs_start_as_draft_until_a_doctor_approves_them() -> None:
    assert all(p.status == "draft" for p in knowledge.packs().values())


def test_an_item_without_a_source_or_with_an_unknown_one_makes_the_pack_invalid(
    tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    d = tmp_path / "cardiology"
    d.mkdir()
    base = yaml.safe_load((REGISTRY / "specialists" / "cardiology" / "pack.yaml").read_text())
    names = {"cardiology": "Cardiology"}
    base["checklist"][0]["s"] = []
    (d / "pack.yaml").write_text(yaml.safe_dump(base))
    with pytest.raises(knowledge.PackError, match="no source"):
        knowledge._parse(d / "pack.yaml", names)
    base["checklist"][0]["s"] = ["made_up"]
    (d / "pack.yaml").write_text(yaml.safe_dump(base))
    with pytest.raises(knowledge.PackError, match="unknown sources"):
        knowledge._parse(d / "pack.yaml", names)
    base["checklist"][0]["s"] = ["who"]
    base["tests"][0]["l"] = "no_such_lab"
    (d / "pack.yaml").write_text(yaml.safe_dump(base))
    with pytest.raises(knowledge.PackError, match="unknown lab key"):
        knowledge._parse(d / "pack.yaml", names)


def test_pack_text_gives_questions_and_signs_never_instructions() -> None:
    banned = ("you should stop", "stop taking", "start taking", "you must take", "increase the dose")
    for p in knowledge.packs().values():
        for i in p.items:
            assert not any(b in i.text.lower() for b in banned), i.id


def test_packs_are_part_of_the_evidence_library_and_are_retrievable_by_id() -> None:
    lib = load_library(packs=True)
    ids = {p.external.id for p in passages(lib)}
    assert knowledge.all_ids() <= ids
    one = next(p for p in passages(lib) if p.source_id == "kp-cardiology-red-flags")
    assert one.external.licence == "internal-draft" and "pending doctor review" in one.external.publisher
    assert load_library().library_version != lib.library_version


def test_a_specialists_prompt_block_has_the_reasoning_steps_and_only_its_own_items() -> None:
    block = knowledge.prompt_block("cardiology")
    assert "REASON IN STEPS" in block and "kp-cardiology-" in block and "kp-neurology-" not in block
    assert len(block.split()) < 300  # small: it is added to every specialist's prompt


def test_the_interim_doctor_block_summarises_every_specialist_pack() -> None:
    block = knowledge.interim_block()
    for p in knowledge.packs().values():
        if p.specialty != knowledge.INTERIM:
            assert f"- {p.name}:" in block


def test_review_items_list_every_pack_for_the_clinical_review_area() -> None:
    items = registries.review_items()["specialist_packs"]
    assert len(items) == 52 and {i["status"] for i in items} == {"draft"}


def test_the_specialist_gold_has_five_cases_for_each_specialty_and_scores_them() -> None:
    cases = specialist_gold.load_cases()
    per: dict[str, int] = {}
    for c in cases:
        per[c["specialty"]] = per.get(c["specialty"], 0) + 1
    assert len(per) == 51 and min(per.values()) >= 5
    sc = specialist_gold.score(cases[:20])
    summary = specialist_gold.summary(sc)
    assert summary["cases"] == 20 and "flagged" in summary and summary["min_precision"] == 0.95
