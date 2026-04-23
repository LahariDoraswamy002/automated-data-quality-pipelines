# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze ingest
# MAGIC
# MAGIC Reads raw CSVs from ADLS and lands them in the `bronze` schema as managed
# MAGIC Delta tables. The same tables then feed `dbt run` for silver and gold.

# COMMAND ----------
from pyspark.sql import functions as F

RAW_PATH = dbutils.widgets.get("raw_path") if "raw_path" in dbutils.widgets.getAll() else "/mnt/landing/raw"
CATALOG = "analytics"
BRONZE = "bronze"

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{BRONZE}")

# COMMAND ----------
tables = {
    "members": f"{RAW_PATH}/members.csv",
    "providers": f"{RAW_PATH}/providers.csv",
    "claims": f"{RAW_PATH}/claims.csv",
    "encounters": f"{RAW_PATH}/encounters.csv",
}

for name, path in tables.items():
    print(f"ingesting {name}")
    df = (spark.read
          .option("header", True)
          .option("inferSchema", True)
          .csv(path))
    df = df.withColumn("_loaded_at", F.current_timestamp())
    (df.write.mode("overwrite")
       .option("overwriteSchema", "true")
       .saveAsTable(f"{CATALOG}.{BRONZE}.{name}"))

# COMMAND ----------
display(spark.sql(f"SHOW TABLES IN {CATALOG}.{BRONZE}"))
