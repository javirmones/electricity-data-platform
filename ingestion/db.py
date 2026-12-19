"""Warehouse connection, configured through the same variables dbt uses."""
import os

import psycopg2


def connect():
    return psycopg2.connect(
        host=os.environ["PGHOST"],
        port=os.environ.get("PGPORT", "5432"),
        user=os.environ["PGUSER"],
        password=os.environ.get("PGPASSWORD", ""),
        dbname=os.environ["PGDATABASE"],
    )
