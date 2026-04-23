# Databricks notebook source
# MAGIC %md
# MAGIC # Silver transform
# MAGIC
# MAGIC Triggers the dbt project in-place using `dbt-databricks`. The same model
# MAGIC definitions under `/dbt/models` are used locally against DuckDB and here
# MAGIC against the Databricks warehouse.

# COMMAND ----------
# MAGIC %sh
# MAGIC set -euxo pipefail
# MAGIC cd /Workspace/Repos/analytics/dq_pipelines/dbt
# MAGIC dbt deps --profiles-dir ./profiles
# MAGIC dbt run  --profiles-dir ./profiles --target databricks --select staging intermediate

# COMMAND ----------
# MAGIC %sh
# MAGIC cd /Workspace/Repos/analytics/dq_pipelines/dbt
# MAGIC dbt test --profiles-dir ./profiles --target databricks --select staging
