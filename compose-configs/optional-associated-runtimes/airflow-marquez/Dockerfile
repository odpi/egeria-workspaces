FROM docker.io/apache/airflow:3.4.1@sha256:027275fd9c9e4a646b4a91e1b2a0cf4cf3bf04b3c6a7f22e7894f1d04ede55f7

USER root

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates libssl-dev libsasl2-dev libcurl4-openssl-dev gcc make g++ build-essential && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/airflow
USER airflow

COPY --chown=airflow:0 requirements.txt .

# Quoted: unquoted, the shell reads ">=" as a redirect and the minimum version is lost.
RUN pip install --no-cache-dir \
    "apache-airflow-providers-openlineage>=2.21.2" \
    apache-airflow-providers-postgres \
    apache-airflow-providers-apache-kafka \
    "confluent-kafka>=2.16.2" \
    "pyegeria>=6.1.16" \
    unitycatalog \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.13.txt"

