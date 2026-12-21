import json
import shutil
from pathlib import Path

import pytest

from invoices.extract import extract_rules, parse_text
from invoices.gstin import check_char, is_valid
from invoices.schema import Invoice, LineItem
from invoices.validate import validate

DATA = Path(__file__).resolve().parents[1] / "data"
TRUTH = json.loads((DATA / "ground_truth.json").read_text())


def test_gstin_check_digit():
    g = TRUTH["invoice_02.pdf"]["printed"]["seller_gstin"]
    assert is_valid(g) and check_char(g[:14]) == g[14]
    assert not is_valid(g[:14] + ("0" if g[14] != "0" else "1"))   # one wrong char is caught
    assert not is_valid(g.replace("Z", "2"))                           # the OCR misread from invoice 14
    assert not is_valid(None) and not is_valid("33ABC")


def clean_invoice(**over) -> Invoice:
    seller, buyer = TRUTH["invoice_01.pdf"]["printed"]["seller_gstin"], TRUTH["invoice_01.pdf"]["printed"]["buyer_gstin"]
    base = dict(invoice_no="X/1", invoice_date="2026-12-01", seller_name="S", seller_gstin=seller, buyer_gstin=buyer,
                line_items=[LineItem(description="a", qty=2, rate=500, amount=1000)], taxable_value=1000.0)
    intra = seller[:2] == buyer[:2]
    base.update(cgst=90.0 if intra else 0.0, sgst=90.0 if intra else 0.0, igst=0.0 if intra else 180.0, grand_total=1180.0)
    base.update(over)
    return Invoice(**base)


def test_clean_invoice_has_no_issues():
    assert validate(clean_invoice()) == []


@pytest.mark.parametrize("change, expected", [
    ({"grand_total": 2180.0}, "grand total"),
    ({"line_items": [LineItem(description="a", qty=2, rate=500, amount=900)]}, "line 1"),
    ({"taxable_value": 1200.0}, "line items sum"),
])
def test_validation_catches_maths_errors(change, expected):
    assert any(expected in i for i in validate(clean_invoice(**change)))


def test_wrong_tax_type_is_caught():
    inv = clean_invoice()
    wrong = inv.model_copy(update={"igst": 180.0, "cgst": 0.0, "sgst": 0.0}) if inv.cgst else \
        inv.model_copy(update={"igst": 0.0, "cgst": 90.0, "sgst": 90.0})
    assert validate(wrong)


def test_ocr_noise_rows_are_parsed():
    inv = parse_text("Backlight inverter VV-INV-8 3) 4,600.00 _ 13,800.00 |\nTaxable Value 13,800.00")
    assert inv.line_items[0].qty == 3 and inv.line_items[0].amount == 13800.0 and inv.taxable_value == 13800.0


def test_typed_invoice_extracted_exactly():
    ex = extract_rules(DATA / "invoices" / "invoice_02.pdf")
    want = TRUTH["invoice_02.pdf"]["printed"]
    assert ex.method == "text" and ex.confidence == 1.0
    assert ex.invoice.grand_total == want["grand_total"] and len(ex.invoice.line_items) == len(want["line_items"])


@pytest.mark.parametrize("name", ["invoice_05.pdf", "invoice_11.pdf", "invoice_13.pdf"])
def test_planted_errors_are_flagged(name):
    assert validate(extract_rules(DATA / "invoices" / name).invoice)


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")
def test_scanned_invoice_uses_ocr_with_lower_confidence():
    ex = extract_rules(DATA / "invoices" / "invoice_09.pdf")
    assert ex.method == "ocr" and ex.confidence < 0.9
