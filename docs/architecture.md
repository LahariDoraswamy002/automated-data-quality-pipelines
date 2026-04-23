# Architecture

This document walks through the moving parts of the pipeline, how they fit together, and what happens when a gate fails.

## Data flow

```
 sources  →  raw schema  →  GE raw gate  →  dbt staging  →  dbt intermediate  →  dbt marts  →  GE marts gate  →  BI
```

| Stage              | Tool               | Purpose                                                                                   |
|--------------------|--------------------|-------------------------------------------------------------------------------------------|
| Extract and load   | Python             | Pulls CSVs (or reads from a source system) and lands them in `raw.*` unchanged             |
| GE raw gate        | Great Expectations | Structural and value level checks. Stops pipeline on hard failure                          |
| dbt staging        | dbt                | Renames, types, domain constraints, deduplication                                         |
| dbt intermediate   | dbt                | Member month backbone and other reusable joins                                            |
| dbt marts          | dbt                | Dimensional model: dim_member, dim_provider, fct_member_month, fct_utilization             |
| GE marts gate      | Great Expectations | Business level checks on the publishing table. Stops the publish if it fails               |
| publish_metrics    | Python             | Aggregates GE + dbt results into one HTML + JSON view and alerts Slack on regression       |

## Orchestration

In production both DAGs live in an Airflow deployment that points at the project repo via `dags_folder=/opt/airflow/dags/dq_pipelines`.

| DAG                          | Schedule     | Purpose                                                |
|------------------------------|--------------|--------------------------------------------------------|
| `daily_elt_pipeline`         | 06:00 UTC    | Full ELT with DQ gates                                 |
| `data_quality_monitoring`    | hourly       | GE only sweep used when source systems push outside ELT |

On Databricks the same flow is expressed as a multi-task job (`databricks/jobs/daily_dq_job.json`) with three notebooks: bronze ingest, silver (dbt), gold (dbt + GE gate).

## Failure containment

1. **Raw gate failure**
   dbt never runs. The previous day's marts stay published. Slack notification fires with a link to the failing expectation and sample rows. On call acknowledges, investigates, and either patches the source or raises the tolerance in the expectation after review.
2. **dbt test failure**
   `error` severity blocks the DAG. `warn` severity surfaces the issue but lets downstream run. Warn level tests are reviewed weekly during ops sync.
3. **Marts gate failure**
   Final publish step is skipped. BI consumers continue to see the last good refresh. Slack alert includes the exact expectation, the failing column, and rows sampled.

## Data model

The dbt project produces a classic Kimball dimensional model.

```
dim_member                       fct_member_month (member_id, year_month)
  member_id PK                      ├── member_id FK  (dim_member)
  age_band                          ├── total_paid
  region                            ├── medical_paid, pharmacy_paid
  line_of_business                  ├── ed_visits, ip_admits, op_visits, pcp_visits, specialist_visits
  enrollment_start/end              └── total_los_days

dim_provider                     fct_utilization (year_month, region, line_of_business)
  provider_id PK                    ├── member_months
  specialty                         ├── total_paid
  quality_tier                      ├── pmpm, ed_per_1000, ip_per_1000
```

Grain of every fact is enforced by a compound uniqueness test at the dbt layer and a Great Expectations compound uniqueness expectation at the marts gate.

## Observability

Every run emits two artifacts:

* `reports/ge_results_raw.json` and `reports/ge_results_marts.json` with machine readable pass/fail detail.
* `reports/dq_summary.html` with a one glance view used inside the Airflow UI's extra links and shared with the broader team.

Historical trends are tracked by inserting a summary row into `analytics.dq_run_log` via the `log_run_metrics` dbt macro. A BI dashboard on that table gives the data platform team a rolling view of DQ health.

## Security and compliance

Source data in this repo is synthetic. In production the raw layer is encrypted at rest, masked in the warehouse via Databricks Unity Catalog column masks, and only the marts layer is exposed to BI consumers. Every run writes a row into the audit log with the DAG id, run id, and checkpoint status for compliance review.
