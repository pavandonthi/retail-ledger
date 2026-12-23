-- One audit row per occurrence, including unmatched occurrences on either sheet.
CREATE OR REPLACE VIEW staging.sheet_overlap AS
WITH ranked AS (
    SELECT *,
           row_number() OVER (
               PARTITION BY workbook_sha256, sheet_name, invoice, stock_code,
                            description, quantity, invoice_date, price, customer_id, country
               ORDER BY excel_row
           ) AS occurrence
    FROM raw.invoice_lines
    WHERE delivery_date BETWEEN DATE '2010-12-01' AND DATE '2010-12-09'
      AND sheet_name IN ('Year 2009-2010', 'Year 2010-2011')
)
SELECT workbook_sha256, invoice_date::date AS delivery_date, occurrence,
       min(excel_row) FILTER (WHERE sheet_name = 'Year 2009-2010') AS first_sheet_row,
       min(excel_row) FILTER (WHERE sheet_name = 'Year 2010-2011') AS second_sheet_row,
       quantity * price AS signed_gbp
FROM ranked
GROUP BY workbook_sha256, invoice, stock_code, description, quantity,
         invoice_date, price, customer_id, country, occurrence;

-- Retain the earlier sheet's copy when both physical rows exist.
CREATE OR REPLACE VIEW staging.canonical_invoice_lines AS
SELECT line.*
FROM raw.invoice_lines AS line
WHERE NOT EXISTS (
    SELECT 1
    FROM staging.sheet_overlap AS pair
    WHERE line.sheet_name = 'Year 2010-2011'
      AND pair.workbook_sha256 = line.workbook_sha256
      AND pair.second_sheet_row = line.excel_row
      AND pair.first_sheet_row IS NOT NULL
);
