"""The case model: what the records establish, as typed entities with provenance, plus the deterministic checks on them.

Pure code, no model calls. Everything here is built from verified facts and the text of the documents, and every
entity carries where it came from (document, page, quote, confidence). The rule engine, the question engine, the
second-opinion layer, the visualisation selector, the safety guard and the report builder all work on `CaseModel`.
"""
