"""Plain names for documents. A person never sees an internal id (IMG-001) or a type code (imaging_report)."""

import re

from app.casemodel.entities import Document

_REPORTS = {
    "lab": "blood test report",
    "prescription": "prescription",
    "discharge": "discharge summary",
    "note": "doctor's note",
    "ecg": "ECG",
    "symptoms": "own description",
    "timeline": "own timeline",
}


def plain_name(doc: Document, *, plural: bool = False) -> str:
    """'your X-ray picture', 'your X-ray report', 'your photo', 'your blood test report' ..."""
    modality = (doc.modality or "").strip()
    if doc.doc_type == "photo" or (doc.doc_type == "image" and modality.lower() == "photo"):
        return "your photos" if plural else "your photo"
    if doc.doc_type == "image":
        return f"your {modality} picture" if modality and modality != "imaging" else "your scan picture"
    if doc.doc_type == "imaging_report":
        return f"your {modality} report" if modality and modality != "imaging" else "your scan report"
    return f"your {_REPORTS.get(doc.doc_type, 'document')}"


_ID = re.compile(r"\b(?:IMG|DOC|PHO|PHOTO)[-_ ]?\d+\b[:,]?\s*", re.I)
_CODES = re.compile(r"\b(imaging_report|image_viewer|lab_report|pathology_report)\b", re.I)
_SPLIT = re.compile(r"(?<=[.!?;])\s+|\s*;\s*|\n+")


def scrub(text: str) -> str:
    """Remove internal ids and type codes from a sentence meant for a person."""
    out = _ID.sub("", text)
    out = _CODES.sub(lambda m: m.group(1).replace("_", " "), out)
    return re.sub(r"\s{2,}", " ", out).strip()


def short_points(texts: list[str], *, limit: int = 4, words: int = 22) -> list[str]:
    """The AI's observations as 2-4 short plain points: sentences split, ';' and '.;' joins removed, ids dropped,
    duplicates dropped, each point capitalised and kept short."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in texts:
        for piece in _SPLIT.split(scrub(raw)):
            point = piece.strip().strip(".;,: ").strip()
            if len(point) < 4:
                continue
            tokens = point.split()
            if len(tokens) > words:
                point = " ".join(tokens[:words]).rstrip(",;:") + "…"
            point = point[0].upper() + point[1:]
            key = re.sub(r"\W+", " ", point.lower()).strip()
            if key in seen:
                continue
            seen.add(key)
            out.append(point)
            if len(out) == limit:
                return out
    return out


def scrub_tree(node: object) -> object:
    """`scrub` over every string of a report; only strings that carry an internal id or code are touched."""
    if isinstance(node, str):
        return scrub(node) if (_ID.search(node) or _CODES.search(node)) else node
    if isinstance(node, list):
        return [scrub_tree(x) for x in node]
    if isinstance(node, dict):
        return {k: (v if k in _KEEP else scrub_tree(v)) for k, v in node.items()}
    return node


# keys that are real ids or addresses, never prose
_KEEP = frozenset(
    {"id", "doc_id", "viz_id", "entity_ids", "evidence", "related", "before_doc", "after_doc", "type", "kind"}
)


def plain_list(docs: list[Document]) -> str:
    """Names for a group of documents, each named once: "your blood test report", "your 2 blood test reports and
    your prescription". The same name is never repeated in a sentence."""
    counts: dict[str, int] = {}
    for d in docs:
        counts[plain_name(d)] = counts.get(plain_name(d), 0) + 1
    parts = []
    for name, n in counts.items():
        parts.append(
            name if n == 1 else name.replace("your ", f"your {n} ", 1) + ("" if name.endswith("s") else "s")
        )
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def join_points(points: list[str]) -> str:
    """Findings joined into one line: each one stripped of its own full stop, then joined with "; " (no ".;")."""
    return "; ".join(x for x in (p.strip().strip(".;, ") for p in points) if x)
