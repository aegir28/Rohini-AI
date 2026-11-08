"""Measured document-extraction timing on SYNTHETIC files (no provider, no network, no patient data).

Run from backend/:  PYTHONPATH=. .venv/bin/python scripts/bench_extraction.py

Measures wall time of the real extractor on this machine: the PDF text-layer reader for 1/10/50-page
synthetic PDFs. One machine, a few repeats, median reported; a Render free instance will differ."""

import asyncio
import statistics
import time

from app.docintel.extract import PypdfTextExtractor
from tests.docs_support import make_pdf

LINE = "HbA1c 8.1 % on 19 September 2026. Metformin 500 mg twice daily. Review in three months. (synthetic)"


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


asyncio.run(main())
