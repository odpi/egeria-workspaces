#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project
#
# Metadata store for the optional DataHub runtime
# (compose-configs/optional-associated-runtimes/datahub/): a `datahub` database
# owned by a `datahub_admin` role. DataHub's upgrade job creates its tables in
# the public schema, which the database owner can write to, so no further grants
# are needed.
#
# Like every file in this directory it runs only when the shared Postgres
# volume is first initialised. For an existing volume, run the equivalent
# one-off psql in the DataHub README instead. That is a write to the shared
# Postgres, so tell the other sessions first.
#
# No password lives in this file. If DATAHUB_DB_PASSWORD is in the postgres
# container's environment it is used; otherwise the role is created without a
# password, which cannot log in over TCP until one is set with ALTER ROLE.
# Idempotent: an existing role or database is left as it is.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
     -v dh_password="${DATAHUB_DB_PASSWORD:-}" <<'EOSQL'
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'datahub_admin') AS need_role \gset
SELECT :'dh_password' <> '' AS have_password \gset
\if :need_role
    CREATE ROLE datahub_admin WITH LOGIN;
    \if :have_password
        ALTER ROLE datahub_admin WITH PASSWORD :'dh_password';
    \endif
\endif
SELECT 'CREATE DATABASE datahub OWNER datahub_admin'
 WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'datahub') \gexec
EOSQL
