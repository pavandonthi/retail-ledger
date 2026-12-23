select workbook_sha256, sheet_name, excel_row, quantity_error, price_error, timestamp_error
from {{ ref('stg_invoice_lines') }}
where quantity_error or price_error or timestamp_error
