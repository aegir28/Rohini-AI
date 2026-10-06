"""A small, deterministic, dependency-free PDF writer (A4, standard Helvetica, text only).

It exists so the patient report can be exported server-side without a new dependency, a browser or any AI
provider: the same structured data in gives byte-identical PDF out (no timestamps, no random ids). It is
deliberately plain: headings, paragraphs, bullets and page breaks. Text is mapped to WinAnsi (Latin-1 plus
common punctuation); anything outside that is replaced, never dropped silently into a corrupt file. It never
reads a document: callers pass the already-verified structured text."""

# ruff: noqa: RUF001
import re
import zlib
from dataclasses import dataclass, field

PAGE_W, PAGE_H = 595.0, 842.0  # A4 in points
MARGIN = 54.0
_TRANSLATE = {
    "‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...",
    "•": "-", " ": " ", "₹": "Rs ", "→": "->", "≤": "<=", "≥": ">=",
}  # fmt: skip
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def clean(text: str) -> str:
    """Latin-1 safe text with the common typographic characters mapped to plain ones."""
    for src, dst in _TRANSLATE.items():
        text = text.replace(src, dst)
    text = _CTRL.sub("", text)
    return text.encode("cp1252", errors="replace").decode("cp1252")


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _width(text: str, size: float, bold: bool) -> float:
    """A conservative width estimate for Helvetica (wraps slightly early rather than overflow)."""
    factor = 0.56 if bold else 0.53
    return len(text) * size * factor


def wrap(text: str, size: float, max_width: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for paragraph in clean(text).split("\n"):
        current = ""
        for word in paragraph.split(" "):
            trial = word if not current else f"{current} {word}"
            if current and _width(trial, size, bold) > max_width:
                lines.append(current)
                current = word
            else:
                current = trial
        lines.append(current)
    return lines


@dataclass(slots=True)
class _Line:
    text: str
    size: float
    bold: bool
    indent: float
    gap_before: float


@dataclass
class PdfDocument:
    title: str
    footer: str = ""
    _blocks: list[_Line | None] = field(default_factory=list)  # None = a forced page break

    def heading(self, text: str, level: int = 1) -> None:
        size = {1: 18.0, 2: 14.0}.get(level, 12.0)
        for i, line in enumerate(wrap(text, size, PAGE_W - 2 * MARGIN, bold=True)):
            self._blocks.append(_Line(line, size, True, 0.0, size * 0.9 if i == 0 else 0.0))

    def paragraph(self, text: str, size: float = 10.5, indent: float = 0.0, bold: bool = False) -> None:
        for i, line in enumerate(wrap(text, size, PAGE_W - 2 * MARGIN - indent, bold)):
            self._blocks.append(_Line(line, size, bold, indent, 5.0 if i == 0 else 0.0))

    def bullet(self, text: str, size: float = 10.5) -> None:
        lines = wrap(text, size, PAGE_W - 2 * MARGIN - 14.0)
        for i, line in enumerate(lines):
            self._blocks.append(
                _Line(("- " if i == 0 else "  ") + line, size, False, 8.0, 3.0 if i == 0 else 0.0)
            )

    def page_break(self) -> None:
        self._blocks.append(None)

    def _pages(self) -> list[list[tuple[float, _Line]]]:
        pages: list[list[tuple[float, _Line]]] = [[]]
        y = PAGE_H - MARGIN
        for block in self._blocks:
            if block is None:
                pages.append([])
                y = PAGE_H - MARGIN
                continue
            step = block.size * 1.28 + block.gap_before
            if y - step < MARGIN + 18 and pages[-1]:
                pages.append([])
                y = PAGE_H - MARGIN
            y -= step
            pages[-1].append((y, block))
        return pages

    def render(self) -> bytes:
        pages = self._pages()
        objects: list[bytes] = []

        def add(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        catalog = add(b"")  # 1, filled below
        pages_root = add(b"")  # 2
        font_regular = add(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        )
        font_bold = add(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        )
        info = add(f"<< /Title ({_escape(clean(self.title))}) /Producer (AdvisorAI) >>".encode("latin-1"))
        page_ids: list[int] = []
        total = len(pages)
        for number, lines in enumerate(pages, start=1):
            ops = ["BT"]
            for y, line in lines:
                font = "/F2" if line.bold else "/F1"
                x = MARGIN + line.indent
                ops.append(f"{font} {line.size:.1f} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm ({_escape(line.text)}) Tj")
            ops.append("ET")
            footer = clean(f"{self.footer}   Page {number} of {total}".strip())
            ops.append(f"BT /F1 8 Tf 1 0 0 1 {MARGIN:.2f} 30 Tm ({_escape(footer)}) Tj ET")
            stream = zlib.compress("\n".join(ops).encode("cp1252", errors="replace"), 9)
            content = add(
                b"<< /Filter /FlateDecode /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
            )
            page_ids.append(
                add(
                    (
                        f"<< /Type /Page /Parent {pages_root} 0 R /MediaBox [0 0 {PAGE_W:.0f} {PAGE_H:.0f}] "
                        f"/Resources << /Font << /F1 {font_regular} 0 R /F2 {font_bold} 0 R >> >> "
                        f"/Contents {content} 0 R >>"
                    ).encode()
                )
            )
        kids = " ".join(f"{p} 0 R" for p in page_ids)
        objects[pages_root - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()
        objects[catalog - 1] = f"<< /Type /Catalog /Pages {pages_root} 0 R >>".encode()

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = []
        for i, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
        for offset in offsets:
            out += f"{offset:010d} 00000 n \n".encode()
        trailer = f"<< /Size {len(objects) + 1} /Root {catalog} 0 R /Info {info} 0 R >>"
        out += f"trailer\n{trailer}\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)
