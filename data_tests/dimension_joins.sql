-- Every posting must resolve to exactly one date and one customer.
select p.workbook_sha256, p.sheet_name, p.excel_row
from {{ ref('stg_postings') }} as p
left join {{ ref('dim_date') }} as d
  on d.calendar_date = p.invoice_date::date
left join {{ ref('dim_customer') }} as c
  on c.customer_key = {{ customer_key('p.customer_id') }}
group by p.workbook_sha256, p.sheet_name, p.excel_row
having count(*) <> 1 or count(d.calendar_date) <> 1 or count(c.customer_key) <> 1
