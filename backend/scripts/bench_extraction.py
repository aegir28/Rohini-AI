"""Measured document-extraction timing on SYNTHETIC files (no provider, no network, no patient data).

Run from backend/:  PYTHONPATH=. .venv/bin/python scripts/bench_extraction.py

Measures wall time of the real extractors on this machine: the PDF text-layer reader for 1/10/50-page
synthetic PDFs and the local Tesseract OCR engine for one rendered synthetic image page (if `tesseract`
is installed). One machine, a few repeats, median reported; a Render free instance will differ."""

import asyncio
import io
import shutil
import statistics
import time

from PIL import Image, ImageDraw

from app.docintel.extract import PypdfTextExtractor
from app.docintel.ocr import TesseractOcrEngine
from tests.docs_support import make_pdf

LINE = "HbA1c 8.1 % on 19 September 2026. Metformin 500 mg twice daily. Review in three months. (synthetic)"


def png_page() -> bytes:
    img = Image.new("L", (1240, 600), 255)
    draw = ImageDraw.Draw(img)
    for i in range(8):
        draw.text((40, 40 + i * 60), LINE, fill=0)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


async def timed(fn, repeats: int = 5) -> float:  # type: ignore[no-untyped-def]
    runs = []
    for _ in range(repeats):
        start = time.perf_counter()
        await fn()
        runs.append(time.perf_counter() - start)
    return statistics.median(runs)


async def main() -> None:
    extractor = PypdfTextExtractor()
    for pages in (1, 10, 50):
        data = make_pdf([LINE * 6] * pages)
        secs = await timed(lambda d=data: extractor.extract(d, "application/pdf", "bench"))
        print(f"pdf text layer, {pages:>2} pages: {secs * 1000:8.1f} ms (median of 5)")
    if shutil.which("tesseract"):
        engine = TesseractOcrEngine()
        data = png_page()
        secs = await timed(lambda: engine.recognize(data, "image/png", 1), repeats=3)
        print(f"tesseract OCR, 1 image page:  {secs * 1000:8.1f} ms (median of 3)")
    else:
        print("tesseract not installed: OCR not measured")


asyncio.run(main())
