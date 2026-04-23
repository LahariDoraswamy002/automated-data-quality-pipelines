# Databricks notebook source
# MAGIC %md
# MAGIC # Gold publish and DQ gate
# MAGIC
# MAGIC Runs the marts models, then triggers the `post_dbt_checkpoint` through
# MAGIC Great Expectations. A failing checkpoint blocks downstream publishing.

# COMMAND ----------
# MAGIC %sh
# MAGIC cd /Workspace/Repos/analytics/dq_pipelines/dbt
# MAGIC dbt run  --profiles-dir ./profiles --target databricks --select marts
# MAGIC dbt test --profiles-dir ./profiles --target databricks --select marts

# COMMAND ----------
import great_expectations as gx
context = gx.get_context(project_root_dir="/Workspace/Repos/analytics/dq_pipelines/great_expectations")
result = context.run_checkpoint(checkpoint_name="post_dbt_checkpoint")
assert result.success, f"post_dbt_checkpoint failed: {result}"

# COMMAND ----------
# Optional: publish BI ready views
spark.sql("""
  CREATE OR REPLACE VIEW analytics.bi.fct_member_month_v AS
  SELECT * FROM analytics.marts.fct_member_month
""")
