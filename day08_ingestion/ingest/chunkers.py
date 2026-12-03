"""Two chunking strategies over parsed elements.

A. fixed    : sliding window of N words with overlap, ignoring document structure.
B. heading  : one chunk per section (split only if longer than max_words), with the
              document and section name prepended so each chunk carries its context.
"""

from dataclasses import dataclass, field
from itertools import groupby

from ingest.parse import Element


@dataclass
class Chunk:
    text: str
    source: str
    page: int
    section: str
    meta: dict = field(default_factory=dict)

    @property
    def n_words(self) -> int:
        return len(self.text.split())


def fixed_size(elements: list[Element], size: int = 80, overlap: int = 20) -> list[Chunk]:
    assert 0 <= overlap < size
    chunks = []
    for source, els in groupby(elements, key=lambda e: e.source):
        words: list[tuple[str, Element]] = [(w, e) for e in els for w in e.text.split()]
        step = size - overlap
        for start in range(0, max(len(words) - overlap, 1), step):
            window = words[start:start + size]
            first = window[0][1]
            chunks.append(Chunk(" ".join(w for w, _ in window), source, first.page, first.section,
                                {"strategy": "fixed", "start_word": start}))
    return chunks


def by_heading(elements: list[Element], max_words: int = 220, overlap: int = 30) -> list[Chunk]:
    chunks = []
    for (source, section), els in groupby(elements, key=lambda e: (e.source, e.section)):
        els = list(els)
        doc_name = source.removesuffix(".pdf").replace("_", " ")
        header = f"[{doc_name} | {section}]"
        words = " ".join(e.text for e in els).split()
        step = max_words - overlap
        for start in range(0, max(len(words) - overlap, 1), step):
            body = " ".join(words[start:start + max_words])
            chunks.append(Chunk(f"{header} {body}", source, els[0].page, section,
                                {"strategy": "heading", "part": start // step}))
    return chunks


STRATEGIES = {"fixed": fixed_size, "heading": by_heading}
