# Electricity price data platform

Hourly ingestion of Spanish electricity prices (PVPC and spot, from Red Eléctrica's
public API) into Postgres, modelled with dbt, orchestrated with Airflow and watched
by continuous freshness and completeness checks.

```mermaid
flowchart LR
    API[REE public API] -->|hourly| RAW[(raw.prices)]
    RAW -->|dbt build + tests| MART[(analytics.daily_prices)]
    RAW --> MON{monitor, every 15 min}
    MON --> HIST[(monitoring.check_results)]
    MON -->|state changes| ALERT[Slack / MS Teams webhook]
```

## Observability
| Check | Rule |
|---|---|
| dbt source freshness | warn after 2 h without a load, error after 6 h |
| Completeness | every price of the day present (handles 23 and 25 hour days); tomorrow's from 21:30 |
| dbt tests | not null, accepted values, one row per series and day |
| Task failures | alert after retries are exhausted |

- The monitor is a separate DAG, so a stalled ingestion is still detected.
- Freshness and completeness alert on state changes only (failing, recovered).
- Every result is kept in `monitoring.check_results`.
- A warning counts as failing for alerting purposes.

Known limit: if Airflow itself is down, nothing alerts. That needs an external
heartbeat.

## Run locally (no Docker)
Python 3.9 to 3.12.

    make setup
    make test
    make run

## Deploy to a local Kubernetes cluster
Needs Docker, kind, kubectl and Terraform.

    make cluster image deploy
    make ui

Set the webhook with `export TF_VAR_alert_webhook_url=...` before deploying.
DAGs start paused: enable them in the UI.

## Status
- Tested: unit tests, local end-to-end run, alert and recovery against a local
  webhook, `terraform validate`.
- Tested on a local kind cluster: image build, `terraform apply`, successful runs
  of both DAGs, and a stale-data alert and recovery (logged, run by hand).
- Not tested: a real Slack or MS Teams webhook, and any cloud deployment.
- Next: Iceberg tables, external heartbeat, dashboard.
