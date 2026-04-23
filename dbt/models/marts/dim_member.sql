{{ config(materialized='table') }}

with base as (
    select
        member_id,
        cast(age as integer) as age,
        sex,
        region,
        line_of_business,
        enrollment_start,
        enrollment_end,
        email
    from {{ ref('stg_members') }}
)

select
    member_id,
    age,
    sex,
    region,
    line_of_business,
    enrollment_start,
    enrollment_end,
    email,
    case
        when age is null       then null
        when age < 18          then '0_17'
        when age < 35          then '18_34'
        when age < 50          then '35_49'
        when age < 65          then '50_64'
        else                        '65_plus'
    end as age_band
from base
