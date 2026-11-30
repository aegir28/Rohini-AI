"""Synthetic-data guard (threat T14). Refuse anything without the marker or with data_class != synthetic."""
from __future__ import annotations

import io
import re
from typing import Any

MARKER = "SYNTHETIC-ROHINI-V2"


class NotSynthetic(Exception):
    code = "not_synthetic"

    def __init__(self, reason: str = "") -> None:
        super().__init__(reason or "not_synthetic")
        self.reason = reason


def _has_marker(s: Any) -> bool:
    return isinstance(s, str) and MARKER in s


def pdf_has_marker(data: bytes) -> bool:
    from pypdf import PdfReader
    try:
        r = PdfReader(io.BytesIO(data))
    except Exception:
        return False
    try:
        meta = r.metadata or {}
        for v in meta.values():
            if _has_marker(str(v)):
                return True
    except Exception:
        pass
    for page in r.pages:
        try:
            if MARKER in (page.extract_text() or ""):
                return True
        except Exception:
            continue
    return False


def image_has_marker(data: bytes) -> bool:
    """PNG text chunks, JPEG comment, EXIF fields. Raw-byte search covers uncompressed chunks/COM/EXIF."""
    if MARKER.encode() in data:
        return True
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        for v in im.info.values():
            if isinstance(v, bytes):
                v = v.decode("utf-8", "ignore")
            if _has_marker(str(v)):
                return True
        for v in im.getexif().values():
            if isinstance(v, bytes):
                v = v.decode("utf-8", "ignore")
            if _has_marker(str(v)):
                return True
    except Exception:
        pass
    return False


def txt_has_marker(data: bytes) -> bool:
    return MARKER in data.decode("utf-8", "ignore")


def sniff_kind(name: str, data: bytes) -> str:
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if name.lower().endswith(".txt"):
        return "txt"
    return "unknown"


def document_is_synthetic(name: str, data: bytes) -> bool:
    kind = sniff_kind(name, data)
    if kind == "pdf":
        return pdf_has_marker(data)
    if kind in ("png", "jpg"):
        return image_has_marker(data)
    if kind == "txt":
        return txt_has_marker(data)
    return False


def check_case(case_meta: dict[str, Any], docs: list[tuple[str, bytes]]) -> None:
    """Raise NotSynthetic unless data_class == synthetic and EVERY document carries the marker."""
    if str(case_meta.get("data_class", "")).lower() != "synthetic":
        raise NotSynthetic("data_class is not synthetic")
    for name, data in docs:
        if not document_is_synthetic(name, data):
            raise NotSynthetic(f"document lacks synthetic marker: {re.sub(r'[^A-Za-z0-9_.-]', '_', name)}")
