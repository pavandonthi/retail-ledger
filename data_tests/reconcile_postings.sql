-- Detect lost or multiplied lines even if offsetting amounts cancel out.
with differences as (
    select workbook_sha256, sheet_name, excel_row, signed_gbp, 1 as delta
    from {{ ref('stg_invoice_lines') }}
    union all
    select workbook_sha256, sheet_name, excel_row, signed_gbp, -1 as delta
    from {{ ref('stg_postings') }}
    where posting_type is not null
)
select workbook_sha256, sheet_name, excel_row, signed_gbp
from differences
group by workbook_sha256, sheet_name, excel_row, signed_gbp
having sum(delta) <> 0
