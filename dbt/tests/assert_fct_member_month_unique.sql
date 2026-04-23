-- Unique combination test for fct_member_month grain.
select member_id, year_month, count(*) as n
from {{ ref('fct_member_month') }}
group by member_id, year_month
having count(*) > 1
