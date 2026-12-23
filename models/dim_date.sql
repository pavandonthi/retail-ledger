{{ config(schema='marts') }}

with bounds as (
    select min(invoice_date)::date as first_day, max(invoice_date)::date as last_day
    from {{ ref('stg_postings') }}
),
calendar as (
    select first_day + day_offset as calendar_date
    from bounds
    cross join lateral generate_series(0, last_day - first_day) as days(day_offset)
)
select calendar_date,
       extract(year from calendar_date)::integer as calendar_year,
       extract(quarter from calendar_date)::integer as calendar_quarter,
       date_trunc('month', calendar_date::timestamp)::date as month_start,
       date_trunc('week', calendar_date::timestamp)::date as week_start,
       extract(isodow from calendar_date)::integer as iso_weekday,
       extract(isodow from calendar_date) >= 6 as is_weekend
from calendar
