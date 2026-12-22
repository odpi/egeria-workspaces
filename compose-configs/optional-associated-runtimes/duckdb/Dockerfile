# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project

FROM python:3.14-slim@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install DuckDB and Buenavista
# Buenavista provides a Postgres-compatible proxy for DuckDB
# Keep duckdb on 1.x: Buenavista 0.5.0 calls fetch_record_batch, which DuckDB 2 removed.  With DuckDB 2
# the server starts and the healthcheck passes, but every query fails.
RUN pip install --no-cache-dir \
    duckdb==1.4.4 \
    "buenavista[duckdb]==0.5.0" \
    boto3 \
    psycopg2-binary

# Pre-install common DuckDB extensions for federation.  They are built for one DuckDB version, so this
# step runs again whenever the duckdb pin above changes.
# - postgres: PostgreSQL federation (postgres_scanner)
# - mysql: MySQL federation (mysql_scanner)
# - sqlite: SQLite federation (sqlite_scanner)
# - httpfs: S3/HTTP/GCS access
# - iceberg: Apache Iceberg support
# - delta: Delta Lake (Databricks) support
# - spatial: Geospatial data support
# - excel: Excel file support
# - bigquery: Google BigQuery support (community extension)
RUN python3 -c "import duckdb; conn = duckdb.connect(':memory:'); \
    [conn.execute('INSTALL ' + e) for e in ('postgres', 'mysql', 'sqlite', 'httpfs', 'iceberg', 'delta', \
    'spatial', 'excel', 'bigquery FROM community')]"

EXPOSE 5433

# Start Buenavista Postgres Proxy for DuckDB
# We use a file-backed database to persist federation metadata if needed.
# BUENAVISTA_HOST must be set for the proxy to accept connections from outside the container.
ENV DUCKDB_FILE=/data/federation.duckdb \
    BUENAVISTA_HOST=0.0.0.0 \
    BUENAVISTA_PORT=5433
RUN mkdir -p /data

CMD ["sh", "-c", "exec python3 -m buenavista.examples.duckdb_postgres \"$DUCKDB_FILE\""]
