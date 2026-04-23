{{ config(materialized='table') }}

-- Builds the member-month backbone used by downstream marts.
-- Expands each member across every month they were enrolled.

with months as (
    select strftime(range, '%Y-%m') as year_month,
           cast(range as date) as month_start
    from range(date '2023-01-01', date '2026-01-01', interval 1 month)
),

members as (
    select *
    from {{ ref('stg_members') }}
    where enrollment_start is not null and enrollment_end is not null
      and enrollment_start <= enrollment_end
)

select
    m.member_id,
    m.age,
    m.sex,
    m.region,
    m.line_of_business,
    mo.year_month,
    mo.month_start
from members m
cross join months mo
where mo.month_start >= date_trunc('month', m.enrollment_start)
  and mo.month_start <= date_trunc('month', m.enrollment_end)
