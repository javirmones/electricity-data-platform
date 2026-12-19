"""Every 15 minutes, independently of ingestion, so a stalled pipeline is still noticed."""
import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

with DAG(
    "monitor_prices",
    schedule="*/15 * * * *",
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Madrid"),
    catchup=False,
    max_active_runs=1,
):
    # checks.py alerts on state changes itself; a failure callback here would
    # repeat the same alert every 15 minutes. Exit code 1 just marks the run red.
    BashOperator(task_id="checks", bash_command="cd /opt/app && python -m monitoring.checks")
