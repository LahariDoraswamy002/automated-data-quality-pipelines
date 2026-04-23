-- Negative paid amounts never appear in trusted marts.
select total_paid, medical_paid, pharmacy_paid
from {{ ref('fct_member_month') }}
where total_paid < 0 or medical_paid < 0 or pharmacy_paid < 0
   or ed_visits < 0 or ip_admits < 0
