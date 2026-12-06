#!/usr/bin/env bash
# Prune Airflow log folders older than N days now (default: AIRFLOW_LOG_RETENTION_DAYS, else 7).
# Usage: ./prune-airflow-logs.sh [days] [--dry-run]
# You do not normally need this: the airflow-log-pruner service in airflow-marquez.yaml runs the same pruning
# every hour. It runs inside that container because the files are owned by the Airflow user (uid 50000).
set -euo pipefail
DAYS="${1:-${AIRFLOW_LOG_RETENTION_DAYS:-7}}"
shift || true
docker exec airflow-marquez-airflow-log-pruner-1 \
  python /prune_airflow_logs.py --logs-dir /opt/airflow/logs --days "${DAYS}" "$@"
