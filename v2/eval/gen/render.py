"""Render synthetic documents: PDFs with a real text layer (reportlab), text files, and scanned-style PNG pages."""
from __future__ import annotations

import random
import zlib
from pathlib import Path

from . import MARKER
from .model import Doc, footer


def page_lines(doc: Doc, idx: int):
    """Exact text lines of page idx (0-based) as they appear in the document, in order."""
    pages = doc.norm_pages()
    out = []
    if idx == 0:
        out += [doc.org, doc.title.upper()]
    else:
        out += [doc.org, f"{doc.title.upper()} (continued)"]
    import textwrap
    for ln in pages[idx]:
        if ln.fact is None and len(ln.text) > 96:
            out += textwrap.wrap(ln.text, 96)
        else:
            out.append(ln.text)
    out += [footer(), f"Page {idx + 1} of {len(pages)}"]
    return out


def page_text(doc: Doc, idx: int) -> str:
    return "\n".join(page_lines(doc, idx))


def render_pdf(doc: Doc, path: Path):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen import canvas

    w, h = A4
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    c.setTitle(f"{doc.title} - {MARKER}")
    c.setAuthor("rohini-v2 synthetic generator")
    c.setSubject(MARKER)
    c.setKeywords(MARKER)
    c.setCreator(MARKER)
    for i in range(len(doc.pages)):
        lines = page_lines(doc, i)
        y = h - 60
        for j, text in enumerate(lines):
            is_footer = j >= len(lines) - 2
            if j == 0:
                c.setFont("Helvetica-Bold", 13)
            elif j == 1:
                c.setFont("Helvetica-Bold", 11)
            elif is_footer:
                c.setFont("Helvetica", 7.5)
            else:
                c.setFont("Helvetica", 9.5)
            size = 13 if j == 0 else 11 if j == 1 else 7.5 if is_footer else 9.5
            font = "Helvetica-Bold" if j < 2 else "Helvetica"
            if stringWidth(text, font, size) > w - 100:
                raise ValueError(f"line too wide for page, would wrap: {text!r}")
            if j == len(lines) - 2:
                c.drawString(50, 40, text)
            elif j == len(lines) - 1:
                c.drawRightString(w - 50, 40, text)
            else:
                c.drawString(50, y, text)
                y -= 22 if j < 2 else 17
        c.showPage()
    c.save()


def render_txt(doc: Doc, path: Path):
    path.write_text("\n".join(page_lines(doc, 0)) + "\n", encoding="utf-8")


def render_png(doc: Doc, path: Path, seed: int):
    """Scanned-style page: grey paper, slight skew, noise; poor scans are blurred and low contrast."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    from PIL.PngImagePlugin import PngInfo

    rnd = random.Random(zlib.crc32(doc.name.encode()) ^ seed)
    W, H = 900, 1100
    img = Image.new("L", (W, H), 236)
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=21)
        font_b = ImageFont.load_default(size=26)
    except TypeError:  # very old Pillow
        font = font_b = ImageFont.load_default()
    y = 60
    lines = page_lines(doc, 0)
    for j, text in enumerate(lines):
        f = font_b if j < 2 else font
        d.text((50, y), text, fill=30, font=f)
        y += 40 if j < 2 else 34
    # scan artefacts
    px = img.load()
    for _ in range(9000):
        x, yy = rnd.randrange(W), rnd.randrange(H)
        px[x, yy] = max(0, px[x, yy] - rnd.randrange(20, 70))
    img = img.rotate(rnd.uniform(-1.6, 1.6), resample=Image.BICUBIC, fillcolor=225)
    if doc.poor_scan:
        img = img.filter(ImageFilter.GaussianBlur(2.4))
        img = img.point(lambda v: int(110 + v * 0.5))
    info = PngInfo()
    info.add_text("rohini_marker", MARKER)
    info.add_text("Comment", f"{MARKER} synthetic test document")
    img.save(path, "PNG", pnginfo=info)
