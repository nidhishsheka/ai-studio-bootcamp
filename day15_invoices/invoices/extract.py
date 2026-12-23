"""Two ways to read an invoice PDF into an Invoice:

1. extract_rules: text layer (PyMuPDF) or, for scanned pages with no text, Tesseract OCR,
   then label-based regex parsing. Free, fast, deterministic; breaks on layouts it hasn't seen.
2. extract_vision: send the PDF to Claude and force a record_invoice tool call. Handles new layouts
   and messy scans better; costs money and can still misread a digit.

Neither result is trusted directly: validate.py checks the maths and GSTINs afterwards.
"""

import base64
import io
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from invoices.schema import REQUIRED, Invoice, LineItem

NUM = r"([\d,]+\.\d{2})"


@dataclass
class Extraction:
    invoice: Invoice
    method: str          # text | ocr | vision
    confidence: float    # share of required fields found, discounted for OCR


def _num(s: str | None) -> float | None:
    return float(s.replace(",", "")) if s else None


def _ocr(page) -> str:
    import pytesseract
    from PIL import Image
    img = Image.open(io.BytesIO(page.get_pixmap(dpi=300).tobytes("png")))
    return pytesseract.image_to_string(img, config="--psm 6")


def parse_text(text: str) -> Invoice:
    flat = " ".join(text.split())

    def find(pattern):
        m = re.search(pattern, flat, re.I)
        return m.group(1).strip() if m else None

    gstins = re.findall(r"\b(\d{2}[A-Z0-9]{13})\b", flat)
    items = []
    # One item per line: "<description> <qty> <rate> <amount>" (OCR keeps table rows on one line).
    # OCR adds grid-line noise like "3)" or "_" or "|" around cells, so allow non-word junk between them.
    sep = r"[\s|_()\[\]~—-]+"  # spaces plus table-line noise OCR leaves between cells
    for line in text.splitlines():
        m = re.match(rf"^\s*(.+?)\s+(\d+){sep}{NUM}{sep}{NUM}[\s|_)\]~—-]*$", line)
        if m and not m.group(1).lower().startswith(("description", "taxable", "grand")):
            items.append(LineItem(description=m.group(1).strip(), qty=float(m.group(2)),
                                  rate=_num(m.group(3)), amount=_num(m.group(4))))
    return Invoice(
        invoice_no=find(r"(?:Invoice No|Inv #)\s*:?\s*([A-Z]{3}/\d{2}-\d{2}/\d{4})"),
        invoice_date=find(r"(?:Invoice Date|Dated)\s*:?\s*(\d{4}-\d{2}-\d{2})"),
        seller_name=find(r"TAX INVOICE\s+(.+?)\s+GSTIN"),
        seller_gstin=gstins[0] if gstins else None,
        buyer_gstin=gstins[1] if len(gstins) > 1 else None,
        line_items=items,
        taxable_value=_num(find(rf"Taxable Value\s*{NUM}")),
        cgst=_num(find(rf"CGST @ 9%\s*{NUM}")) or 0.0,
        sgst=_num(find(rf"SGST @ 9%\s*{NUM}")) or 0.0,
        igst=_num(find(rf"IGST @ 18%\s*{NUM}")) or 0.0,
        grand_total=_num(find(rf"Grand Total\s*{NUM}")),
    )


def _typed_items(page) -> list[LineItem]:
    """Typed PDFs: read the line-item table cell by cell (more reliable than line regexes)."""
    items = []
    for t in page.find_tables().tables:
        rows = t.extract()
        if rows and rows[0][:1] == ["Description"]:
            for row in rows[1:]:
                # Detected columns can be split or shifted, so use the non-empty cells only.
                # An item row = description + qty + rate + amount; totals rows have just 2 cells.
                cells = [c.strip() for c in row if c and c.strip()]
                if len(cells) == 4 and re.fullmatch(r"\d+", cells[1]) and all(re.fullmatch(NUM, c) for c in cells[2:]):
                    items.append(LineItem(description=cells[0], qty=float(cells[1]),
                                          rate=_num(cells[2]), amount=_num(cells[3])))
    return items


def extract_rules(path: str | Path) -> Extraction:
    page = pymupdf.open(path)[0]
    text = page.get_text()
    method = "text"
    if len(text.strip()) < 20:  # no text layer: it's a scanned image
        text, method = _ocr(page), "ocr"
    inv = parse_text(text)
    if method == "text":
        inv.line_items = _typed_items(page) or inv.line_items
    found = sum(getattr(inv, f) not in (None, "") for f in REQUIRED) + bool(inv.line_items)
    conf = found / (len(REQUIRED) + 1)
    if method == "ocr":
        conf *= 0.85  # OCR can misread digits even when every field is "found"
    return Extraction(inv, method, round(conf, 3))


# ------------------------------------------------------------------ vision LLM
VISION_TOOL = {"name": "record_invoice", "description": "Record the fields printed on this invoice exactly as printed.",
               "input_schema": Invoice.model_json_schema()}


def extract_vision(path: str | Path, client, model: str) -> Extraction:
    data = base64.standard_b64encode(Path(path).read_bytes()).decode()
    resp = client.messages.create(
        model=model, max_tokens=1500, temperature=0, tools=[VISION_TOOL],
        tool_choice={"type": "tool", "name": "record_invoice"},
        messages=[{"role": "user", "content": [
            {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}},
            {"type": "text", "text": "Extract this GST invoice. Copy numbers and GSTINs exactly as printed, "
                                     "even if they look wrong; dates as YYYY-MM-DD; missing fields as null."}]}])
    inv = Invoice.model_validate(next(b for b in resp.content if b.type == "tool_use").input)
    found = sum(getattr(inv, f) not in (None, "") for f in REQUIRED) + bool(inv.line_items)
    return Extraction(inv, "vision", round(found / (len(REQUIRED) + 1), 3))
