"""Day 8 ingestion pipeline: parse -> chunk -> embed -> store (with source/page/section metadata)."""

from pathlib import Path

from ingest.chunkers import STRATEGIES, Chunk
from ingest.parse import Element, parse_pdf

MANUALS_DIR = Path(__file__).resolve().parent.parent / "data" / "manuals"


def load_elements(folder: Path = MANUALS_DIR) -> list[Element]:
    return [e for pdf in sorted(folder.glob("*.pdf")) for e in parse_pdf(pdf)]


def chunk(elements: list[Element], strategy: str = "heading", **kw) -> list[Chunk]:
    return STRATEGIES[strategy](elements, **kw)
