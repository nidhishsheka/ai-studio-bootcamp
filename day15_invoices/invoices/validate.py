"""Check an extracted invoice with arithmetic and GST rules. Returns a list of issues ([] = clean).

These checks catch errors the extractor is confident about: a model (or OCR) can read every
digit "confidently" and the invoice can still be wrong, or be read wrong.
"""

from invoices.gstin import is_valid, state_code
from invoices.schema import Invoice

TOL = 1.0  # rupees: allow paise rounding


def validate(inv: Invoice) -> list[str]:
    issues = []
    for label, g in [("seller", inv.seller_gstin), ("buyer", inv.buyer_gstin)]:
        if not is_valid(g):
            issues.append(f"{label} GSTIN {g!r} fails format/check-digit")

    for i, li in enumerate(inv.line_items, start=1):
        if abs(li.qty * li.rate - li.amount) > TOL:
            issues.append(f"line {i}: {li.qty} x {li.rate} != {li.amount}")
    if inv.line_items and inv.taxable_value is not None:
        s = sum(li.amount for li in inv.line_items)
        if abs(s - inv.taxable_value) > TOL:
            issues.append(f"line items sum {s:.2f} != taxable value {inv.taxable_value:.2f}")

    if inv.taxable_value is not None and is_valid(inv.seller_gstin) and is_valid(inv.buyer_gstin):
        intra = state_code(inv.seller_gstin) == state_code(inv.buyer_gstin)
        expected = round(inv.taxable_value * 0.09, 2)
        if intra:  # same state: CGST 9% + SGST 9%, no IGST
            if inv.igst:
                issues.append("IGST charged on an intra-state supply")
            for name, val in [("CGST", inv.cgst), ("SGST", inv.sgst)]:
                if abs(val - expected) > TOL:
                    issues.append(f"{name} {val:.2f} != 9% of taxable ({expected:.2f})")
        else:      # different states: IGST 18%, no CGST/SGST
            if inv.cgst or inv.sgst:
                issues.append("CGST/SGST charged on an inter-state supply")
            if abs(inv.igst - 2 * expected) > TOL:
                issues.append(f"IGST {inv.igst:.2f} != 18% of taxable ({2 * expected:.2f})")

    if inv.grand_total is not None and inv.taxable_value is not None:
        expected_total = inv.taxable_value + inv.cgst + inv.sgst + inv.igst
        if abs(inv.grand_total - expected_total) > TOL:
            issues.append(f"grand total {inv.grand_total:.2f} != taxable + tax ({expected_total:.2f})")
    return issues
