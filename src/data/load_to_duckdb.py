"""Load raw CSVs into a local DuckDB warehouse under a raw schema.

The pipeline runs everything inside DuckDB for the local demo and is wired
identically for Databricks by swapping the profile in ``dbt/profiles.yml``.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import duckdb

DEFAULT_DB = "data/warehouse/warehouse.duckdb"
RAW_DIR = "data/raw"
RAW_SCHEMA = "raw"


def load(db_path: str = DEFAULT_DB, raw_dir: str = RAW_DIR) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(db_path)
    conn.execute(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA}")

    tables = {
        "members": f"{raw_dir}/members.csv",
        "providers": f"{raw_dir}/providers.csv",
        "claims": f"{raw_dir}/claims.csv",
        "encounters": f"{raw_dir}/encounters.csv",
    }
    for name, path in tables.items():
        if not Path(path).exists():
            raise FileNotFoundError(f"{path} not found. Run generate_source_data first.")
        conn.execute(
            f"CREATE OR REPLACE TABLE {RAW_SCHEMA}.{name} AS "
            f"SELECT * FROM read_csv_auto('{path}', header=true)"
        )
        count = conn.execute(f"SELECT COUNT(*) FROM {RAW_SCHEMA}.{name}").fetchone()[0]
        print(f"loaded {RAW_SCHEMA}.{name:<12s} rows={count:,}")

    conn.close()
    print(f"warehouse ready at {db_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=os.getenv("WAREHOUSE_PATH", DEFAULT_DB))
    parser.add_argument("--raw", default=os.getenv("RAW_DATA_PATH", RAW_DIR))
    args = parser.parse_args()
    load(args.db, args.raw)


if __name__ == "__main__":
    main()
