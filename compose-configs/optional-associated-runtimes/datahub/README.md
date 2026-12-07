<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# DataHub — optional runtime

[DataHub](https://datahubproject.io/) (Apache-2.0) is a metadata catalog. **This runtime is here
to support a DataHub ↔ Egeria integration**: it gives that work a DataHub to talk to, beside
the Egeria stacks. It does not contain the integration, and starting it changes nothing in
Egeria.

It uses the shared infrastructure: **the shared Kafka** for DataHub's events and **the shared
Postgres** for its metadata. It adds only what shared-infra does not have.

| Service | What it does | Memory limit |
|---|---|---|
| `datahub-gms` | Metadata service (REST, GraphQL), its Kafka consumers, and its schema registry | 3 GB |
| `datahub-frontend` | Web UI | 1 GB |
| `datahub-opensearch` | Search and graph indexes (OpenSearch 2.19.3, private network) | 2 GB |
| `datahub-system-update` | One-shot job: tables, topics, indexes; runs on every `up`, then exits | 2 GB |
| `datahub-actions` | Optional (`--profile actions`): runs ingestions started from the UI | 1 GB |

**No separate schema registry is needed**: GMS serves one itself
(`SCHEMA_REGISTRY_TYPE=INTERNAL`), as in DataHub's own quickstart.

## Resource needs

- **Memory:** up to 6 GB of container limits while running, plus 2 GB while the update job
  runs, plus 1 GB with `actions`. This is on top of the Egeria stacks and shared-infra.
- **CPU:** startup is heavy. The containers are capped (GMS 3, OpenSearch 2, UI 1), so on a
  busy host the first start can take many minutes.
- **Disk:** about 3.6 GB to download for the four required images (4.1 GB with `actions`);
  expect two to three times that on disk (an estimate). OpenSearch and the `datahub`
  database then grow with the metadata loaded.
  Allow 10–20 GB. OpenSearch stops accepting writes when the Docker disk has less than 5 GB
  free.

## Ports

| Host | Container | |
|---|---|---|
| `127.0.0.1:8870` | 9002 | Web UI |
| `127.0.0.1:8871` | 8080 | GMS API |

There is one DataHub for both Egeria environments; 7870 and 7871 are left unused. Change them
with `DATAHUB_UI_HOST_PORT` and `DATAHUB_GMS_HOST_PORT` in `.env`. Containers on
`egeria_network` reach GMS at `http://datahub-gms:8080`.

**Security:** the UI login is DataHub's default, `datahub` / `datahub`, and GMS accepts
unauthenticated calls unless `DATAHUB_AUTH_ENABLED=true`. So the ports are bound to
`127.0.0.1` only, whatever `EGERIA_BIND_IP` says. Anything on `egeria_network` can still call
GMS. To change the login, mount your own `user.props` (one `name:password` per line) at
`/datahub-frontend/conf/user.props` in `datahub-frontend`.

## Setup

Shared-infra must be up (`egeria-shared-kafka`, `egeria-shared-postgres`, `egeria_network`).

**Starting DataHub writes to shared infrastructure** (a database on the shared Postgres, topics
and consumer groups on the shared Kafka). If others are using the same machine, tell them
first.

### 1. Environment

```bash
cp .env.example .env
```

Set `DATAHUB_DB_PASSWORD` and generate the four secrets (`openssl rand -hex 32` each).

### 2. Metadata database

DataHub keeps its metadata in a `datahub` database on the shared Postgres, owned by a
`datahub_admin` role. `compose-configs/shared-infra/docker-entrypoint-initdb.d/init_datahub.sh`
creates both, but only when the shared Postgres volume is first initialised, and without a
password.

On an existing shared Postgres, run this once from this directory:

```bash
docker exec -i egeria-shared-postgres psql -U postgres -p 5442 -v ON_ERROR_STOP=1 \
     -v dh_password="$(grep '^DATAHUB_DB_PASSWORD=' .env | cut -d= -f2-)" <<'EOSQL'
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'datahub_admin') AS need_role \gset
\if :need_role
    CREATE ROLE datahub_admin WITH LOGIN;
\endif
ALTER ROLE datahub_admin WITH PASSWORD :'dh_password';
SELECT 'CREATE DATABASE datahub OWNER datahub_admin'
 WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'datahub') \gexec
EOSQL
```

On a fresh volume, run the same command; it only sets the password.

### 3. Start and stop

```bash
docker compose up -d
```

```bash
docker compose down
```

Add `--profile actions` to both commands to include `datahub-actions`. The UI is ready when
`datahub-gms` is healthy (`docker compose ps`). `docker compose logs datahub-system-update`
shows what the update job did.

## What it puts on the shared Kafka

DataHub's topic names have no common prefix. In v1.9.1 they include
`MetadataChangeProposal_v1`, `FailedMetadataChangeProposal_v1`,
`MetadataChangeLog_Versioned_v1`, `MetadataChangeLog_Timeseries_v1`, `PlatformEvent_v1` and
`DataHubUsageEvent_v1`. They are created with one partition. None of them collides with
Egeria's topics.

The shared Kafka keeps messages for 24 hours by default, so do not rely on it to hold
DataHub's change log for longer: an integration that was down for more than a day should
re-read from GMS.

## Removing it completely

`docker compose down -v` deletes the search indexes. The metadata stays in the `datahub`
database, and the topics stay on Kafka. Dropping those is a separate, deliberate step on
shared infrastructure. After deleting the indexes but keeping the database, the indexes have
to be rebuilt with DataHub's `RestoreIndices` upgrade job.

## Not yet verified

This configuration has been checked with `docker compose config` only. It has **not yet been
started**. In particular, still to be confirmed on first run:

- the update job creating its tables with the pre-created database and role, on PostgreSQL 17;
- the topics it creates on the shared Kafka;
- memory limits being enough, and the actual disk used.

As always, your feedback and participation are welcome.

License: CC BY 4.0, Copyright Contributors to the ODPi Egeria project.
