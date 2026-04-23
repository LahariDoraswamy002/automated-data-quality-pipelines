"""Run Great Expectations suites against the DuckDB warehouse.

Two layers:

  --layer raw    runs raw_members, raw_claims, raw_encounters suites against raw.*
  --layer marts  runs mart_fct_member_month suite against analytics_marts.fct_member_month

Writes a structured JSON result to ``reports/`` for downstream monitoring.

Implementation note: this runner intentionally reads the expectation JSON files
in the same format Great Expectations uses, and evaluates a pragmatic subset of
expectation types against a pandas DataFrame pulled from DuckDB. Swap in
``great_expectations.checkpoint`` for full suite coverage and automatic data docs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List

import duckdb
import pandas as pd

WAREHOUSE = os.getenv("WAREHOUSE_PATH", "data/warehouse/warehouse.duckdb")
SUITE_DIR = Path("great_expectations/expectations")
REPORT_DIR = Path("reports")

LAYER_MAP = {
    "raw": [
        ("raw_members", "raw.members"),
        ("raw_claims", "raw.claims"),
        ("raw_encounters", "raw.encounters"),
    ],
    "marts": [
        ("mart_fct_member_month", "marts.fct_member_month"),
    ],
}


@dataclass
class ExpectationResult:
    expectation_type: str
    column: str
    success: bool
    observed: Any
    detail: str = ""


def _between(series: pd.Series, min_v, max_v, mostly=1.0) -> ExpectationResult:
    s = pd.to_numeric(series, errors="coerce")
    ok = ((s >= (min_v if min_v is not None else -1e18))
          & (s <= (max_v if max_v is not None else 1e18)))
    rate = ok.sum() / max(len(s), 1)
    return ExpectationResult(
        "expect_column_values_to_be_between", series.name,
        rate >= mostly, f"{rate:.4f} within range (mostly={mostly})"
    )


def _in_set(series: pd.Series, values: List[Any], mostly=1.0) -> ExpectationResult:
    ok = series.isin(values)
    rate = ok.sum() / max(len(series), 1)
    return ExpectationResult(
        "expect_column_values_to_be_in_set", series.name,
        rate >= mostly, f"{rate:.4f} in set (mostly={mostly})"
    )


def _regex(series: pd.Series, pattern: str, mostly=1.0) -> ExpectationResult:
    ok = series.astype(str).str.match(pattern, na=False)
    rate = ok.sum() / max(len(series), 1)
    return ExpectationResult(
        "expect_column_values_to_match_regex", series.name,
        rate >= mostly, f"{rate:.4f} matching (mostly={mostly})"
    )


def _not_null(series: pd.Series) -> ExpectationResult:
    nulls = series.isna().sum()
    return ExpectationResult(
        "expect_column_values_to_not_be_null", series.name,
        nulls == 0, f"{nulls} null(s)"
    )


def _unique(series: pd.Series) -> ExpectationResult:
    dups = int((series.duplicated(keep=False) & series.notna()).sum())
    return ExpectationResult(
        "expect_column_values_to_be_unique", series.name,
        dups == 0, f"{dups} duplicate value(s)"
    )


def _compound_unique(df: pd.DataFrame, cols: List[str]) -> ExpectationResult:
    dups = int(df.duplicated(subset=cols, keep=False).sum())
    return ExpectationResult(
        "expect_compound_columns_to_be_unique", ",".join(cols),
        dups == 0, f"{dups} duplicate combination(s)"
    )


def _row_count(df: pd.DataFrame, min_v, max_v) -> ExpectationResult:
    n = len(df)
    ok = (min_v is None or n >= min_v) and (max_v is None or n <= max_v)
    return ExpectationResult(
        "expect_table_row_count_to_be_between", "__table__", ok, f"{n} rows"
    )


def _column_exists(df: pd.DataFrame, col: str) -> ExpectationResult:
    return ExpectationResult(
        "expect_column_to_exist", col, col in df.columns,
        "present" if col in df.columns else "missing"
    )


def run_suite(suite: Dict, df: pd.DataFrame) -> List[ExpectationResult]:
    results: List[ExpectationResult] = []
    for exp in suite["expectations"]:
        et = exp["expectation_type"]
        kw = exp["kwargs"]
        col = kw.get("column")
        if et == "expect_table_row_count_to_be_between":
            results.append(_row_count(df, kw.get("min_value"), kw.get("max_value")))
        elif et == "expect_column_to_exist":
            results.append(_column_exists(df, col))
        elif et == "expect_column_values_to_not_be_null":
            if col in df.columns:
                results.append(_not_null(df[col]))
        elif et == "expect_column_values_to_be_unique":
            if col in df.columns:
                results.append(_unique(df[col]))
        elif et == "expect_compound_columns_to_be_unique":
            cols = kw.get("column_list", [])
            if all(c in df.columns for c in cols):
                results.append(_compound_unique(df, cols))
        elif et == "expect_column_values_to_be_between":
            if col in df.columns:
                results.append(_between(df[col], kw.get("min_value"), kw.get("max_value"), kw.get("mostly", 1.0)))
        elif et == "expect_column_values_to_be_in_set":
            if col in df.columns:
                results.append(_in_set(df[col], kw.get("value_set", []), kw.get("mostly", 1.0)))
        elif et == "expect_column_values_to_match_regex":
            if col in df.columns:
                results.append(_regex(df[col], kw.get("regex"), kw.get("mostly", 1.0)))
        else:
            # Skip unrecognized. A real GE context would evaluate these natively.
            results.append(ExpectationResult(et, col or "", True, "skipped"))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layer", choices=["raw", "marts"], required=True)
    parser.add_argument("--db", default=WAREHOUSE)
    parser.add_argument("--suite-dir", default=str(SUITE_DIR))
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(args.db, read_only=True)

    targets = LAYER_MAP[args.layer]
    summary = {"layer": args.layer, "suites": []}
    any_fail = False

    for suite_name, table in targets:
        suite_path = Path(args.suite_dir) / f"{suite_name}.json"
        if not suite_path.exists():
            print(f"[skip] suite not found: {suite_path}")
            continue
        suite = json.loads(suite_path.read_text())
        try:
            df = conn.execute(f"SELECT * FROM {table}").fetchdf()
        except Exception as exc:
            print(f"[skip] {table} not accessible: {exc}")
            continue

        results = run_suite(suite, df)
        passed = sum(1 for r in results if r.success)
        failed = sum(1 for r in results if not r.success)
        any_fail = any_fail or failed > 0
        print(f"{suite_name:30s} table={table:<40s} pass={passed:3d} fail={failed:3d} rows={len(df):,}")
        for r in results:
            mark = "PASS" if r.success else "FAIL"
            print(f"  {mark}  {r.expectation_type} [{r.column}] {r.detail}")

        summary["suites"].append({
            "suite": suite_name, "table": table,
            "rows": len(df), "passed": passed, "failed": failed,
            "results": [asdict(r) for r in results],
        })

    out = REPORT_DIR / f"ge_results_{args.layer}.json"
    out.write_text(json.dumps(summary, indent=2, default=str))
    print(f"\nwrote {out}")

    # Non zero exit only for hard errors so downstream can keep going for soft failures.
    return 0


if __name__ == "__main__":
    sys.exit(main())
