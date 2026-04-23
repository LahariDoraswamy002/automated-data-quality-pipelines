-- Month level PMPM should sit within an operational band. Values outside this
-- band usually mean a reconciliation error in claims or enrollment.

with monthly as (
    select year_month, sum(total_paid) * 1.0 / nullif(count(*), 0) as pmpm
    from {{ ref('fct_member_month') }}
    group by 1
)

select *
from monthly
where pmpm < 50 or pmpm > 5000
