-- Day 3: 10 business questions over the synthetic vendor-payments data.
-- Run all: python day03_sql/run_queries.py

-- Q1. Top 5 vendors by total amount paid
SELECT v.name, v.category, COUNT(*) AS payments, SUM(p.amount_inr) AS total_inr
FROM payments p JOIN vendors v USING (vendor_id)
WHERE p.status = 'paid'
GROUP BY v.name, v.category
ORDER BY total_inr DESC
LIMIT 5;

-- Q2. Duplicate payments: same vendor + invoice number + amount paid more than once
SELECT vendor_id, invoice_no, amount_inr, payment_id, paid_on
FROM (
    SELECT p.*,
           COUNT(*) OVER (PARTITION BY vendor_id, invoice_no, amount_inr) AS copies,
           ROW_NUMBER() OVER (PARTITION BY vendor_id, invoice_no, amount_inr ORDER BY paid_on) AS nth
    FROM payments p
) t
WHERE copies > 1 AND nth > 1          -- nth > 1 = the extra (duplicate) payment
ORDER BY vendor_id, invoice_no;

-- Q3. Monthly totals paid (by month of payment)
SELECT DATE_TRUNC('month', paid_on)::date AS month, COUNT(*) AS payments, SUM(amount_inr) AS total_inr
FROM payments
WHERE paid_on IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- Q4. Late payments: paid after due date, with days late
SELECT p.payment_id, v.name, p.invoice_no, p.due_date, p.paid_on,
       p.paid_on - p.due_date AS days_late, p.amount_inr
FROM payments p JOIN vendors v USING (vendor_id)
WHERE p.paid_on > p.due_date
ORDER BY days_late DESC
LIMIT 10;

-- Q5. Late-payment rate per vendor (only vendors with 10+ paid invoices)
SELECT v.name,
       COUNT(*) AS paid_invoices,
       ROUND(100.0 * AVG((p.paid_on > p.due_date)::int), 1) AS pct_late
FROM payments p JOIN vendors v USING (vendor_id)
WHERE p.paid_on IS NOT NULL
GROUP BY v.name
HAVING COUNT(*) >= 10
ORDER BY pct_late DESC;

-- Q6. Outstanding (unpaid) invoices already past due as of 2026-11-30
SELECT v.name, p.invoice_no, p.due_date, DATE '2026-11-30' - p.due_date AS days_overdue, p.amount_inr
FROM payments p JOIN vendors v USING (vendor_id)
WHERE p.status = 'unpaid' AND p.due_date < DATE '2026-11-30'
ORDER BY days_overdue DESC;

-- Q7. Spend by category with share of total
SELECT v.category, SUM(p.amount_inr) AS total_inr,
       ROUND(100.0 * SUM(p.amount_inr) / SUM(SUM(p.amount_inr)) OVER (), 1) AS pct_of_total
FROM payments p JOIN vendors v USING (vendor_id)
WHERE p.status = 'paid'
GROUP BY v.category
ORDER BY total_inr DESC;

-- Q8. Average days from invoice to payment per payment-terms bucket
SELECT v.payment_terms_days, ROUND(AVG(p.paid_on - p.invoice_date), 1) AS avg_days_to_pay, COUNT(*) AS n
FROM payments p JOIN vendors v USING (vendor_id)
WHERE p.paid_on IS NOT NULL
GROUP BY v.payment_terms_days
ORDER BY v.payment_terms_days;

-- Q9. Unusually large payments: more than 3x that vendor's median amount
SELECT p.payment_id, v.name, p.amount_inr, ROUND(m.median_inr, 2) AS vendor_median
FROM payments p
JOIN vendors v USING (vendor_id)
JOIN (
    SELECT vendor_id, PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY amount_inr)::numeric AS median_inr
    FROM payments GROUP BY vendor_id
) m USING (vendor_id)
WHERE p.amount_inr > 3 * m.median_inr
ORDER BY p.amount_inr / m.median_inr DESC
LIMIT 10;

-- Q10. Month-over-month change in total paid
SELECT month, total_inr,
       ROUND(100.0 * (total_inr - LAG(total_inr) OVER (ORDER BY month)) / LAG(total_inr) OVER (ORDER BY month), 1) AS mom_pct
FROM (
    SELECT DATE_TRUNC('month', paid_on)::date AS month, SUM(amount_inr) AS total_inr
    FROM payments WHERE paid_on IS NOT NULL GROUP BY 1
) t
ORDER BY month;
