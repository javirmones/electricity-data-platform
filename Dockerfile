FROM apache/airflow:3.0.6-python3.12

# dbt lives in its own environment so its dependencies cannot clash with Airflow's.
COPY requirements.txt /opt/app/requirements.txt
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir -r /opt/app/requirements.txt

COPY ingestion /opt/app/ingestion
COPY monitoring /opt/app/monitoring
COPY --chown=airflow:0 dbt /opt/app/dbt
COPY dags /opt/airflow/dags

ENV PYTHONPATH=/opt/app \
    DBT_BIN=/home/airflow/dbt-venv/bin/dbt \
    DBT_PROJECT_DIR=/opt/app/dbt
