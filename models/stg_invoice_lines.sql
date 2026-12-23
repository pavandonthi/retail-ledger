-- Keep original values and coordinates available for investigating rejected fields.
with checked as (
    select *,
        coalesce(pg_input_is_valid(quantity::text, 'integer'), false) as valid_quantity,
        coalesce(
            pg_input_is_valid(price::text, 'numeric')
            and lower(trim(price::text)) not in ('nan', 'infinity', '-infinity', '+infinity', 'inf', '-inf', '+inf'),
            false
        ) as valid_price,
        coalesce(pg_input_is_valid(invoice_date::text, 'timestamp'), false) as valid_timestamp
    from {{ source('retail', 'canonical_invoice_lines') }}
),
typed as (
    select workbook_sha256, sheet_name, excel_row, invoice, stock_code,
           description, customer_id, country,
           quantity::text as source_quantity,
           price::text as source_price,
           invoice_date::text as source_invoice_date,
           case when valid_quantity then quantity::integer end as quantity,
           case when valid_price then price::numeric end as price,
           case when valid_timestamp then invoice_date::timestamp end as invoice_date,
           not valid_quantity as quantity_error,
           not valid_price as price_error,
           not valid_timestamp as timestamp_error
    from checked
)
select *, quantity * price as signed_gbp
from typed
