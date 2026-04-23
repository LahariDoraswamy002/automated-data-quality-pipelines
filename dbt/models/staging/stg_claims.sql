{{ config(materialized='table') }}

with source as (
    select * from {{ source('raw', 'claims') }}
)

select
    cast(claim_id as varchar)     as claim_id,
    cast(member_id as varchar)    as member_id,
    cast(provider_id as varchar)  as provider_id,
    cast(service_date as date)    as service_date,
    strftime(cast(service_date as date), '%Y-%m') as year_month,
    case when paid_amount is null or paid_amount < 0 then null
         else cast(paid_amount as decimal(12, 2)) end    as paid_amount,
    case when billed_amount is null or billed_amount < 0 then null
         else cast(billed_amount as decimal(12, 2)) end  as billed_amount,
    case when claim_type in ('Medical', 'Pharmacy') then claim_type else null end as claim_type,
    diagnosis_code,
    current_timestamp as _loaded_at
from source
where claim_id is not null
