-- Unique combination test for fct_utilization grain.
select year_month, region, line_of_business, count(*) as n
from {{ ref('fct_utilization') }}
group by year_month, region, line_of_business
having count(*) > 1
