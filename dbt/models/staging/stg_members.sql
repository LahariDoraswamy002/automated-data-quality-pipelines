{{ config(materialized='table') }}

with source as (
    select * from {{ source('raw', 'members') }}
),

cleansed as (
    select
        cast(member_id as varchar)                 as member_id,
        cast(
            case
                when age is null or age < 0 or age > 105 then null
                else age
            end as integer
        )                                           as age,
        case when sex in ('F', 'M') then sex else null end as sex,
        case when region in ('Northeast', 'Midwest', 'South', 'West') then region else null end as region,
        case when line_of_business in ('Commercial', 'Medicare', 'Medicaid', 'Dual_Eligible')
            then line_of_business else null
        end                                        as line_of_business,
        cast(enrollment_start as date)             as enrollment_start,
        cast(enrollment_end as date)               as enrollment_end,
        case
            when email like '%@%' then lower(email)
            else null
        end                                        as email,
        current_timestamp                          as _loaded_at
    from source
    where member_id is not null
),

deduped as (
    select *
    from (
        select
            *,
            row_number() over (partition by member_id order by enrollment_start desc nulls last) as rn
        from cleansed
    )
    where rn = 1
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
    _loaded_at
from deduped
