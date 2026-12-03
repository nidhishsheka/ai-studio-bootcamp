"""Parse a PDF into ordered elements (paragraph lines and table rows) with page + section metadata."""

from dataclasses import dataclass
from pathlib import Path

import pymupdf

HEADING_MIN_SIZE = 13  # in these manuals, section headings are 14pt bold, body is 10pt


@dataclass
class Element:
    source: str
    page: int        # 1-based
    section: str
    text: str
    kind: str        # "text" | "table"


def _inside(bbox, rects) -> bool:
    x0, y0, x1, y1 = bbox
    return any(x0 >= r.x0 - 1 and y0 >= r.y0 - 1 and x1 <= r.x1 + 1 and y1 <= r.y1 + 1 for r in rects)


def parse_pdf(path: str | Path) -> list[Element]:
    path = Path(path)
    doc = pymupdf.open(path)
    elements: list[Element] = []
    section = "Introduction"
    title_seen = False
    for pno, page in enumerate(doc, start=1):
        tables = page.find_tables().tables
        table_rects = [pymupdf.Rect(t.bbox) for t in tables]
        items = []  # (y, element) so text and tables keep reading order

        for block in page.get_text("dict")["blocks"]:
            if block.get("type") != 0 or _inside(block["bbox"], table_rects):
                continue
            spans = [s for line in block["lines"] for s in line["spans"] if s["text"].strip()]
            if not spans:
                continue
            text = " ".join(" ".join(s["text"] for s in line["spans"]) for line in block["lines"]).strip()
            is_heading = spans[0]["size"] >= HEADING_MIN_SIZE and "Bold" in spans[0]["font"]
            items.append((block["bbox"][1], "heading" if is_heading else "text", text))

        for t, rect in zip(tables, table_rects):
            rows = t.extract()
            header, body = rows[0], rows[1:]
            # One line per row, keeping column names so each row makes sense on its own.
            lines = ["; ".join(f"{h}: {c}" for h, c in zip(header, r) if c) for r in body]
            items.append((rect.y0, "table", "\n".join(lines)))

        for _, kind, text in sorted(items, key=lambda x: x[0]):
            if kind == "heading":
                if not title_seen:          # the first big bold line is the document title
                    title_seen = True
                    continue
                section = text
                continue
            elements.append(Element(path.name, pno, section, " ".join(text.split()) if kind == "text" else text, kind))
    return elements
