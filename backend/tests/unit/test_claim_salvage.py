"""A correctly quoted finding is kept when the model's LABEL or DATE says more than the quote. Fictional text only.

The quote, value and unit are never rewritten: a fact whose value or unit the quote does not contain stays rejected."""

from app.docintel.contracts import (
    DocumentText,
    ExtractedFact,
    ExtractionBatch,
    PageText,
    drop_unverified,
    salvage_claims,
    verify_provenance,
)

DOC = "d"
PAGE = (
    "ABDOMINAL ULTRASOUND (fictional)\nStudy date: 12 March 2026\n"
    "Gallbladder wall: 2 mm.\nCommon bile duct: 4 mm.\nImpression: findings may be compatible with gallstones."
)
TEXT = DocumentText(doc_id=DOC, pages=[PageText(page=1, text=PAGE, has_text_layer=True)], extractor="t")


def fact(text: str, snippet: str, **extra: str) -> ExtractedFact:
    return ExtractedFact.model_validate(
        {
            "id": "f1",
            "doc_id": DOC,
            "category": "measurement",
            "text": text,
            "entities": [],
            "confidence": "high",
            "source": {"doc_id": DOC, "page": 1, "snippet": snippet},
            **extra,
        }
    )


def run(f: ExtractedFact) -> tuple[list[ExtractedFact], int, int]:
    batch, repaired = salvage_claims(ExtractionBatch(doc_id=DOC, facts=[f]), TEXT)
    kept = drop_unverified(batch, verify_provenance(batch, TEXT))
    return kept.facts, repaired, len(batch.facts) - len(kept.facts)


def test_a_label_with_extra_words_is_restated_from_the_quote_and_the_measurement_is_kept() -> None:
    kept, repaired, dropped = run(
        fact("Gallbladder wall thickness", "Gallbladder wall: 2 mm", value="2", unit="mm")
    )
    assert (repaired, dropped) == (1, 0)
    assert kept[0].text == "Gallbladder wall: 2 mm" and kept[0].value == "2" and kept[0].unit == "mm"


def test_a_date_that_is_not_in_the_quote_is_removed_not_kept_and_not_invented() -> None:
    kept, repaired, dropped = run(
        fact("Gallbladder wall", "Gallbladder wall: 2 mm", value="2", unit="mm", date="12 March 2026")
    )
    assert (repaired, dropped) == (1, 0)
    assert kept[0].date is None, "the study date is on another line: the finding is kept without it"


def test_a_value_the_quote_does_not_contain_is_still_rejected_never_rewritten() -> None:
    kept, repaired, dropped = run(fact("Gallbladder wall", "Gallbladder wall: 2 mm", value="3", unit="mm"))
    assert (kept, repaired, dropped) == ([], 0, 1)


def test_a_wrong_unit_is_still_rejected() -> None:
    kept, _, dropped = run(fact("Common bile duct", "Common bile duct: 4 mm", value="4", unit="cm"))
    assert kept == [] and dropped == 1


def test_a_quote_that_is_not_on_the_page_is_still_rejected() -> None:
    kept, repaired, dropped = run(fact("Spleen length", "Spleen length: 15 cm", value="15", unit="cm"))
    assert (kept, repaired, dropped) == ([], 0, 1)


def test_a_fact_that_needs_no_repair_is_returned_unchanged() -> None:
    f = fact("Gallbladder wall: 2 mm", "Gallbladder wall: 2 mm", value="2", unit="mm")
    kept, repaired, dropped = run(f)
    assert kept == [f] and (repaired, dropped) == (0, 0)


def test_the_label_restatement_never_adds_a_diagnosis_the_quote_lacks() -> None:
    kept, _, _ = run(fact("Confirmed gallstones", "Impression: findings may be compatible with gallstones"))
    assert kept and "confirmed" not in kept[0].text.lower()
    assert kept[0].text == "Impression: findings may be compatible with gallstones"
