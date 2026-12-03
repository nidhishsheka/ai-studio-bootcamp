DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS vendors;

CREATE TABLE vendors (
    vendor_id           TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,
    city                TEXT NOT NULL,
    payment_terms_days  INT  NOT NULL
);

CREATE TABLE payments (
    payment_id    INT PRIMARY KEY,
    vendor_id     TEXT NOT NULL REFERENCES vendors(vendor_id),
    invoice_no    TEXT NOT NULL,
    invoice_date  DATE NOT NULL,
    due_date      DATE NOT NULL,
    paid_on       DATE,
    amount_inr    NUMERIC(12, 2) NOT NULL CHECK (amount_inr > 0),
    status        TEXT NOT NULL CHECK (status IN ('paid', 'unpaid'))
);
