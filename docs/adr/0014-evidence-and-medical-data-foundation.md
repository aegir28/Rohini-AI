# ADR 0014: structured evidence, provenance, timeline and index (no model, no OCR, no embeddings)

Status: accepted (prototype, synthetic data only, offline provider only)

## Context
Specialists must reason from structured evidence, not raw PDFs. Before this change the pipeline already had upload
validation (type, size, SHA-256, duplicate status), a page-text extractor (`pypdf` text layer, honest about
scanned pages), an `ExtractedFact` contract with a deterministic provenance check, a case structuring stage and an
evidence-retrieval *contract*. It lacked typed medicine/lab/imaging/pathology detail, date precision and
uncertainty, contradiction handling, a real timeline, a queryable index and per-specialty context.

## Decision (incremental; nothing parallel)
* **Facts.** `ExtractedFact` stays the single extraction contract; `FactCategory` grows (condition, surgery, vital
  sign, measurement, hospitalization, encounter, treatment history, pathology finding). `docintel/normalize.py` turns
  a fact into a `NormalizedFact` with typed detail (`MedicationDetail`, `LabDetail`, `ImagingDetail`,
  `PathologyDetail`), a `DocDate`, `certainty`, `uncertainty`, `missing`, `conflicts` and an `ExtractionRecord`.
* **Provenance.** document -> page -> quoted snippet -> `ExtractionRecord` (method, extractor, provenance verdict,
  confidence) -> normalised fact. Structuring re-checks every fact against the stored page text. A fact is rejected
  (`unverified_facts_dropped`), never normalised, when its quote is not on its page (`snippet_not_found`), is longer
  than 300 characters (`snippet_too_long`: rejected, never truncated), or when its value, unit, date or any word of
  its text is not inside that quote (`value_not_in_source`). A fact's date must therefore be inside the quote it
  cites, and the extraction prompt (`fact_extraction_v2`) says so. Without page text a fact is only
  `unchecked`, and the index returns verified facts only unless asked otherwise.
* **Nothing is inferred.** A field is filled only when the fact's wording states it. A medicine's purpose, a lab
  flag, a date or a chronology is never derived. Units are kept whole (`mg/dL`) or left unset; a lab flag is only
  an explicit result marker (not a word inside the test name); a negated status or purpose ("not taking", "not for
  pregnancy") is never turned positive; a route needs an administration context (not "oral hypoglycemic agent");
  an imaging region comes from "<modality> of <region>" only; a specimen with a verb in it is not a specimen; and
  only real month names parse as months. Unreadable dates (`05/04/2026`) stay `unknown`.
* **Contradictions are kept.** `FactConflict` links facts that disagree (medicine dose/frequency/route/status, lab
  value/unit, imaging impression, pathology diagnosis, event date). Different *known dates* are a change over time,
  not a conflict. Neither side is chosen, merged or dropped.
* **Timeline.** `docintel/timeline.py`: one event per fact, chronological by start/end, ranges and months keep
  their span, approximate dates are marked, facts with no readable date go to `undated`, same-day events share a
  group, conflicting-date events are flagged. Every event lists its fact ids. The older `CaseContext.timeline`
  (used by the report) is unchanged.
* **Evidence index.** `evidence/index.py`: `EvidenceIndex` protocol (`query(EvidenceQuery) -> EvidenceResult`) and
  `StructuredEvidenceIndex` (deterministic filters: category/facet, document, terms, date window, verified only).
  A semantic index can implement the same protocol later without changing what specialists ask for or receive.
  No embeddings, no pgvector, no migration.
* **Specialist context.** `orchestration/specialist_context.py`: the case stays complete; the timeline,
  uncertainties, conflicts and missing information are scoped to the sections a specialty names in
  `context_requirements` (medicines and allergies always). A required section with no content is reported missing,
  not filled. The prompt gets plain labelled blocks citing fact ids; no raw PDF text, only quoted snippets.
* **Contracts.** `case.v1` gains optional medication fields (route, duration, stop, indication, status) and optional
  investigation fields (unit, reference range, modality, body region, impression, specimen, diagnosis), mirrored
  in the frontend Zod schema (parity test). `CaseContext` gains optional evidence-layer fields (old stored contexts
  still load). `specialist_report.v1` is unchanged: `Finding.fact_refs` already resolve, via the index, to document,
  page and quote.
* **Identity.** Free text in normalised facts is de-identified with the existing rule-based module before it enters
  the context; ids, dates, categories and the provenance verdict are untouched, so the trail still resolves.
* **n8n.** Unchanged. No migration: facts persist as orchestration artifacts; the existing relational `facts`
  tables are unused by the backend and their category check is not widened here.

## Prompt versioning
`fact_extraction_v1.md` stays exactly as released; the new category list and the quote rules are in `fact_extraction_v2.md`, which the service loads. v1 is kept for audit.

## Not done / limits
* Field readers are regex-based and best-effort (English wording, common abbreviations). They fill fewer fields
  rather than guess; a real extractor behind the gateway can later supply the same typed fields.
* The de-identifier is the existing best-effort rule set (e.g. `Patient: Name` is not caught; `Patient name: Name` is).
* No OCR (scanned pages stay unreadable and are reported), no vision, no embeddings, no semantic retrieval.
* Conflict detection is structural (same subject, differing documented field); it cannot judge clinical meaning,
  and differently worded impressions of one study are flagged for a person to compare, not resolved.
* Relational projection of normalised facts (the `facts`/`medications`/`lab_results` tables) is a later step.
* Nothing here is medical reasoning, clinical validation or a recommendation.
* A month or approximate date sorts by its first day on the timeline (marked uncertain), and a month-only date in the
  older report timeline still shows the 1st; neither is changed here.
* `build_case_context(..., texts=None)` still permits `unchecked` facts; the orchestrator always passes the page text.
* The label check on `text` ignores a small set of connector words; a paraphrased label that adds a content word is
  rejected, so a real extractor must quote the words it labels.
