-- Every posting must resolve to one member of each dimension.
select p.workbook_sha256, p.sheet_name, p.excel_row
from {{ ref('stg_postings') }} as p
left join {{ ref('dim_date') }} as d
  on d.calendar_date = p.invoice_date::date
left join {{ ref('dim_customer') }} as c
  on c.customer_key = {{ customer_key('p.customer_id') }}
left join {{ ref('dim_product') }} as product on product.stock_code = p.stock_code
left join {{ ref('dim_country') }} as country on country.country = p.country
group by p.workbook_sha256, p.sheet_name, p.excel_row
having count(*) <> 1 or count(d.calendar_date) <> 1 or count(c.customer_key) <> 1
    or count(product.stock_code) <> 1 or count(country.country) <> 1
