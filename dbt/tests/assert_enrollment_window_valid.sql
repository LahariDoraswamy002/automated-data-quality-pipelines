{{ config(severity='warn') }}

-- Every surviving staged member should have enrollment_start <= enrollment_end.
-- Rows that fail are escalated to the ops team but do not block downstream.

select member_id, enrollment_start, enrollment_end
from {{ ref('stg_members') }}
where enrollment_start is not null
  and enrollment_end is not null
  and enrollment_start > enrollment_end
