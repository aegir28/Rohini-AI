"""Shared helpers: case discovery, deterministic sampling, text-to-image rendering. Synthetic data only."""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GOLD = REPO / "evals" / "gold" / "cases"
KIND_TO_TAG = {"lab": "<lab_report>", "prescription": "<prescription>"}
VALID_TAGS = {"<prescription>", "<invoice>", "<lab_report>", "<discharge_summary>", "<pii>"}


def select_cases(limit: int | None, stride: int = 1, only: list[str] | None = None) -> list[Path]:
    dirs = sorted(p for p in GOLD.iterdir() if (p / "input.json").exists() and (p / "expected.json").exists())
    if only:
        dirs = [d for d in dirs if d.name in only]
    dirs = dirs[:: max(stride, 1)]
    return dirs[:limit] if limit else dirs


def load_case(d: Path) -> tuple[dict, dict]:
    return (
        json.loads((d / "input.json").read_text(encoding="utf-8")),
        json.loads((d / "expected.json").read_text(encoding="utf-8")),
    )


def render_page(text: str, out: Path) -> None:
    """Render a synthetic text page to a clean PNG (monospace, black on white).

    This is a CLEAN rendering, much easier than a phone photo: it measures reading of clean typed
    text only. The gold set has no photographed or handwritten fixtures."""
    from PIL import Image, ImageDraw, ImageFont

    font = None
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    ):
        if Path(p).exists():
            font = ImageFont.truetype(p, 22)
            break
    font = font or ImageFont.load_default()
    lines = text.split("\n")
    w = max(900, 14 * max((len(x) for x in lines), default=40) + 80)
    h = 40 + 34 * len(lines) + 40
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((40, 40 + 34 * i), line, fill="black", font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
