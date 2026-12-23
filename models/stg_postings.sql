with tagged as (
    select lines.*,
           upper(left(invoice, 1)) = 'C' as is_cancellation,
           coalesce(codes.code_category,
               case
                   when upper(trim(lines.stock_code)) ~ '^GIFT_0001_[0-9]+$' then 'voucher'
                   when upper(trim(lines.stock_code)) ~ '^[0-9]{5}[A-Z]*$' then 'merchandise'
                   else 'unclassified'
               end
           ) as code_category
    from {{ ref('stg_invoice_lines') }} as lines
    left join {{ ref('posting_codes') }} as codes
      on upper(trim(lines.stock_code)) = codes.stock_code
)
select *,
       case
           when quantity_error or price_error or timestamp_error then 'invalid'
           when is_cancellation then 'cancellation'
           when upper(left(invoice, 1)) = 'A' then 'administrative_adjustment'
           when code_category <> 'merchandise' then code_category
           when quantity < 0 and price = 0 then 'negative_stock_movement'
           when price = 0 then 'zero_value'
           when quantity > 0 and price > 0 then 'sale'
           else 'unclassified'
       end as posting_type
from tagged
