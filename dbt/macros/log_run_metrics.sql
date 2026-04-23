{# Persist a small row into analytics.dq_run_log at the end of every run.
   Operated via an on-run-end hook declared in dbt_project.yml when desired. #}

{% macro log_run_metrics() -%}
    {% if execute %}
        {% set query %}
            insert into analytics.dq_run_log (run_started_at, target_name, status)
            values (current_timestamp, '{{ target.name }}', 'completed')
        {% endset %}
        {% do run_query(query) %}
    {% endif %}
{%- endmacro %}
