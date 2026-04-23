{{ config(materialized='table') }}

select
    cast(provider_id as varchar)                              as provider_id,
    provider_name,
    case when specialty in (
        'Primary Care', 'Cardiology', 'Endocrinology', 'Oncology',
        'Behavioral Health', 'Orthopedics', 'Pulmonology'
    ) then specialty else null end                             as specialty,
    region,
    quality_tier,
    current_timestamp                                          as _loaded_at
from {{ source('raw', 'providers') }}
where provider_id is not null
