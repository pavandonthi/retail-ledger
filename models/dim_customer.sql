{{ config(schema='marts') }}

with known as (
    select distinct nullif(trim(customer_id), '') as customer_id
    from {{ ref('stg_postings') }}
)
select {{ customer_key('customer_id') }} as customer_key,
       customer_id, false as is_unknown
from known
where customer_id is not null

union all

select 'unknown', null::text, true
