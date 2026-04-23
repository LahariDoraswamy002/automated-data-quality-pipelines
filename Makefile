.PHONY: install data warehouse dbt-deps dbt-run dbt-test dbt-docs ge-raw ge-post dq-report pipeline clean airflow-local

# ---------- Install ----------
install:
	pip install -r requirements.txt

# ---------- Data ----------
data:
	python -m src.data.generate_source_data

warehouse: data
	python -m src.data.load_to_duckdb

# ---------- dbt ----------
dbt-deps:
	cd dbt && dbt deps --profiles-dir ./profiles

dbt-run:
	cd dbt && dbt run --profiles-dir ./profiles

dbt-test:
	cd dbt && dbt test --profiles-dir ./profiles

dbt-docs:
	cd dbt && dbt docs generate --profiles-dir ./profiles
	cd dbt && dbt docs serve --profiles-dir ./profiles --port 8080 &
	@echo "dbt docs available at http://localhost:8080"

# ---------- Great Expectations ----------
ge-raw:
	python -m src.quality.run_expectations --layer raw

ge-post:
	python -m src.quality.run_expectations --layer marts

# ---------- Monitoring ----------
dq-report:
	python -m src.monitoring.quality_metrics

# ---------- End to end ----------
pipeline: warehouse ge-raw dbt-run dbt-test ge-post dq-report
	@echo "Pipeline complete."

# ---------- Airflow (local, optional) ----------
airflow-local:
	@echo "Run: AIRFLOW_HOME=$(PWD)/airflow airflow standalone"
	@echo "Then open the Airflow UI at http://localhost:8080"

clean:
	rm -rf dbt/target dbt/dbt_packages dbt/logs data/warehouse/*.duckdb \
	       great_expectations/uncommitted/data_docs great_expectations/uncommitted/*.json \
	       reports/*.html reports/*.json __pycache__
	find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
