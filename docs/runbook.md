# Runbook

What to do when the daily DAG is red.

## Triage order

1. Open the Airflow UI. Find the failing task on `daily_elt_pipeline`.
2. Check the Slack alert in `#data-quality` for the exact expectation or test that failed.
3. Click the log url in the Slack message.

## Common failure classes

### GE raw gate failure

Most common cause is a schema drift in the source system. For example, a new value appears in `claim_type` that is not in the accepted set.

Steps:
1. Open `reports/ge_results_raw.json` for the run.
2. Look for the failing expectation and its observed value.
3. If the new value is legitimate, add it to the expectation JSON and to the relevant dbt source YAML. Redeploy.
4. If it is a source system bug, page the upstream team and hold the pipeline.

### dbt test failure

1. Run `dbt test --select <model_name> --store-failures --profiles-dir ./profiles` locally.
2. The failing rows are stored under `analytics_dbt_test__audit.<test_name>`.
3. Query that table to see the specific rows.
4. Decide: fix source, add cleansing in staging, or relax the test after review.

### GE marts gate failure

If this fires the marts never published for the day. BI dashboards continue to show yesterday's data.

Steps:
1. Identify which expectation failed in `reports/ge_results_marts.json`.
2. If it is a compound uniqueness violation, look for a duplicate key upstream. `select member_id, year_month, count(*) from analytics.marts.fct_member_month group by 1,2 having count(*) > 1`.
3. Fix and rerun the `dbt_run`, `dbt_test`, and `validate_marts` tasks only.

## Backfill

To reprocess a historical day:

```bash
airflow dags backfill daily_elt_pipeline --start-date 2026-04-01 --end-date 2026-04-01
```

On Databricks use the Jobs UI → Run now with parameters to override the logical date.

## Freshness alerts

If the daily run has not completed by 09:00 UTC the freshness monitor in the BI layer paints the affected dashboards with a yellow banner. If the run is still pending by 11:00 UTC the BI platform auto hides the affected tables.

## Escalation

Primary on call: PagerDuty rotation `data_quality_primary`.
Secondary: Data platform lead (see `docs/data_contract.md`).
