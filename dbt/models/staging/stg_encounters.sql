{{ config(materialized='table') }}

select
    cast(encounter_id as varchar) as encounter_id,
    cast(member_id as varchar)    as member_id,
    cast(provider_id as varchar)  as provider_id,
    case when encounter_type in ('ED', 'Inpatient', 'Outpatient', 'PCP', 'Specialist')
         then encounter_type else null end as encounter_type,
    cast(service_date as date)    as service_date,
    strftime(cast(service_date as date), '%Y-%m') as year_month,
    case when los_days is null or los_days < 0 or los_days > 365 then null
         else cast(los_days as integer) end as los_days,
    case when paid_amount is null or paid_amount < 0 then null
         else cast(paid_amount as decimal(12, 2)) end as paid_amount,
    current_timestamp             as _loaded_at
from {{ source('raw', 'encounters') }}
where encounter_id is not null
