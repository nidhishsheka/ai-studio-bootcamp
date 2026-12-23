from pydantic import BaseModel


class LineItem(BaseModel):
    description: str
    qty: float
    rate: float
    amount: float


class Invoice(BaseModel):
    invoice_no: str | None = None
    invoice_date: str | None = None          # YYYY-MM-DD
    seller_name: str | None = None
    seller_gstin: str | None = None
    buyer_gstin: str | None = None
    line_items: list[LineItem] = []
    taxable_value: float | None = None
    cgst: float = 0.0
    sgst: float = 0.0
    igst: float = 0.0
    grand_total: float | None = None


REQUIRED = ["invoice_no", "invoice_date", "seller_name", "seller_gstin", "buyer_gstin", "taxable_value", "grand_total"]
