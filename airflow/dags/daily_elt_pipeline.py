"""Daily ELT pipeline orchestration.

The DAG runs the standard five step flow every morning at 06:00 UTC:

  1. extract_and_load   generate source data and load to the warehouse
  2. validate_raw       run Great Expectations against raw.*
  3. dbt_build          dbt deps + run + test + docs
  4. validate_marts     run Great Expectations against analytics marts
  5. publish_metrics    build the DQ summary HTML and ping Slack on regression

If either Great Expectations checkpoint fails with a hard error the DAG stops
and notifies the on call channel. dbt test warnings do not block.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

try:
    from airflow import DAG
    from airflow.operators.bash import BashOperator
    from airflow.operators.python import PythonOperator
    from airflow.providers.slack.operators.slack_webhook import SlackWebhookOperator
    AIRFLOW = True
except Exception:
    AIRFLOW = False


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ARGS = {
    "owner": "data_platform",
    "depends_on_past": False,
    "email_on_failure": True,
    "email": ["data_platform@example.com"],
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


def _slack_on_failure(context):
    """Post to #data-quality on task failure."""
    from src.quality.slack_notifier import post
    task = context.get("task_instance")
    dag_id = context.get("dag").dag_id
    log_url = context.get("task_instance").log_url
    text = (
        f":rotating_light: *DQ pipeline failure* in `{dag_id}` "
        f"at task `{task.task_id}`\n"
        f"Run: {context.get('run_id')}\n"
        f"Logs: {log_url}"
    )
    post(text)


if AIRFLOW:
    with DAG(
        dag_id="daily_elt_pipeline",
        description="Daily healthcare ELT with built in DQ gates",
        schedule="0 6 * * *",
        start_date=datetime(2026, 1, 1),
        catchup=False,
        default_args=DEFAULT_ARGS,
        tags=["elt", "dq", "healthcare"],
        on_failure_callback=_slack_on_failure,
    ) as dag:

        extract_and_load = BashOperator(
            task_id="extract_and_load",
            bash_command=(
                f"cd {PROJECT_ROOT} && "
                "python -m src.data.generate_source_data && "
                "python -m src.data.load_to_duckdb"
            ),
        )

        validate_raw = BashOperator(
            task_id="validate_raw",
            bash_command=f"cd {PROJECT_ROOT} && python -m src.quality.run_expectations --layer raw",
        )

        dbt_deps = BashOperator(
            task_id="dbt_deps",
            bash_command=f"cd {PROJECT_ROOT}/dbt && dbt deps --profiles-dir ./profiles",
        )

        dbt_run = BashOperator(
            task_id="dbt_run",
            bash_command=f"cd {PROJECT_ROOT}/dbt && dbt run --profiles-dir ./profiles",
        )

        dbt_test = BashOperator(
            task_id="dbt_test",
            bash_command=f"cd {PROJECT_ROOT}/dbt && dbt test --profiles-dir ./profiles",
        )

        dbt_docs = BashOperator(
            task_id="dbt_docs_generate",
            bash_command=f"cd {PROJECT_ROOT}/dbt && dbt docs generate --profiles-dir ./profiles",
        )

        validate_marts = BashOperator(
            task_id="validate_marts",
            bash_command=f"cd {PROJECT_ROOT} && python -m src.quality.run_expectations --layer marts",
        )

        publish_metrics = BashOperator(
            task_id="publish_metrics",
            bash_command=f"cd {PROJECT_ROOT} && python -m src.monitoring.quality_metrics",
        )

        extract_and_load >> validate_raw >> dbt_deps >> dbt_run >> dbt_test >> dbt_docs >> validate_marts >> publish_metrics

else:
    # Parseable without Airflow installed. This lets the file live in the repo
    # and in CI without a hard dependency on Airflow.
    def get_dag():
        return None
