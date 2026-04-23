-- Fails if any claim was recorded with a service date more than the configured
-- tolerance in the future. Catches timezone bugs and source system mistakes.

with bad as (
    select service_date
    from {{ ref('stg_claims') }}
    where service_date > current_date + interval ({{ var('max_future_tolerance_days') }}) day
)

select * from bad
