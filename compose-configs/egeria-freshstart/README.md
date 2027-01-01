<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# Overview

This directory contains the *egeria-freshstart* deployment files.

The freshstart deployment is isolated from quickstart and uses:

- Egeria platform on `8443`
- Jupyter on `7888`
- Apache web, which serves the Portal, on `7843` (HTTPS); `7885` redirects to it
- FastAPI handler on `7800`

Kafka (`9192/9193/9194`), PostgreSQL (`5442`), and the OpenLineage proxy (`6000/6001`) are shared infrastructure services managed from
`compose-configs/shared-infra`.
Shared-infra pins image references by default in `compose-configs/shared-infra/.env`, including the hardened Kafka image
with a persistent host-side data path.

## Usage

From the repository root:

- `./fresh-start-local`
- `./fresh-start-multi-host`

These scripts:

1. copy `fs-*` server configurations to `runtime-volumes/freshstart-platform-data/data/servers`,
2. ensure shared Kafka/PostgreSQL are running,
3. generate `.env` in this directory,
4. start the freshstart compose stack.

`./fresh-start-local` then waits (up to about 10 minutes) for Egeria (the service `freshstart-egeria-main`, whose container
is called `egeria-freshstart-freshstart-egeria-main-1`) to report healthy, as
`./quick-start-local` does for quickstart, and warns if it does not; the stack is left running either way.

They also build `freshstart-egeria-main` from `Dockerfile-egeria-platform`, which copies
no deployment-specific secrets into the image. Runtime secrets are mounted from the runtime volume.

Each run of `./fresh-start-local` builds the stack's own images again, using Docker's build cache:

- a change in this checkout (a new Egeria release, a newer pyegeria) reaches the running stack, and an unchanged image
  takes only a moment;
- images that come from a registry are downloaded only if they are not on this machine yet;
- the Egeria platform stays at the exact build that `Dockerfile-egeria-platform` names, until you update the checkout or
  ask for a newer build (below).

If you want to force a completely clean rebuild that ignores Docker's local build cache, set `NO_CACHE=1` when starting the stack from the repository root:

```bash
NO_CACHE=1 ./fresh-start-local
NO_CACHE=1 ./fresh-start-multi-host
```

Accepted truthy values are `1`, `true`, `yes`, and `on`. Falsey values are unset, `0`, `false`, `no`, and `off`.

To start the images already on the machine instead, building only a missing one, use `./fresh-start-local --no-build`.

To move to the newest build of the Egeria release this stack uses, run:

```bash
./fresh-start-local --refresh-platform
```

This looks up the newest build of the tag in `Dockerfile-egeria-platform`, writes its digest into that file, and rebuilds
the platform image. It never changes to another Egeria release. `./fresh-start-multi-host` does this lookup on every run.

Every run installs the latest pyegeria release from PyPI into freshstart-pyegeria-web and jupyter (the version is the cache key for that image layer, so an unchanged release costs nothing). An upgrade done *inside* a running container is lost whenever the container is recreated, so use these flags instead:

```bash
./fresh-start-local --pyegeria-version 6.4.0   # pin a release; saved in .env.pyegeria, persists across re-runs
./fresh-start-local --pyegeria-version latest   # clear the pin, go back to tracking the latest
./fresh-start-local --no-refresh-pyegeria       # skip the PyPI check and keep the images' current version
./fresh-start-local --refresh-pyegeria          # force the pyegeria layer to rebuild even if the version is unchanged
```

If you prefer to run Docker Compose manually, run `./fresh-start-local` once first: it writes the `.env` file, the
certificate, the shared services and the network that these commands need. Then, from this directory, use:

```bash
docker compose -f egeria-freshstart.yaml build --pull
docker compose -f egeria-freshstart.yaml -f egeria-freshstart-local.yaml -f egeria-freshstart-ssl.yaml -f egeria-freshstart-docker.yaml up -d
```

For the multi-host overlay:

```bash
docker compose -f egeria-freshstart.yaml build --pull
docker compose -f egeria-freshstart.yaml -f egeria-freshstart-cluster.yaml -f egeria-freshstart-ssl.yaml -f egeria-freshstart-docker.yaml up -d
```

`egeria-freshstart-ssl.yaml` publishes the Portal's HTTPS port, 7843, and takes the certificate folder from `.env`, which Docker Compose reads by itself. `egeria-freshstart-docker.yaml` makes Jupyter wait for the Egeria platform to report healthy. Leave it out
with Podman: podman-compose 1.5.0 blocks indefinitely on `service_healthy`.

### Podman

`./fresh-start-local` detects Podman (via `compose-configs/shared-infra/detect-engine.sh`) and then, as
`./quick-start-local` does: skips the Docker overlay, force-removes leftover freshstart containers before
starting, bounds the `podman-compose up` calls with a timeout (podman-compose 1.5.0 can block on them),
connects the containers to `egeria_network` (podman-compose skips external networks at creation), and
restarts Apache so it resolves its peers. Set `CONTAINER_ENGINE=docker` or `CONTAINER_ENGINE=podman` to
override the detection.

To bypass the local build cache during the manual build step, add `--no-cache`:

```bash
docker compose -f egeria-freshstart.yaml build --pull --no-cache
```

## Local vs multi-host

The two startup scripts apply different Docker Compose overlays on top of `egeria-freshstart.yaml`:

| | `./fresh-start-local` | `./fresh-start-multi-host` |
|---|---|---|
| Overlay file | `egeria-freshstart-local.yaml` | `egeria-freshstart-cluster.yaml` |
| Extra behaviour | Adds `extra_hosts` mapping `${HOST_FQDN} → host-gateway` inside the Egeria, Jupyter, and pyegeria-web containers | No `extra_hosts` — relies on real DNS resolution of `${HOST_FQDN}` |
| When to use | Single machine (laptop / workstation). Lets containers reach the host by its hostname without a real DNS entry. Required on Linux where `host.docker.internal` is not automatic. | When Egeria needs to be reachable from **other machines** on your network. `HOST_FQDN` must resolve via DNS on all participating hosts. |

Neither overlay changes ports, images, or volumes — the only difference is whether containers get a synthetic `/etc/hosts` entry for the host machine's hostname.

## Runtime and exchange locations

- runtime data: `runtime-volumes/freshstart-platform-data`
- runtime secrets: `runtime-volumes/freshstart-platform-data/secrets` (mounted to `/deployments/secrets`)
- apache web runtime: `runtime-volumes/freshstart-apache-web`
- exchange tree: `exchange-freshstart`

## Secrets Location for Freshstart

- Freshstart platform secrets are resolved at `/deployments/secrets` inside the container.
- The runtime source is `runtime-volumes/freshstart-platform-data/secrets` (read-write mounted — not tracked by Git).
- **Template files** are kept in `compose-configs/egeria-freshstart/secrets/` (tracked by Git) and provide a starting point:
  - `egeria-user-directory.omsecrets` — user accounts, security groups, roles, and access controls
  - `egeria-servers.omsecrets` — NPA credentials and database passwords for the `fs-*` servers
  - `integration.omsecrets` — integration connector secrets (empty by default)
- The startup scripts (`fresh-start-local`, `fresh-start-multi-host`) automatically seed the runtime secrets directory from the templates on each run, **copying only files that do not already exist**. Customised files are never overwritten.
- To reset to defaults, delete `runtime-volumes/freshstart-platform-data/secrets/` and restart.
- `exchange-freshstart/loading-bay/secrets` is optional and not used by the default startup.

## Portal and Authentication

Freshstart includes a web portal at `https://localhost:7843` (self-signed by default; `http://localhost:7885` redirects here) backed by Egeria's own user store — no SQLite database, no email verification, no self-registration. The admin creates all accounts via the portal's Admin panel.

`./fresh-start-local` also brings up Apache's HTTPS listener, on port 7843 by default. If no
certificate is configured, it auto-generates a self-signed one on first run (via
`generate-certs.sh`, into `runtime-volumes/certs-freshstart`) — your browser will warn once,
which is expected. To use a real certificate instead, create
`compose-configs/egeria-freshstart/.env.ssl` (gitignored) with:

```ini
CERT_DIR=/path/to/dir/containing/server.crt+server.key+server-ca.crt
```

For the full HTTPS/TLS mechanism across all deployment modes and the auth model differences
between freshstart/quickstart/`--demo`, see
[`docs/SECURITY-CONFIGURATION.md`](../../docs/SECURITY-CONFIGURATION.md) at the repo root.

### First run

1. Set `EGERIA_ADMIN_CALLER_PASSWORD` in `compose-configs/egeria-freshstart/.env` (see [Required `.env` settings](#required-env-settings) below).
   On a brand-new freshstart it is `secret`, bootstrap's initial password.
2. Start the stack: `./fresh-start-local`. The script stops with an explanation if a required value is missing.
3. Open `https://localhost:7843/login` (accept the self-signed cert warning once)
4. Sign in with `bootstrap` / `secret`
5. Sign in as bootstrap and choose your own password before you create other users. If the password-change form does not
   open by itself, click **Set new password** on the sign-in page.
   **Then update `EGERIA_ADMIN_CALLER_PASSWORD` in `.env` to the new password and run `./fresh-start-local` again**:
   the Portal signs in to Egeria as `bootstrap` for its own work, so it needs bootstrap's current password.
6. Wait about three minutes after the first start: until Egeria has loaded its starter content, Admin says that no platform was
   found. Then go to **Admin → Egeria Users** to create accounts for your team. To use notebooks, create one for Jupyter too: see
   [Required `.env` settings](#required-env-settings).
   - The list shows people's accounts. Tick **Show digital accounts** to see the system and service accounts too
     (Egeria servers and connectors may sign in with them, so deleting one asks you to confirm).
   - **Disable** blocks a sign-in and **Enable** allows it again; both keep the password.
   - **Reset Pw** sets a temporary password, and the person chooses a new one at their next sign-in. For a digital
     account it asks you to confirm first: a server or connector can't choose a new password, so Egeria refuses it.
   - The account the Portal itself uses (`EGERIA_ADMIN_CALLER_ID`) can't be disabled, deleted or have its password reset
     from Admin. To change its password, click **Set new password** on the sign-in page, then update
     `EGERIA_ADMIN_CALLER_PASSWORD` in `.env` and run `./fresh-start-local` again.

### Required `.env` settings

Create `compose-configs/egeria-freshstart/.env` (gitignored) with at minimum:

```ini
EGERIA_ADMIN_CALLER_PASSWORD=bootstraps-current-password
```

- `EGERIA_ADMIN_CALLER_PASSWORD`: the password of the Egeria account the Portal acts as for its own work.
  That account is `EGERIA_ADMIN_CALLER_ID`, which is `bootstrap` unless you change it. There is no default:
  without it, `./fresh-start-local` stops and says so. On a brand-new freshstart it is `secret`.
  **Whenever bootstrap's password changes** (for example at first sign-in), update this value and re-run
  `./fresh-start-local`, or the Portal's own calls to Egeria fail.

- `JWT_SECRET` (signs the Portal's session cookies): you don't need to set it. `./fresh-start-local` generates a
  random one into `.env` on the first run and keeps it. If you set your own, use a long random string; the published
  example value is refused, because anyone could forge sessions signed with it.

- `MCP_ACCESS_TOKEN` (the token the Portal's MCP endpoints require, sent as `X-API-Key` or `?token=`): you don't need to
  set it. `./fresh-start-local` generates a random one into `.env` on the first run and keeps it; read it from `.env`
  to configure an MCP client such as the Call Dr. Egeria Obsidian plugin. If it is unset the MCP endpoints are off and
  say so. The value this stack used to publish is refused (`./fresh-start-local` stops, and the
  Portal won't start with it), because anyone who could reach the Portal's port could drive the MCP tools with it.

- `JUPYTER_EGERIA_USER` and `JUPYTER_EGERIA_USER_PASSWORD`: the Egeria account that notebooks use, needed only for
  notebooks. There is no default. [Start-Here.md](Start-Here.md), which Jupyter shows, says how to set them.

`./fresh-start-local` rewrites `.env` on every run but keeps these values. It writes the file private (mode 600);
never commit it.

Optional:

```ini
EGERIA_ORG_NAME=My Organisation   # shown in portal header and login page
```

**Choose this name before you create anything.** The qualified names of new items start with it, for example
`My Organisation::Decision::Move-to-the-new-site`. `./fresh-start-local` keeps it in `.env`. If
`platform.organization.name` is set in the platform's `application.properties`, that is the name used instead.

If you change the name later, or your items were made when names started `Coco Pharmaceuticals::`, existing items keep
their names. To update one with a Dr.Egeria command, give its **Qualified Name**:

- With the Qualified Name, the item is updated and keeps its name.
- With the GUID but no Qualified Name, the item is updated and its qualified name changes to start with the new name.
- With only a Display Name, Dr.Egeria looks for the new name, doesn't find it, and creates a second item.

### How it works

The portal authenticates directly against Egeria's `POST /api/token` endpoint, issues a short-lived JWT session cookie, and delegates all account management to the Egeria SecurityOfficer API. New accounts are created with status `CREDENTIALS_EXPIRED`, which forces a password change on first login.

**A sign-in lasts 2 hours**, for administrators too. To change it, set `bearerTokenTimeout` (a number of hours) in
`runtime-volumes/freshstart-platform-data/freshstart.application.properties` and restart Egeria, which ends the current
sign-ins. For more than 2 hours, also set `JWT_EXPIRY_USER_SECONDS` in the Portal's `environment` in
`egeria-freshstart.yaml`. With Helm, the file is `charts/egeria-platform/files/freshstart/application.properties`.

The portal admin role is controlled by the `EGERIA_ADMIN_USERS` environment variable in `egeria-freshstart.yaml` — a comma-separated list of Egeria user IDs that receive portal admin access. Default is `bootstrap`.

Administrators can edit reference data lists in the Portal. To let other people do so without making them administrators, set `EGERIA_LIST_EDITORS` in `.env` to their Egeria user IDs, separated by commas, and start the Portal container again. It is empty by default.

For how this differs from quickstart and its demo mode, and for certificates, see [Configuring Security](../../docs/SECURITY-CONFIGURATION.md).

## Dr. Egeria Processing

The freshstart environment supports Dr. Egeria processing on port `7800` (MCP/REST).

- **Obsidian Plugins**: See the [Obsidian Plugins README](../../obsidian-plugins/call-dr-egeria/README.md) for details on the **Call Dr. Egeria** plugin (MCP-based, over SSE).
- **MCP Server**: The backend (port 7800/sse) exposes Dr. Egeria commands as MCP tools.
- **Configuring Profiles**: Use `fs-view-server` and `https://localhost:8443` in your plugin settings.

----
License: CC BY 4.0, Copyright Contributors to the ODPi Egeria project.

