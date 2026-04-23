{{ config(materialized='table') }}

select
    provider_id,
    provider_name,
    specialty,
    region,
    quality_tier
from {{ ref('stg_providers') }}
