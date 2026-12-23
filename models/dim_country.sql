{{ config(schema='marts') }}

-- Country belongs to the posting, even when the customer is known.
select distinct country
from {{ ref('stg_postings') }}
