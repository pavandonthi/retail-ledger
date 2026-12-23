-- A missing extension must fail even when SUM would silently ignore it.
with expected as (
    select count(*) as lines, sum(quantity::numeric * price::numeric) as amount
    from {{ source('retail', 'canonical_invoice_lines') }}
    where pg_input_is_valid(quantity::text, 'integer')
      and pg_input_is_valid(price::text, 'numeric')
),
actual as (
    select count(*) as lines, count(signed_gbp) as extended, sum(signed_gbp) as amount
    from {{ ref('stg_invoice_lines') }}
)
select expected.lines, actual.lines as staged_lines, actual.extended
from expected cross join actual
where actual.lines <> expected.lines
   or actual.extended <> actual.lines
   or actual.amount is distinct from expected.amount
