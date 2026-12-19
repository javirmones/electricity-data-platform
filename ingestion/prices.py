"""Ingest Spanish electricity prices (PVPC and spot) from Red Electrica's public API."""
import argparse
import json
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from psycopg2.extras import execute_values

from ingestion.db import connect

API = "https://apidatos.ree.es/es/datos/mercados/precios-mercados-tiempo-real"
MADRID = ZoneInfo("Europe/Madrid")
SERIES = {"1001": "pvpc", "600": "spot"}

DDL = """
create schema if not exists raw;
create table if not exists raw.prices (
    series        text        not null,
    price_at      timestamptz not null,
    price_eur_mwh numeric     not null,
    ingested_at   timestamptz not null default now(),
    primary key (series, price_at)
);
"""

UPSERT = """
insert into raw.prices (series, price_at, price_eur_mwh) values %s
on conflict (series, price_at)
do update set price_eur_mwh = excluded.price_eur_mwh, ingested_at = now()
"""


def fetch(day: date) -> dict:
    query = urllib.parse.urlencode({
        "start_date": f"{day}T00:00",
        "end_date": f"{day}T23:59",
        "time_trunc": "hour",
    })
    request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": "price-pipeline"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def parse(payload: dict) -> list:
    """Return (series, timestamp, price) rows for the series we keep."""
    return [
        (SERIES[item["id"]], datetime.fromisoformat(point["datetime"]), point["value"])
        for item in payload.get("included", [])
        if item.get("id") in SERIES
        for point in item["attributes"]["values"]
    ]


def load(rows: list) -> int:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(DDL)
        if rows:
            execute_values(cur, UPSERT, rows)
    conn.close()
    return len(rows)


def run(days: list) -> int:
    rows = [row for day in days for row in parse(fetch(day))]
    if not rows:
        raise RuntimeError(f"The API returned no prices for {days}")
    return load(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days-back", type=int, default=1, help="past days to (re)load")
    args = parser.parse_args()
    today = datetime.now(MADRID).date()
    # Tomorrow is included: day-ahead prices appear in the evening.
    days = [today + timedelta(days=n) for n in range(-args.days_back, 2)]
    print(f"Loaded {run(days)} rows")


if __name__ == "__main__":
    main()
