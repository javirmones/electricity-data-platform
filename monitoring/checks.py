"""Continuous checks: dbt source freshness and data completeness, with alerts.

An alert is sent when a check changes state (ok -> failing, or back), so a long
outage produces one message instead of one every run. Every result is stored in
monitoring.check_results for history.
"""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from ingestion.db import connect

MADRID = ZoneInfo("Europe/Madrid")
DBT_DIR = Path(os.environ.get("DBT_PROJECT_DIR", Path(__file__).parent.parent / "dbt"))
PUBLISH_DEADLINE = time(21, 30)  # tomorrow's prices must be loaded by then
POINTS_PER_HOUR = {"pvpc": 1, "spot": 4}

DDL = """
create schema if not exists monitoring;
create table if not exists monitoring.check_results (
    check_name text        not null,
    ok         boolean     not null,
    detail     text        not null,
    checked_at timestamptz not null default now()
);
"""


def hours_in_day(day) -> int:
    """23, 24 or 25 depending on daylight saving changes."""
    start = datetime.combine(day, time(), MADRID)
    end = datetime.combine(day + timedelta(days=1), time(), MADRID)
    return int((end.astimezone(timezone.utc) - start.astimezone(timezone.utc)).total_seconds() // 3600)


def required_day(now: datetime):
    today = now.astimezone(MADRID)
    return today.date() + timedelta(days=1) if today.time() >= PUBLISH_DEADLINE else today.date()


def freshness_results(dbt_bin: str = os.environ.get("DBT_BIN", "dbt")) -> list:
    output = DBT_DIR / "target" / "sources.json"
    output.unlink(missing_ok=True)  # never report a previous run's result
    run = subprocess.run(
        [dbt_bin, "source", "freshness", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)],
        capture_output=True, text=True,
    )
    if not output.exists():
        return [("freshness", False, f"dbt did not run: {run.stdout[-500:]}")]
    return [
        (
            f"freshness:{r['unique_id'].split('.')[-1]}",
            r["status"] == "pass",
            f"{r['status']}, last load {r.get('max_loaded_at', 'unknown')}",
        )
        for r in json.loads(output.read_text())["results"]
    ]


def completeness_results(cur, now: datetime) -> list:
    day = required_day(now)
    results = []
    for series, per_hour in POINTS_PER_HOUR.items():
        cur.execute(
            "select count(*) from raw.prices where series = %s "
            "and (price_at at time zone 'Europe/Madrid')::date = %s",
            (series, day),
        )
        found, expected = cur.fetchone()[0], hours_in_day(day) * per_hour
        results.append((f"completeness:{series}", found >= expected, f"{found}/{expected} prices for {day}"))
    return results


def state_changes(previous: dict, results: list) -> list:
    """Messages for checks that started failing or recovered."""
    messages = []
    for name, ok, detail in results:
        was_ok = previous.get(name, True)
        if was_ok and not ok:
            messages.append(f"FAILING {name}: {detail}")
        elif ok and not was_ok:
            messages.append(f"RECOVERED {name}: {detail}")
    return messages


def send_alert(text: str):
    print(f"ALERT {text}")
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if url:  # Slack and MS Teams incoming webhooks accept {"text": ...}
        request = urllib.request.Request(
            url, json.dumps({"text": text}).encode(), {"Content-Type": "application/json"}
        )
        urllib.request.urlopen(request, timeout=15).close()


def run_checks() -> list:
    results = freshness_results()
    with connect() as conn, conn.cursor() as cur:
        cur.execute(DDL)
        results += completeness_results(cur, datetime.now(timezone.utc))
        cur.execute(
            "select distinct on (check_name) check_name, ok "
            "from monitoring.check_results order by check_name, checked_at desc"
        )
        messages = state_changes(dict(cur.fetchall()), results)
        for message in messages:
            send_alert(message)  # if this fails, nothing is stored and it is retried
        cur.executemany(
            "insert into monitoring.check_results (check_name, ok, detail) values (%s, %s, %s)", results
        )
    conn.close()
    return results


if __name__ == "__main__":
    all_results = run_checks()
    for name, ok, detail in all_results:
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {detail}")
    sys.exit(0 if all(ok for _, ok, _ in all_results) else 1)
