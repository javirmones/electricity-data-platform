"""Hourly: load prices, then build and test the dbt models."""
import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

from common import DEFAULT_ARGS

with DAG(
    "ingest_prices",
    schedule="5 * * * *",
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Madrid"),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
):
    ingest = BashOperator(task_id="ingest", bash_command="cd /opt/app && python -m ingestion.prices")
    build = BashOperator(
        task_id="dbt_build",
        bash_command="$DBT_BIN build --project-dir /opt/app/dbt --profiles-dir /opt/app/dbt",
    )
    ingest >> build
