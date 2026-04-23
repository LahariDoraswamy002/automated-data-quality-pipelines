# Data Contract

Every BI consumer should read this page. It defines what the marts publish, at what grain, and at what freshness. If you need something that is not listed here, open a ticket with the data platform team before coding against it.

## fct_member_month

| Attribute         | Value                                            |
|-------------------|--------------------------------------------------|
| Grain             | one row per `member_id` per `year_month`          |
| Update frequency  | daily at 06:00 UTC                                |
| Freshness SLA     | no older than 24 hours                            |
| Breakage SLA      | restored within 4 business hours                  |
| Primary key       | (`member_id`, `year_month`)                       |

### Columns

| Column             | Type          | Nullable | Description                                   |
|--------------------|---------------|----------|-----------------------------------------------|
| member_id          | varchar       | no       | Stable member identifier                      |
| year_month         | varchar(7)    | no       | `YYYY-MM` of the observation                  |
| month_start        | date          | no       | First day of the observation month            |
| age                | integer       | yes      | Member age at month start                     |
| sex                | varchar(1)    | yes      | F or M                                        |
| region             | varchar       | yes      | Northeast, Midwest, South, West               |
| line_of_business   | varchar       | yes      | Commercial, Medicare, Medicaid, Dual_Eligible |
| medical_paid       | decimal(12,2) | no       | Medical claim paid in the month               |
| pharmacy_paid      | decimal(12,2) | no       | Pharmacy claim paid in the month              |
| total_paid         | decimal(12,2) | no       | medical_paid + pharmacy_paid                  |
| claim_count        | integer       | no       | Number of claim records in the month          |
| ed_visits          | integer       | no       | Count of ED encounters                        |
| ip_admits          | integer       | no       | Count of inpatient admissions                 |
| op_visits          | integer       | no       | Count of outpatient encounters                |
| pcp_visits         | integer       | no       | Count of primary care encounters              |
| specialist_visits  | integer       | no       | Count of specialist encounters                |
| total_los_days     | integer       | no       | Sum of inpatient length of stay days          |

### Non obvious semantics

* `total_paid` is exactly `medical_paid + pharmacy_paid`. Any consumer that needs a different split should use those columns directly instead of reverse engineering the total.
* `ed_visits` counts encounters at the encounter grain, not claim lines. A single ED visit with five billed procedures is one visit.
* A member month with zero claims and zero encounters is still emitted (enrollment is the source of truth for membership). Consumers should not filter out zero rows.

## fct_utilization

| Attribute         | Value                                                  |
|-------------------|--------------------------------------------------------|
| Grain             | one row per (`year_month`, `region`, `line_of_business`) |
| Update frequency  | daily at 06:00 UTC                                      |
| Freshness SLA     | no older than 24 hours                                  |
| Primary key       | (`year_month`, `region`, `line_of_business`)             |

Columns: `member_months`, `total_paid`, `pmpm`, `ed_per_1000`, `ip_per_1000`.

## Severity of DQ failures

| Gate                              | Failure consequence                                    |
|-----------------------------------|--------------------------------------------------------|
| Raw gate hard rule                | Pipeline stops. No new marts publish                   |
| Raw gate `mostly` tolerance       | Pipeline continues. Warning posted to Slack            |
| dbt test error                    | DAG marks failed. Previous marts stay published        |
| dbt test warn                     | DAG marks success with warning. Weekly review         |
| Marts gate hard rule              | Final publish skipped. BI continues to see last good   |

## Contact

Data platform team: `#data-platform` in Slack. After hours pager rotation is on PagerDuty under `data_quality_primary`.
