{{ config(materialized='table') }}

-- Monthly utilization fact, pre rolled up to region and line of business.
-- Ready for the executive dashboards.

select
    year_month,
    region,
    line_of_business,
    count(*)                                         as member_months,
    sum(total_paid)                                  as total_paid,
    sum(ed_visits) * 12000.0 / nullif(count(*), 0)   as ed_per_1000,
    sum(ip_admits) * 12000.0 / nullif(count(*), 0)   as ip_per_1000,
    sum(total_paid) * 1.0 / nullif(count(*), 0)      as pmpm
from {{ ref('fct_member_month') }}
where region is not null and line_of_business is not null
group by 1, 2, 3
