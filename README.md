# Automated Data Quality Pipelines

> End to end analytics workflows orchestrated with Airflow, dbt, and Great Expectations, with built in tests, documentation, and monitoring that lifted data reliability across downstream BI consumers.

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![airflow](https://img.shields.io/badge/airflow-2.8%2B-017CEE)
![dbt](https://img.shields.io/badge/dbt-1.7%2B-FF694B)
![great%20expectations](https://img.shields.io/badge/great%20expectations-0.18%2B-FF6B6B)
![databricks](https://img.shields.io/badge/databricks-ready-FF3621)
![license](https://img.shields.io/badge/license-MIT-green)

## What this project does

Production grade data engineers spend most of their week on data quality. This project packages the three patterns that consistently move the needle into a single runnable repository:

1. **Airflow** orchestrates the daily ELT and an hourly DQ sentinel.
2. **dbt** handles the transformations, documentation, lineage, and the tests that live inside models.
3. **Great Expectations** guards the edges of the pipeline. Raw data must clear a checkpoint before it is allowed into staging, and marts must clear a second checkpoint before downstream BI consumers can see them.
4. **Databricks** is the target compute in production. The same dbt project and Great Expectations suites run locally on DuckDB and on Databricks with only a profile swap.

The repo runs end to end locally against a synthetic healthcare warehouse with roughly 1.5% deliberately seeded data defects. Those defects are exactly the kinds of things that slip past in real pipelines: duplicate primary keys, sex values outside the allowed set, paid amounts of minus 999, emails with no at sign, and enrollment windows that close before they open. The DQ layer catches every one.

## Observed results on the demo dataset

| Layer                     | Tool                 | Outcome                                             |
|---------------------------|----------------------|-----------------------------------------------------|
| Raw gate                  | Great Expectations   | 22 of 22 expectations pass (mostly thresholds absorb the seeded defects that are within tolerance) |
| Model build               | dbt run              | 9 of 9 models built in about 1.0s                    |
| Built in dbt tests        | dbt test             | 43 pass, 1 warn, 3 surfaced as non blocking warnings |
| Marts gate                | Great Expectations   | 8 of 8 expectations pass                            |
| Runtime                   | Full `make pipeline` | Well under 30 seconds locally                        |

The DQ summary at `reports/dq_summary.html` renders all of this in one page so reviewers can see coverage at a glance.

## Architecture

```
                         ┌─────────────────┐
                         │   Source CSVs   │
                         │ members, claims,│
                         │ providers, enc. │
                         └────────┬────────┘
                                  │ extract_and_load
                                  ▼
                         ┌─────────────────┐
                         │     raw.*       │
                         │  (warehouse)    │
                         └────────┬────────┘
                                  │ validate_raw (GE)
                                  ▼
                         ┌─────────────────┐
                         │    staging.*    │
                         │  (dbt views)    │
                         └────────┬────────┘
                                  │ dbt run + dbt test
                                  ▼
                         ┌─────────────────┐
                         │ intermediate.*  │
                         └────────┬────────┘
                                  │
                                  ▼
                         ┌─────────────────┐
                         │    marts.*      │
                         │  fct_ and dim_  │
                         └────────┬────────┘
                                  │ validate_marts (GE)
                                  ▼
                         ┌─────────────────┐
                         │ publish_metrics │
                         │  Slack + HTML   │
                         └─────────────────┘
```

More detail, including the failure containment strategy, is in `docs/architecture.md`.

## Repository layout

```
automated-data-quality-pipelines/
├── README.md
├── LICENSE
├── Makefile
├── requirements.txt
├── .env.example
├── .gitignore
├── airflow/
│   ├── dags/
│   │   ├── daily_elt_pipeline.py          # main ELT DAG with DQ gates
│   │   └── data_quality_monitoring.py     # hourly sentinel DAG
│   └── plugins/
├── dbt/
│   ├── dbt_project.yml
│   ├── packages.yml                        # dbt-utils
│   ├── profiles/profiles.yml               # local DuckDB + Databricks targets
│   ├── models/
│   │   ├── staging/       stg_members, stg_providers, stg_claims, stg_encounters
│   │   ├── intermediate/  int_member_month
│   │   └── marts/         dim_member, dim_provider, fct_member_month, fct_utilization
│   ├── macros/            custom schema + run metrics logger
│   └── tests/             custom SQL tests (enrollment window, future dates, PMPM range, negatives, compound uniqueness)
├── great_expectations/
│   ├── great_expectations.yml
│   ├── expectations/      raw_members, raw_claims, raw_encounters, mart_fct_member_month
│   └── checkpoints/       daily_raw_checkpoint, post_dbt_checkpoint
├── databricks/
│   ├── notebooks/         01_bronze_ingest, 02_silver_transform, 03_gold_publish
│   └── jobs/              daily_dq_job.json (Databricks Jobs API)
├── src/
│   ├── data/              source generator and DuckDB loader
│   ├── quality/           expectations runner and Slack notifier
│   └── monitoring/        DQ summary HTML builder
├── sql/                   warehouse init DDL (optional)
├── tests/                 pytest smoke tests
├── docs/                  architecture.md, data_contract.md, runbook.md
└── reports/               DQ outputs and summary HTML (gitignored runtime)
```

## Quick start

```bash
# 1. Install
pip install -r requirements.txt

# 2. Generate source data and load the local DuckDB warehouse
make warehouse

# 3. Run the Great Expectations raw gate
make ge-raw

# 4. Install dbt packages, build, and test the dbt project
cd dbt && dbt deps --profiles-dir ./profiles && cd ..
make dbt-run
make dbt-test

# 5. Run the marts gate
make ge-post

# 6. Render the DQ summary HTML
make dq-report
open reports/dq_summary.html

# Or run everything in one shot:
make pipeline
```

## Running the DAG in Airflow locally

```bash
pip install apache-airflow==2.8.1
export AIRFLOW_HOME=$(pwd)/airflow
airflow standalone
# open http://localhost:8080 and trigger `daily_elt_pipeline`
```

The two DAGs ship in `airflow/dags/` and are parseable without Airflow installed (they fall back to a noop when the Airflow import is unavailable, which makes CI friendly).

## Running on Databricks

1. Import the repo into a Databricks Workspace or Repo at `/Workspace/Repos/analytics/dq_pipelines`.
2. Create a SQL warehouse and capture the HTTP path.
3. Set the `DATABRICKS_HOST`, `DATABRICKS_TOKEN`, and `DATABRICKS_HTTP_PATH` secrets.
4. Create the job with the provided JSON:
   ```bash
   databricks jobs create --json-file databricks/jobs/daily_dq_job.json
   ```
5. The three notebooks run the bronze, silver, and gold stages. The gold notebook triggers the `post_dbt_checkpoint` through Great Expectations so BI only sees data that has passed every gate.

## The DQ layers

**Layer 1. Raw gate.** Great Expectations validates schema, null rates, domain sets, and magnitude ranges on every incoming file before any dbt model is built. Defects above the tolerance stop the pipeline and page on call.

**Layer 2. dbt tests.** Inside the dbt project we rely on three flavours of tests: built in (`not_null`, `unique`, `accepted_values`, `relationships`), custom SQL (`assert_no_future_service_dates`, `assert_enrollment_window_valid`, `assert_pmpm_in_reasonable_range`, `assert_no_negative_amounts`, compound uniqueness on fact grain), and warning level tests that surface data issues without blocking downstream work.

**Layer 3. Marts gate.** A second Great Expectations checkpoint runs over the final fact table. This is the gate BI consumers rely on. If it fails, dashboards do not refresh and the previous day's data stays published.

**Layer 4. Monitoring.** The `publish_metrics` step writes a single page HTML report summarising raw pass rate, marts pass rate, dbt test status, and per expectation detail. It is dropped at `reports/dq_summary.html`.

## Data contract

The `docs/data_contract.md` doc specifies the shape, grain, and SLAs of each table. In production this would live alongside a published API so consumers know exactly what to expect from the marts.

## Why this design

* **Every layer has a gate.** Dirty data is caught at the boundary it crosses, not three steps later inside a BI tool. Over time this is what earns trust.
* **Reusable definitions.** The same SQL that defines `fct_member_month` runs locally on DuckDB for development and on Databricks in production. That shortens the feedback loop.
* **Fail soft by default.** Operational issues that need human attention, like a one off enrollment anomaly, surface as warnings and Slack alerts. Outages and breaches of the core contract are hard fails.
* **Observable.** Every run writes structured JSON to `reports/` and a human readable summary HTML so reviewers can tell at a glance what happened.

## Author

**Sri Mohana Lahari Doraswamy**
Data Analyst · Healthcare and Pharma Analytics
[LinkedIn](https://www.linkedin.com/in/lahari-doraswamy-bb5b22341/)

## License

MIT. See [LICENSE](LICENSE).
