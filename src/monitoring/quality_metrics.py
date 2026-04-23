"""Aggregate DQ results from ``reports/ge_results_*.json`` plus dbt ``target/run_results.json``
into a single HTML summary at ``reports/dq_summary.html``.

The HTML is designed to be embedded in a BI portal or linked from an Airflow
task log. It renders per layer success rates, failing expectations, and dbt
test status.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

REPORT_DIR = Path("reports")
DBT_RUN_RESULTS = Path("dbt/target/run_results.json")


def _load_ge(layer: str) -> Dict[str, Any] | None:
    p = REPORT_DIR / f"ge_results_{layer}.json"
    return json.loads(p.read_text()) if p.exists() else None


def _load_dbt() -> Dict[str, Any] | None:
    return json.loads(DBT_RUN_RESULTS.read_text()) if DBT_RUN_RESULTS.exists() else None


def _dbt_summary(rr: Dict[str, Any] | None) -> Dict[str, Any]:
    if not rr:
        return {"available": False}
    tests = [r for r in rr.get("results", []) if r.get("unique_id", "").startswith("test.")]
    n = len(tests)
    passed = sum(1 for r in tests if r.get("status") == "pass")
    warned = sum(1 for r in tests if r.get("status") == "warn")
    failed = sum(1 for r in tests if r.get("status") in ("fail", "error"))
    return {
        "available": True, "total": n,
        "passed": passed, "warned": warned, "failed": failed,
        "pass_rate": passed / n if n else 0.0,
    }


def _ge_summary(suites: Dict[str, Any] | None) -> Dict[str, Any]:
    if not suites:
        return {"available": False}
    passed = sum(s["passed"] for s in suites["suites"])
    failed = sum(s["failed"] for s in suites["suites"])
    total = passed + failed
    return {
        "available": True, "layer": suites["layer"],
        "passed": passed, "failed": failed, "total": total,
        "pass_rate": passed / total if total else 0.0,
        "suites": suites["suites"],
    }


def render_html(ctx: Dict[str, Any]) -> str:
    def pct(x): return f"{x * 100:.1f}%"
    def badge(p): return "ok" if p else "bad"
    raw = ctx["ge_raw"]; marts = ctx["ge_marts"]; dbt = ctx["dbt"]
    styles = (
        "body{font-family:Inter,system-ui,sans-serif;background:#fafbfc;color:#0f172a;"
        "margin:0;padding:40px;}"
        "h1{font-size:26px;letter-spacing:-.02em}h2{margin-top:28px;font-size:18px}"
        ".card{background:#fff;border:1px solid #e4e8ef;border-radius:14px;padding:22px;margin:14px 0;"
        "box-shadow:0 1px 3px rgba(15,23,42,.05)}"
        ".row{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:14px}"
        ".metric{background:#fff;border:1px solid #e4e8ef;border-radius:12px;padding:16px}"
        ".label{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#64748b;font-weight:600}"
        ".value{font-size:26px;font-weight:700;margin-top:4px}"
        ".ok{color:#10b981}.bad{color:#ef4444}.warn{color:#f59e0b}"
        "table{width:100%;border-collapse:collapse;font-size:13px;margin-top:10px}"
        "th,td{padding:8px 10px;border-bottom:1px solid #e4e8ef;text-align:left}"
        "th{background:#f6f8fb;font-size:11px;text-transform:uppercase;color:#64748b}"
    )

    def suite_rows(s):
        rows = []
        for suite in s.get("suites", []):
            for r in suite["results"]:
                rows.append(
                    f"<tr><td>{suite['suite']}</td><td>{suite['table']}</td>"
                    f"<td>{r['expectation_type']}</td><td>{r['column']}</td>"
                    f"<td class='{'ok' if r['success'] else 'bad'}'>{'PASS' if r['success'] else 'FAIL'}</td>"
                    f"<td>{r.get('detail','')}</td></tr>"
                )
        return "".join(rows) or "<tr><td colspan='6'>No results.</td></tr>"

    return f"""<!doctype html><meta charset='utf-8'>
<title>Data Quality Summary</title>
<style>{styles}</style>
<body>
  <h1>Data Quality Summary</h1>
  <div style='color:#64748b'>Generated {datetime.utcnow().isoformat(timespec='seconds')}Z</div>

  <h2>Raw layer (Great Expectations)</h2>
  <div class='row'>
    <div class='metric'><div class='label'>Pass Rate</div><div class='value {badge(raw.get('pass_rate',0) >= .98)}'>{pct(raw.get('pass_rate',0))}</div></div>
    <div class='metric'><div class='label'>Passed</div><div class='value ok'>{raw.get('passed',0)}</div></div>
    <div class='metric'><div class='label'>Failed</div><div class='value bad'>{raw.get('failed',0)}</div></div>
  </div>

  <h2>Marts layer (Great Expectations)</h2>
  <div class='row'>
    <div class='metric'><div class='label'>Pass Rate</div><div class='value {badge(marts.get('pass_rate',0) >= .98)}'>{pct(marts.get('pass_rate',0))}</div></div>
    <div class='metric'><div class='label'>Passed</div><div class='value ok'>{marts.get('passed',0)}</div></div>
    <div class='metric'><div class='label'>Failed</div><div class='value bad'>{marts.get('failed',0)}</div></div>
  </div>

  <h2>dbt tests</h2>
  <div class='row'>
    <div class='metric'><div class='label'>Pass</div><div class='value ok'>{dbt.get('passed',0)}</div></div>
    <div class='metric'><div class='label'>Warn</div><div class='value warn'>{dbt.get('warned',0)}</div></div>
    <div class='metric'><div class='label'>Fail</div><div class='value bad'>{dbt.get('failed',0)}</div></div>
  </div>

  <h2>Expectation details</h2>
  <div class='card'>
    <table>
      <thead><tr><th>Suite</th><th>Table</th><th>Expectation</th><th>Column</th><th>Status</th><th>Detail</th></tr></thead>
      <tbody>{suite_rows(raw)}{suite_rows(marts)}</tbody>
    </table>
  </div>
</body>
"""


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ctx = {
        "ge_raw": _ge_summary(_load_ge("raw")),
        "ge_marts": _ge_summary(_load_ge("marts")),
        "dbt": _dbt_summary(_load_dbt()),
    }
    out = REPORT_DIR / "dq_summary.html"
    out.write_text(render_html(ctx))
    print(f"wrote {out}")
    # Plus a machine readable summary
    (REPORT_DIR / "dq_summary.json").write_text(json.dumps(ctx, indent=2, default=str))


if __name__ == "__main__":
    main()
