{{ config(materialized='table') }}

-- Fact at the member-month grain. Joins enrollment span to monthly claim
-- and encounter aggregates. Downstream BI consumes this model directly.

with mm as (
    select * from {{ ref('int_member_month') }}
),

claims_monthly as (
    select
        member_id,
        year_month,
        sum(case when claim_type = 'Medical' then paid_amount end)   as medical_paid,
        sum(case when claim_type = 'Pharmacy' then paid_amount end)  as pharmacy_paid,
        sum(paid_amount)                                             as total_paid,
        count(*)                                                     as claim_count
    from {{ ref('stg_claims') }}
    where paid_amount is not null
    group by 1, 2
),

encounters_monthly as (
    select
        member_id,
        year_month,
        sum(case when encounter_type = 'ED'          then 1 else 0 end) as ed_visits,
        sum(case when encounter_type = 'Inpatient'   then 1 else 0 end) as ip_admits,
        sum(case when encounter_type = 'Outpatient'  then 1 else 0 end) as op_visits,
        sum(case when encounter_type = 'PCP'         then 1 else 0 end) as pcp_visits,
        sum(case when encounter_type = 'Specialist'  then 1 else 0 end) as specialist_visits,
        sum(coalesce(los_days, 0))                                      as total_los_days
    from {{ ref('stg_encounters') }}
    group by 1, 2
)

select
    mm.member_id,
    mm.year_month,
    mm.month_start,
    mm.age,
    mm.sex,
    mm.region,
    mm.line_of_business,
    coalesce(cm.medical_paid, 0)                    as medical_paid,
    coalesce(cm.pharmacy_paid, 0)                   as pharmacy_paid,
    coalesce(cm.total_paid, 0)                      as total_paid,
    coalesce(cm.claim_count, 0)                     as claim_count,
    coalesce(em.ed_visits, 0)                       as ed_visits,
    coalesce(em.ip_admits, 0)                       as ip_admits,
    coalesce(em.op_visits, 0)                       as op_visits,
    coalesce(em.pcp_visits, 0)                      as pcp_visits,
    coalesce(em.specialist_visits, 0)               as specialist_visits,
    coalesce(em.total_los_days, 0)                  as total_los_days
from mm
left join claims_monthly cm
    on cm.member_id = mm.member_id and cm.year_month = mm.year_month
left join encounters_monthly em
    on em.member_id = mm.member_id and em.year_month = mm.year_month
