"""Evidence extraction: a quote the model joined from non-neighbouring lines is re-quoted from the page by code, an
exact and contiguous piece of it, and the strict provenance check still decides. Fictional text only."""

import re

import pytest

from app.docintel.contracts import (
    MAX_SNIPPET_CHARS,
    DocumentText,
    ExtractedFact,
    ExtractionBatch,
    PageText,
    drop_unverified,
    salvage_snippets,
    verify_provenance,
)

DOC = "doc1"
LAB_PAGE = "\n".join(
    [
        "LABORATORY REPORT - Example Diagnostics (fictional)",
        "Patient: Test Patient (fictional)",
        "Sample collected: 19 September 2026",
        "Test                    Result      Unit        Reference",
        "HbA1c                        8.1         %           4.0 - 5.6",
        "Fasting glucose              168         mg/dL       70 - 99",
        "Serum creatinine             1.3         mg/dL       0.7 - 1.3",
        "eGFR                         58          mL/min      > 60",
        "Potassium                    4.4         mmol/L      3.5 - 5.1",
        "Comment: " + "Clinical correlation advised. " * 12,
        "LDL cholesterol              142         mg/dL       < 100",
    ]
)
RX_PAGE = "\n".join(
    [
        "PRESCRIPTION - City Clinic (fictional)",
        "Patient: Test Patient Two (fictional)     Age: 62     Sex: M",
        "Date: 02 September 2026",
        "Dr. A. Example, General Medicine (fictional)",
        "Diagnosis: Type 2 diabetes mellitus; Essential hypertension",
        "Rx",
        "1. Metformin 500 mg tablet - 1 tablet twice daily after meals",
        "2. Amlodipine 5 mg tablet - 1 tablet once daily in the morning",
        "3. Atorvastatin 20 mg tablet - 1 tablet once daily at night",
        "4. Aspirin 75 mg tablet - 1 tablet once daily after lunch",
        "5. Pantoprazole tablet - once daily before breakfast",
    ]
)


def doc(page: str) -> DocumentText:
    return DocumentText(
        doc_id=DOC, pages=[PageText(page=1, text=page, has_text_layer=True)], extractor="test"
    )


def fact(n: int, category: str, text: str, snippet: str, **extra: str) -> ExtractedFact:
    return ExtractedFact.model_validate(
        {
            "id": f"f{n}",
            "doc_id": DOC,
            "category": category,
            "text": text,
            "entities": [],
            "confidence": "high",
            "source": {"doc_id": DOC, "page": 1, "snippet": snippet},
            **extra,
        }
    )


def run(page: str, facts: list[ExtractedFact]) -> tuple[list[ExtractedFact], int, dict[str, str]]:
    document = doc(page)
    repaired_batch, repaired = salvage_snippets(ExtractionBatch(doc_id=DOC, facts=facts), document)
    report = verify_provenance(repaired_batch, document)
    return drop_unverified(repaired_batch, report).facts, repaired, dict(report.verdicts)


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


# ── the strict validator is unchanged: a joined quote is still refused on its own ─────────────────────
def test_the_strict_check_still_rejects_a_quote_joined_from_distant_lines() -> None:
    joined = fact(
        1,
        "lab_result",
        "eGFR",
        "Sample collected: 19 September 2026\neGFR 58 mL/min",
        value="58",
        unit="mL/min",
    )
    report = verify_provenance(ExtractionBatch(doc_id=DOC, facts=[joined]), doc(LAB_PAGE))
    assert report.verdicts["f1"] == "snippet_not_found"


# ── multi-line lab results ────────────────────────────────────────────────────────────────────────────
def test_a_lab_row_joined_to_a_distant_collection_line_survives_as_its_own_exact_row() -> None:
    joined = fact(
        1,
        "lab_result",
        "eGFR",
        "eGFR                         58          mL/min      > 60\nSample collected: 19 September 2026",
        value="58",
        unit="mL/min",
        date="19 September 2026",
    )
    kept, repaired, _ = run(LAB_PAGE, [joined])
    assert repaired == 1 and len(kept) == 1
    quote = kept[0].source.snippet
    assert flat(quote) in flat(LAB_PAGE)  # an exact, contiguous piece of the page
    assert (kept[0].value, kept[0].unit) == ("58", "mL/min")  # the value is never changed or lost
    # a date that is not inside the quote is removed from the fact, never kept unverified
    assert kept[0].date is None or "19 september 2026" in flat(quote)


def test_every_row_of_a_table_survives_and_none_gains_a_value_it_did_not_have() -> None:
    rows = {
        "HbA1c": ("8.1", "%"),
        "Fasting glucose": ("168", "mg/dL"),
        "Serum creatinine": ("1.3", "mg/dL"),
        "eGFR": ("58", "mL/min"),
        "Potassium": ("4.4", "mmol/L"),
    }
    facts = []
    for n, (name, (value, unit)) in enumerate(rows.items(), start=1):
        row = next(line for line in LAB_PAGE.splitlines() if line.startswith(name))
        facts.append(
            fact(n, "lab_result", name, f"{row}\nSample collected: 19 September 2026", value=value, unit=unit)
        )
    kept, repaired, verdicts = run(LAB_PAGE, facts)
    assert repaired == 5 and {f.text for f in kept} == set(rows)
    for f in kept:
        assert (f.value, f.unit) == rows[f.text]
        assert flat(f.source.snippet) in flat(LAB_PAGE) and len(f.source.snippet) <= MAX_SNIPPET_CHARS
    assert set(verdicts.values()) == {"verified"}


def test_a_date_inside_a_short_enough_stretch_is_kept_with_the_exact_lines_between() -> None:
    joined = fact(
        1,
        "lab_result",
        "HbA1c",
        "Sample collected: 19 September 2026\nHbA1c                        8.1         %           4.0 - 5.6",
        value="8.1",
        unit="%",
        date="19 September 2026",
    )
    kept, repaired, _ = run(LAB_PAGE, [joined])
    assert repaired == 1 and kept[0].date == "19 September 2026"
    assert "Test " in kept[0].source.snippet  # the real lines in between are shown, as written


# ── prescriptions, dates and headings ─────────────────────────────────────────────────────────────────
def test_all_five_prescribed_medicines_survive_when_each_quote_is_prefixed_by_the_date_line() -> None:
    meds = [
        ("Metformin", "500", "mg", "1. Metformin 500 mg tablet - 1 tablet twice daily after meals"),
        ("Amlodipine", "5", "mg", "2. Amlodipine 5 mg tablet - 1 tablet once daily in the morning"),
        ("Atorvastatin", "20", "mg", "3. Atorvastatin 20 mg tablet - 1 tablet once daily at night"),
        ("Aspirin", "75", "mg", "4. Aspirin 75 mg tablet - 1 tablet once daily after lunch"),
        ("Pantoprazole", None, None, "5. Pantoprazole tablet - once daily before breakfast"),
    ]
    facts = []
    for n, (name, value, unit, line) in enumerate(meds, start=1):
        extra = {k: v for k, v in (("value", value), ("unit", unit)) if v}
        facts.append(
            fact(n, "medication", name, f"Date: 02 September 2026\n{line}", date="02 September 2026", **extra)
        )
    kept, repaired, _ = run(RX_PAGE, facts)
    assert repaired == 5 and [f.text for f in kept] == [m[0] for m in meds]
    pantoprazole = kept[-1]
    assert pantoprazole.value is None  # no dose was written, so none appears
    for f in kept:
        assert flat(f.source.snippet) in flat(RX_PAGE)


def test_a_heading_in_front_of_a_row_does_not_cost_the_row() -> None:
    joined = fact(
        1,
        "diagnosis",
        "Type 2 diabetes mellitus",
        "Diagnosis: Type 2 diabetes mellitus; Essential hypertension\nRx",
    )
    kept, _, _ = run(RX_PAGE, [joined])
    assert [f.text for f in kept] == ["Type 2 diabetes mellitus"]


# ── what must STILL be rejected ───────────────────────────────────────────────────────────────────────
def test_a_quote_with_one_invented_line_is_rejected_not_rescued() -> None:
    invented = fact(
        1,
        "lab_result",
        "eGFR",
        "eGFR                         58          mL/min      > 60\nSample collected: 1 January 2020",
        value="58",
        unit="mL/min",
    )
    kept, repaired, verdicts = run(LAB_PAGE, [invented])
    assert repaired == 0 and kept == [] and verdicts["f1"] == "snippet_not_found"


def test_a_value_not_on_any_single_quoted_line_is_rejected() -> None:
    """Both lines exist, but the name is on one and the number on the other: no real line supports the fact."""
    split = fact(
        1,
        "lab_result",
        "Potassium",
        "Patient: Test Patient (fictional)\nHbA1c                        8.1         %           4.0 - 5.6",
        value="8.1",
        unit="%",
    )
    kept, repaired, _ = run(LAB_PAGE, [split])
    assert repaired == 0 and kept == []


def test_a_wrong_value_is_rejected_even_when_the_quoted_lines_exist() -> None:
    wrong = fact(
        1,
        "lab_result",
        "eGFR",
        "eGFR                         58          mL/min      > 60\nSample collected: 19 September 2026",
        value="85",
        unit="mL/min",
    )
    kept, _, _ = run(LAB_PAGE, [wrong])
    assert kept == []


def test_a_one_line_quote_that_is_not_on_the_page_is_rejected() -> None:
    off = fact(1, "lab_result", "eGFR", "eGFR 58 mL/min (estimated)", value="58", unit="mL/min")
    kept, repaired, verdicts = run(LAB_PAGE, [off])
    assert repaired == 0 and kept == [] and verdicts["f1"] == "snippet_not_found"


def test_a_stretch_longer_than_a_quote_falls_back_to_the_single_supporting_line() -> None:
    far = fact(
        1,
        "lab_result",
        "LDL cholesterol",
        "LDL cholesterol              142         mg/dL       < 100\nSample collected: 19 September 2026",
        value="142",
        unit="mg/dL",
        date="19 September 2026",
    )
    kept, repaired, _ = run(LAB_PAGE, [far])
    assert repaired == 1 and kept[0].date is None  # the distant date is not attached
    assert (
        kept[0].source.snippet.startswith("LDL cholesterol")
        and "Sample collected" not in kept[0].source.snippet
    )


@pytest.mark.parametrize("snippet", ["HbA1c                        8.1         %           4.0 - 5.6"])
def test_a_quote_that_already_passes_is_left_exactly_as_it_was(snippet: str) -> None:
    good = fact(1, "lab_result", "HbA1c", snippet, value="8.1", unit="%")
    kept, repaired, _ = run(LAB_PAGE, [good])
    assert repaired == 0 and kept[0].source.snippet == snippet
