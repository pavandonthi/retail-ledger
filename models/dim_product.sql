{{ config(schema='marts') }}

-- Prefer the latest nonblank description. Keep the source of the selection.
with observations as (
    select stock_code, nullif(trim(description), '') as label,
           invoice_date, workbook_sha256, sheet_name, excel_row
    from {{ ref('stg_postings') }}
)
select distinct on (stock_code)
       stock_code,
       coalesce(label, stock_code) as display_label,
       label is null as uses_stock_code,
       invoice_date as observed_at,
       workbook_sha256, sheet_name, excel_row
from observations
order by stock_code, (label is null), invoice_date desc nulls last,
         workbook_sha256, sheet_name, excel_row
