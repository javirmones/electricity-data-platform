"""Settings shared by the DAGs."""
from datetime import timedelta

from monitoring.checks import send_alert


def alert_on_failure(context):
    ti = context["task_instance"]
    send_alert(f"FAILING task {ti.dag_id}.{ti.task_id} (run {context['run_id']})")


DEFAULT_ARGS = {
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": alert_on_failure,
}
