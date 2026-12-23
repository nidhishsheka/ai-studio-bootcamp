"""Generate 15 synthetic GST invoices (fictional companies, valid-format GSTINs) + ground truth.

Usage: python day15_invoices/generate_invoices.py  -> data/invoices/*.pdf, data/ground_truth.json
Planted cases:
  INV 05, 11 : maths errors (wrong grand total / wrong tax) - validation must catch them
  INV 13     : bad GSTIN check digit
  INV 09, 14 : scanned: image-only PDFs (no text layer), slightly rotated and noisy -> OCR path
"""

import io
import json
import random
from pathlib import Path

import pymupdf
from PIL import Image, ImageFilter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from invoices.gstin import check_char

random.seed(15)
HERE = Path(__file__).parent
OUT = HERE / "data" / "invoices"
styles = getSampleStyleSheet()

SELLERS = [("Apex Medical Spares Pvt Ltd", "33"), ("BioCal Labs LLP", "33"), ("Kaveri Traders", "29"),
           ("Lotus Biomed Pvt Ltd", "32"), ("Delta Instruments", "27")]
BUYER = ("City Care Hospital", "33")  # Tamil Nadu: sellers in 33 charge CGST+SGST, others IGST
ITEMS = [("O2 sensor (AV-O2S-300)", 8500), ("PM kit AV-PMK-300", 14200), ("Door latch FS-DL-20", 1850),
         ("NiMH battery FS-BAT-6", 3900), ("SpO2 board VV-SPO2-8", 11800), ("Backlight inverter VV-INV-8", 4600),
         ("Calibration service (per device)", 2500), ("Field visit charge", 1500)]


def make_gstin(state: str) -> str:
    pan = "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(5)) + \
          f"{random.randint(1000, 9999)}" + random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    first14 = f"{state}{pan}1Z"
    return first14 + check_char(first14)


def make_invoice(n: int) -> dict:
    seller, state = SELLERS[n % len(SELLERS)]
    lines = []
    for desc, rate in random.sample(ITEMS, random.randint(1, 3)):
        qty = random.randint(1, 4)
        lines.append({"description": desc, "qty": qty, "rate": float(rate), "amount": float(qty * rate)})
    taxable = sum(l["amount"] for l in lines)
    intra = state == BUYER[1]
    cgst = sgst = round(taxable * 0.09, 2) if intra else 0.0
    igst = 0.0 if intra else round(taxable * 0.18, 2)
    inv = {
        "invoice_no": f"{seller.split()[0][:3].upper()}/26-27/{100 + n:04d}",
        "invoice_date": f"2026-{random.randint(10, 12):02d}-{random.randint(1, 28):02d}",
        "seller_name": seller, "seller_gstin": make_gstin(state), "buyer_gstin": make_gstin(BUYER[1]),
        "line_items": lines, "taxable_value": taxable, "cgst": cgst, "sgst": sgst, "igst": igst,
        "grand_total": round(taxable + cgst + sgst + igst, 2),
    }
    return inv


def render_pdf(inv: dict, layout: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Tax Invoice")
    money = lambda v: f"{v:,.2f}"
    head = "Invoice No" if layout == "A" else "Inv #"
    date = "Invoice Date" if layout == "A" else "Dated"
    story = [Paragraph("TAX INVOICE", styles["Title"]),
             Paragraph(f"<b>{inv['seller_name']}</b>", styles["Heading3"]),
             Paragraph(f"GSTIN: {inv['seller_gstin']}", styles["BodyText"]),
             Paragraph(f"{head}: {inv['invoice_no']}", styles["BodyText"]),
             Paragraph(f"{date}: {inv['invoice_date']}", styles["BodyText"]),
             Paragraph(f"Bill To: {BUYER[0]}, GSTIN: {inv['buyer_gstin']}", styles["BodyText"]), Spacer(1, 12)]
    rows = [["Description", "Qty", "Rate", "Amount"]] + \
           [[l["description"], str(l["qty"]), money(l["rate"]), money(l["amount"])] for l in inv["line_items"]]
    t = Table(rows, colWidths=[260, 50, 90, 90])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                           ("ALIGN", (1, 1), (-1, -1), "RIGHT")]))
    story += [t, Spacer(1, 12)]
    totals = [["Taxable Value", money(inv["taxable_value"])]]
    if inv["igst"]:
        totals.append(["IGST @ 18%", money(inv["igst"])])
    else:
        totals += [["CGST @ 9%", money(inv["cgst"])], ["SGST @ 9%", money(inv["sgst"])]]
    totals.append(["Grand Total", money(inv["grand_total"])])
    tt = Table(totals, colWidths=[400, 90])
    tt.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")]))
    story.append(tt)
    doc.build(story)
    return buf.getvalue()


def scan(pdf_bytes: bytes, angle: float) -> bytes:
    """Simulate a phone scan: rasterise, rotate slightly, blur, and save as an image-only PDF."""
    page = pymupdf.open(stream=pdf_bytes, filetype="pdf")[0]
    img = Image.open(io.BytesIO(page.get_pixmap(dpi=200).tobytes("png"))).convert("L")
    img = img.rotate(angle, expand=True, fillcolor=255).filter(ImageFilter.GaussianBlur(0.6))
    out = io.BytesIO()
    img.save(out, format="PDF", resolution=200)
    return out.getvalue()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    truth = {}
    for n in range(1, 16):
        inv = make_invoice(n)
        printed = json.loads(json.dumps(inv))  # what is printed on the page (may contain planted errors)
        if n == 5:
            printed["grand_total"] = round(printed["grand_total"] + 1000, 2)       # wrong total
        if n == 11:
            key = "igst" if printed["igst"] else "cgst"
            printed[key] = round(printed[key] * 1.5, 2)                              # wrong tax
            printed["grand_total"] = round(printed["taxable_value"] + printed["cgst"] + printed["sgst"] + printed["igst"], 2)
        if n == 13:
            g = printed["seller_gstin"]
            printed["seller_gstin"] = g[:14] + ("0" if g[14] != "0" else "1")       # bad check digit
        pdf = render_pdf(printed, "A" if n % 2 else "B")
        kind = "typed"
        if n in (9, 14):
            pdf, kind = scan(pdf, angle=1.5 if n == 9 else -2.0), "scanned"
        name = f"invoice_{n:02d}.pdf"
        (OUT / name).write_bytes(pdf)
        truth[name] = {"kind": kind, "printed": printed,
                       "planted_issue": {5: "wrong grand total", 11: "wrong tax", 13: "bad GSTIN check digit"}.get(n)}
    (HERE / "data" / "ground_truth.json").write_text(json.dumps(truth, indent=2))
    print(f"wrote 15 invoices to {OUT}")


if __name__ == "__main__":
    main()
