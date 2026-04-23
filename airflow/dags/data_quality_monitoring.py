"""Hourly DQ sentinel DAG.

Runs only the Great Expectations gate and the publish step against whatever
the warehouse currently holds. Useful when the source system can write to the
warehouse outside of the main ELT window and we want to catch drift early.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

try:
    from airflow import DAG
    from airflow.operators.bash import BashOperator
    AIRFLOW = True
except Exception:
    AIRFLOW = False

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ARGS = {
    "owner": "data_platform",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

if AIRFLOW:
    with DAG(
        dag_id="data_quality_monitoring",
        description="Hourly DQ sweep over the warehouse",
        schedule="@hourly",
        start_date=datetime(2026, 1, 1),
        catchup=False,
        default_args=DEFAULT_ARGS,
        tags=["dq", "monitoring"],
    ) as dag:

        check_raw = BashOperator(
            task_id="check_raw",
            bash_command=f"cd {PROJECT_ROOT} && python -m src.quality.run_expectations --layer raw",
        )

        check_marts = BashOperator(
            task_id="check_marts",
            bash_command=f"cd {PROJECT_ROOT} && python -m src.quality.run_expectations --layer marts",
        )

        refresh_summary = BashOperator(
            task_id="refresh_summary",
            bash_command=f"cd {PROJECT_ROOT} && python -m src.monitoring.quality_metrics",
        )

        check_raw >> check_marts >> refresh_summary
